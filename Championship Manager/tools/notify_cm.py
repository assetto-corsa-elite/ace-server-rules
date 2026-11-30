"""GitHub Actions transport only. CM validates the pinned content and owns approval."""

import hashlib
import hmac
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


REPOSITORY = "assetto-corsa-elite/ace-server-rules"
PREFIX = "Championship Manager/"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(request.full_url, code, "Webhook redirects are refused.", headers, fp)


def relevant(payload):
    return any(path.startswith(PREFIX) and path.endswith((".json", ".txt", ".png"))
               for commit in payload.get("commits", [])
               for field in ("added", "modified", "removed") for path in commit.get(field, []))


def signal():
    event = os.environ["GITHUB_EVENT_NAME"]
    if event == "push":
        payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        if payload.get("ref") != "refs/heads/main":
            print("Unconfigured branch; no CM signal sent.")
            return None
        # Actions push payloads omit commit added/modified/removed file lists.
        if not any(field in commit for commit in payload.get("commits", [])
                   for field in ("added", "modified", "removed")):
            before, after = payload.get("before", ""), payload.get("after", "")
            if not all(re.fullmatch(r"[a-f0-9]{40}", sha) for sha in (before, after)):
                raise RuntimeError("A complete GitHub push revision range is required.")
            endpoint = f"commits/{after}" if before == "0" * 40 else f"compare/{before}...{after}"
            request = urllib.request.Request(
                f"https://api.github.com/repos/{REPOSITORY}/{endpoint}",
                headers={"Accept": "application/vnd.github+json", "User-Agent": "ACE-CM-import",
                         "Authorization": "Bearer " + os.environ["GH_TOKEN"]})
            with urllib.request.urlopen(request, timeout=30) as response:
                files = json.load(response).get("files")
            if not isinstance(files, list) or not all(
                    isinstance(item, dict) and isinstance(item.get("filename"), str) for item in files):
                raise RuntimeError("GitHub changed-file discovery failed; no import signal sent.")
            payload["commits"] = [{"modified": [item["filename"] for item in files]}]
            if len(files) >= 300 and not relevant(payload):
                raise RuntimeError("GitHub changed-file list may be truncated; HEAD reconciliation remains required.")
        if not relevant(payload):
            print("No publication data changed; no CM signal sent.")
            return None
        return payload
    request = urllib.request.Request(
        f"https://api.github.com/repos/{REPOSITORY}/commits/main",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "ACE-CM-import",
                 "Authorization": "Bearer " + os.environ["GH_TOKEN"]})
    with urllib.request.urlopen(request, timeout=30) as response:
        commit = json.load(response)["sha"]
    return {"repository": {"full_name": REPOSITORY}, "ref": "refs/heads/main",
            "after": commit, "deleted": False, "forced": False,
            "commits": [{"modified": [PREFIX + "catalog.json"]}]}


def main():
    payload = signal()
    if payload is None:
        return
    url = os.environ.get("CM_WEBHOOK_URL", "")
    secret = os.environ.get("CM_WEBHOOK_SECRET", "")
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.path != "/hooks/github/post-results" or parsed.query or parsed.fragment
            or len(secret) < 32):
        raise RuntimeError("Configure CM_WEBHOOK_URL (HTTPS import-only endpoint) and CM_WEBHOOK_SECRET.")
    body = json.dumps(payload, separators=(",", ":")).encode()
    delivery = "actions-" + os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    transport = urllib.request.build_opener(NoRedirect())
    request = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json", "X-GitHub-Event": "push",
        "X-GitHub-Delivery": delivery, "X-Hub-Signature-256": signature})
    for attempt in range(10):
        try:
            with transport.open(request, timeout=30) as response:
                receipt = json.load(response)
                if response.status != 202 or receipt.get("ok") is not True:
                    raise RuntimeError("CM did not acknowledge the import signal.")
            print(f"CM acknowledged delivery {delivery} for commit {payload['after']}. Not a publication approval.")
            return
        except urllib.error.HTTPError as error:
            if error.code not in (408, 429, 500, 502, 503, 504):
                raise RuntimeError(f"CM rejected the webhook (HTTP {error.code}). Check configuration.") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        if attempt == 9:
            raise RuntimeError("CM unavailable after bounded retries; scheduled HEAD reconciliation will retry.")
        print(f"CM transport unavailable; retry {attempt + 1}/9.")
        time.sleep(min(60, 2 ** attempt))


if __name__ == "__main__":
    main()
