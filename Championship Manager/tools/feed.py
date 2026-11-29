#!/usr/bin/env python3
"""Validate and render the CM content feed. This module never sends Discord messages."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

TOKEN = re.compile(r"\{\{(driver|emoji|link):([a-z0-9_]+)\}\}")
SNOWFLAKE = re.compile(r"[0-9]{17,20}\Z")
STATES = {"draft", "ready", "archived", "cancelled"}
CATEGORIES = ["practice_highlights", "forecast", "pre_race_briefing", "qualifying_report",
              "race_results", "stewarding_review", "race_insights", "standings", "next_round_forecast",
              "pre_race_announcement", "race_results_announcement", "temporary_results"]
BAD_TEXT = ("\ufffd", "â€", "Ã©", "Ã¨", "ð\x9f", "&nbsp;", "&#", "\\n")


class FeedError(ValueError):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def asset_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise FeedError("Invalid feed path")
    candidate = Path(relative)
    if candidate.is_absolute() or any(part in {"..", "."} for part in relative.split("/")):
        raise FeedError(f"Unsafe feed path: {relative}")
    path = (root / candidate).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise FeedError(f"Missing or escaped feed path: {relative}")
    return path


def checked_bytes(root: Path, item: dict) -> bytes:
    data = asset_path(root, item["path"]).read_bytes()
    if digest(data) != item["sha256"]:
        raise FeedError(f"SHA-256 mismatch: {item['path']}")
    if "size_bytes" in item and len(data) != item["size_bytes"]:
        raise FeedError(f"Byte size mismatch: {item['path']}")
    return data


def timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError) as exc:
        raise FeedError("Expected an ISO-8601 date/time with UTC offset") from exc
    if parsed.tzinfo is None:
        raise FeedError("A scheduled date/time must include a UTC offset")
    return parsed


OWNER_APPROVAL_PHASES = {"pre_race", "pre_race_briefing", "race_day_announcement"}


def owner_approval_fingerprint(manifest: dict) -> str:
    """Bind explicit approval to the full supplied package; draft -> ready is permitted."""
    content = {key: value for key, value in manifest.items() if key not in {"owner_approval", "status"}}
    return digest(json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def validate_owner_approval(manifest: dict) -> None:
    if manifest.get("phase") not in OWNER_APPROVAL_PHASES or manifest.get("status") != "ready":
        return
    approval = manifest.get("owner_approval")
    if not isinstance(approval, dict) or approval.get("mode") != "explicit_owner_confirmation":
        raise FeedError("Pre-race pack requires explicit owner approval; no timeout approval")
    if approval.get("revision") != manifest.get("revision") or approval.get("content_sha256") != owner_approval_fingerprint(manifest):
        raise FeedError("Owner approval does not match this package version")
    timestamp(approval.get("approved_at"))


def utf16_units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def validate_template(text: str, drivers: dict, emojis: dict, mention_everyone: bool = False) -> None:
    if text.startswith("\ufeff") or any(item in text for item in BAD_TEXT):
        raise FeedError("BOM, mojibake or escaped text found in template")
    if "@" in text or re.search(r"<a?:|<@[!&]?", text):
        raise FeedError("Templates must use stable driver/emoji tokens")
    for kind, key in TOKEN.findall(text):
        registry = drivers if kind == "driver" else (emojis if kind == "emoji" else {"results_start": True})
        if key not in registry:
            raise FeedError(f"Unknown {kind} key: {key}")
    plain = TOKEN.sub("", text)
    if "{{" in plain or "}}" in plain:
        raise FeedError("Malformed template token")
    if re.search(r"(?<!\\)_", re.sub(r"https://\S+", "URL", plain)):
        raise FeedError("Escape underscores in display text")
    if re.search(r"(?m)^(?:\t| {4,})", text):
        raise FeedError("Avoid code-block indentation; use normal lines and bullets")
    if text.count("**") % 2:
        raise FeedError("Unbalanced bold formatting")
    if re.search(r"\*\*\{\{driver:|\{\{driver:[^}]+\}\}\*\*", text):
        raise FeedError("Driver mentions must stay outside bold formatting")
    paragraphs = text.strip().split("\n\n")
    if not paragraphs[0].startswith("# "):
        raise FeedError("Post requires a title")
    for paragraph in paragraphs[1:]:
        if paragraph.startswith("https://"):
            continue
        if not paragraph.startswith("{{emoji:checked}} "):
            raise FeedError("Every section must start with the checked emoji token")
    # Validate against maximum-length IDs before a CM database is connected.
    conservative = TOKEN.sub(lambda match: "<@12345678901234567890>" if match[1] == "driver"
                             else ("<:d_:12345678901234567890>" if match[1] == "emoji" else
                                   "https://discord.com/channels/12345678901234567890/12345678901234567890/12345678901234567890"), text)
    if mention_everyone:
        conservative = "@everyone\n" + conservative
    if utf16_units(conservative) > 2000:
        raise FeedError("Rendered post would exceed 2,000 UTF-16 units")


def validate(root: Path) -> tuple[dict, list[dict]]:
    catalog = read_json(root / "catalog.json")
    if catalog.get("schema_version") != 1:
        raise FeedError("Unsupported catalog version")
    required_configs = {"config/publication.json", "config/identities.json", "config/emojis.json", "config/stewarding.json"}
    if set(catalog.get("config_sha256", {})) != required_configs:
        raise FeedError("Catalog must pin every runtime configuration")
    for name, expected in catalog["config_sha256"].items():
        if digest(asset_path(root, name).read_bytes()) != expected:
            raise FeedError(f"Configuration digest mismatch: {name}")
    if catalog.get("stewarding_history"):
        history = json.loads(checked_bytes(root, catalog["stewarding_history"]).decode("utf-8"))
        for entry in history["reviews"]:
            checked_bytes(root, entry)
    drivers = read_json(root / "config/identities.json")["drivers"]
    emojis = read_json(root / "config/emojis.json")["emojis"]
    sequence_ids, post_ids, manifests = set(), set(), []
    for entry in catalog["sequences"]:
        manifest = json.loads(checked_bytes(root, entry).decode("utf-8"))
        for field in ("sequence_id", "revision", "status", "phase", "league_id", "round", "scheduled_at"):
            if manifest[field] != entry[field]:
                raise FeedError(f"Catalog/manifest disagreement: {field}")
        validate_sequence_metadata(manifest)
        validate_owner_approval(manifest)
        validate_stewarding_gate(root, manifest)
        validate_temporary_results(root, manifest)
        sid = manifest["sequence_id"]
        if sid in sequence_ids or manifest["status"] not in STATES:
            raise FeedError("Duplicate sequence or invalid status")
        sequence_ids.add(sid)
        if manifest.get("schema_version") != 1 or type(manifest["revision"]) is not int or manifest["revision"] < 1:
            raise FeedError("Unsupported manifest version/revision")
        if manifest["scheduled_at"] is not None:
            start = timestamp(manifest["scheduled_at"])
        elif manifest["status"] == "ready":
            raise FeedError("Ready sequence requires explicit scheduled_at")
        if manifest.get("expires_at") is not None:
            if manifest["scheduled_at"] is None or timestamp(manifest["expires_at"]) <= start:
                raise FeedError("expires_at must be after scheduled_at")
        if manifest["phase"] == "post_race" and manifest["status"] == "ready" and manifest.get("race_review_complete") is not True:
            raise FeedError("Post-race publication requires completed race review")
        if not manifest["posts"]:
            raise FeedError("Sequence has no posts")
        actual_order = [post["order"] for post in manifest["posts"]]
        if actual_order != list(range(1, len(actual_order) + 1)):
            raise FeedError("Posts must be stored in contiguous publication order")
        categories = [post["category"] for post in manifest["posts"]]
        if any(category not in CATEGORIES for category in categories):
            raise FeedError("Unknown post category")
        if [CATEGORIES.index(category) for category in categories] != sorted(CATEGORIES.index(category) for category in categories):
            raise FeedError("Category publication order is invalid")
        for post in manifest["posts"]:
            if post["post_id"] in post_ids:
                raise FeedError("Post IDs must be globally unique")
            post_ids.add(post["post_id"])
            validate_post_policy(post)
            if post["kind"] == "text":
                if post["content"]["format"] != "cm-template-v1":
                    raise FeedError("Unsupported content format")
                content = checked_bytes(root, post["content"]).decode("utf-8")
                validate_template(content, drivers, emojis, post["mention_everyone"])
                if post["category"] == "race_results_announcement" and "{{link:results_start}}" not in content:
                    raise FeedError("Results announcement requires its complete-results link")
            elif post["content"] is not None or not post["attachments"]:
                raise FeedError("Media post requires images and null content")
            validate_presentation(post)
            filenames = set()
            for attachment in post["attachments"]:
                data = checked_bytes(root, attachment)
                if attachment["filename"] in filenames or Path(attachment["filename"]).name != attachment["filename"]:
                    raise FeedError("Attachment filename must be unique and contain no directories")
                filenames.add(attachment["filename"])
                if attachment["content_type"] != "image/png" or not data.startswith(b"\x89PNG\r\n\x1a\n"):
                    raise FeedError("Expected a real PNG attachment")
        manifests.append(manifest)
    for manifest in manifests:
        for dependency in manifest.get("requires_sequences", []):
            if dependency not in sequence_ids or dependency == manifest["sequence_id"]:
                raise FeedError("Unknown or self-referencing sequence prerequisite")
        if manifest["phase"] == "results_announcement":
            posts = manifest["posts"]
            if len(posts) != 3 or [p["kind"] for p in posts] != ["text", "media", "media"]:
                raise FeedError("Results announcement requires text, result posters, remaining posters")
            target = manifest.get("link_targets", {}).get("results_start", {})
            source = next((m for m in manifests if m["sequence_id"] == target.get("sequence_id")), None)
            if source is None or target.get("post_id") != source["posts"][0]["post_id"]:
                raise FeedError("Results link must target the first source-sequence message")
            if source["sequence_id"] not in manifest.get("requires_sequences", []):
                raise FeedError("Results announcement must wait for its full source sequence")
    validate_dependencies(manifests)
    return catalog, manifests


def advance_outstanding(active: int, maximum_events: int, award: int) -> dict:
    """Pure transition; CM applies it once per unique approved decision in a DB transaction."""
    if type(active) is not int or active not in {0, 1, 2}:
        raise FeedError("Active outstanding counter must be 0, 1 or 2")
    if type(maximum_events) is not int or maximum_events < 0:
        raise FeedError("Invalid outstanding threshold history")
    if type(award) is not int or award not in {1, 2, 3}:
        raise FeedError("Outstanding award must be 1, 2 or 3")
    thresholds, after = divmod(active + award, 3)
    events = []
    for index in range(1, thresholds + 1):
        reached = maximum_events + index
        events.append({"maximum_event": reached, "counter_reset_to": 0,
                       "ban_required": "round_ban" if reached == 1 else ("league_ban" if reached == 2 else None)})
    return {"active_counter_before": active, "award": award,
            "active_counter_after": after, "maximum_events_after": maximum_events + thresholds,
            "threshold_events": events}


def validate_stewarding_gate(root: Path, manifest: dict) -> None:
    if manifest["phase"] not in {"post_race", "results_announcement"}:
        return
    reference = manifest.get("stewarding_review")
    if reference is None:
        if manifest["status"] == "ready":
            raise FeedError("Final organizer stewarding decision set is required before publication")
        return
    review = json.loads(checked_bytes(root, reference).decode("utf-8"))
    if (review["league_id"], review["round"]) != (manifest["league_id"], manifest["round"]):
        raise FeedError("Stewarding review belongs to a different round")
    identifiers = set()
    numeric = False
    for decision in review["decisions"]:
        if decision["decision_id"] in identifiers:
            raise FeedError("Duplicate stewarding decision ID")
        identifiers.add(decision["decision_id"])
        kind, value = decision["type"], decision.get("value")
        if kind == "time_penalty":
            if type(value) is not int or value not in {5, 20}:
                raise FeedError("Time penalty must be 5 or 20 seconds")
            numeric = True
        elif kind == "points_deduction":
            if type(value) is not int or value != 10:
                raise FeedError("Points deduction must be 10")
            numeric = True
        elif kind == "outstanding_penalty":
            if type(value) is not int or value not in {1, 2, 3}:
                raise FeedError("Outstanding award must be 1, 2 or 3")
            mode = decision.get("outstanding_mode")
            if review.get("state") != "archived" and mode != "award":
                raise FeedError("Live outstanding decisions must explicitly award units")
            if mode not in {"award", "snapshot"}:
                raise FeedError("Outstanding decision requires award/snapshot semantics")
        elif kind not in {"round_ban", "league_ban", "servers_discord_ban"}:
            raise FeedError("Unknown stewarding decision type")
    if manifest["status"] != "ready":
        return
    if review.get("state") != "approved" or review.get("organizer_supplied") is not True or not review.get("approval_reference"):
        raise FeedError("Organizer must supply and approve the final decision set, including an empty set")
    state = review.get("numeric_application_state")
    if numeric and state != "acsm_verified":
        raise FeedError("ACSM numeric penalties must be verified before publication")
    if not numeric and state not in {"not_required", "acsm_verified"}:
        raise FeedError("Stewarding reconciliation remains incomplete")
    snapshot = review.get("result_snapshot_sha256")
    if not isinstance(snapshot, str) or not re.fullmatch(r"[a-f0-9]{64}", snapshot) or snapshot != manifest.get("result_snapshot_sha256"):
        raise FeedError("Publication must be regenerated from the verified final result snapshot")


def validate_sequence_metadata(manifest: dict) -> None:
    expected = {
        "pre_race": ["practice_highlights", "forecast"],
        "pre_race_briefing": ["pre_race_briefing"],
        "post_race": ["qualifying_report", "race_results", "stewarding_review", "race_insights", "standings", "next_round_forecast"],
        "race_day_announcement": ["pre_race_announcement"],
        "results_announcement": ["race_results_announcement"],
        "temporary_results": ["temporary_results"],
    }
    phase = manifest.get("phase")
    if phase not in expected:
        raise FeedError("Unsupported sequence phase")
    if not isinstance(manifest.get("round"), int) or isinstance(manifest["round"], bool) or manifest["round"] < 1:
        raise FeedError("Invalid round number")
    categories = list(dict.fromkeys(post["category"] for post in manifest["posts"]))
    if any(category not in expected[phase] for category in categories):
        raise FeedError("Post category does not belong in this sequence phase")
    if manifest.get("status") == "ready" and categories != expected[phase]:
        raise FeedError("Ready sequence is missing required publication stages")
    if phase == "race_day_announcement" and manifest.get("status") == "ready":
        date = manifest.get("race_date")
        scheduled = timestamp(manifest["scheduled_at"])
        from datetime import timedelta
        cet = timezone(timedelta(hours=1))
        local = scheduled.astimezone(cet)
        if local.date().isoformat() != date or (local.hour, local.minute, local.second) != (9, 0, 0):
            raise FeedError("Race announcement must be on race_date at 09:00 CET")


def temporary_results_times(race_date: str) -> tuple[datetime, datetime]:
    """Owner's fixed CET cadence; do not silently substitute summer CEST."""
    try:
        day = datetime.strptime(race_date, "%Y-%m-%d")
    except (ValueError, TypeError) as exc:
        raise FeedError("Temporary results require a Saturday race_date") from exc
    if day.weekday() != 5:
        raise FeedError("Temporary results require a Saturday race_date")
    cet = timezone(timedelta(hours=1))
    scheduled = day.replace(hour=19, minute=30, tzinfo=cet)
    deadline = (day + timedelta(days=1)).replace(hour=15, tzinfo=cet)
    return scheduled, deadline


def validate_temporary_results(root: Path, manifest: dict) -> None:
    if manifest.get("phase") != "temporary_results":
        return
    scheduled, deadline = temporary_results_times(manifest.get("race_date"))
    if timestamp(manifest.get("scheduled_at")) != scheduled:
        raise FeedError("Temporary results must start Saturday at 19:30 CET")
    posts = manifest.get("posts", [])
    if (len(posts) != 1 or posts[0].get("kind") != "text"
            or posts[0].get("category") != "temporary_results"
            or len(posts[0].get("attachments", [])) != 1
            or posts[0].get("presentation", {}).get("mode") != "direct"):
        raise FeedError("Temporary results require one text post with one direct PNG")
    if manifest.get("race_review_complete") is not False or manifest.get("stewarding_review"):
        raise FeedError("Temporary results must stay separate from final review approval")
    if manifest.get("requires_sequences"):
        raise FeedError("Temporary results must not wait for a final-results sequence")
    reference = manifest.get("temporary_snapshot")
    if not isinstance(reference, dict):
        raise FeedError("Temporary results require a completed-session snapshot")
    snapshot = json.loads(checked_bytes(root, reference).decode("utf-8"))
    if (snapshot.get("league_id"), snapshot.get("round"), snapshot.get("race_date")) != (
            manifest["league_id"], manifest["round"], manifest["race_date"]):
        raise FeedError("Temporary source snapshot belongs to a different event")
    for field, kind in (("qualifying", "QUALIFY"), ("race", "RACE")):
        session = snapshot.get(field, {})
        if (session.get("session_type") != kind or session.get("completed") is not True
                or not session.get("classification")
                or not re.fullmatch(r"[a-f0-9]{64}", session.get("sha256", ""))):
            raise FeedError("Temporary results need both completed qualifying and race exports")
        source_time = timestamp(session.get("date"))
        if source_time.astimezone(scheduled.tzinfo).date() != scheduled.date():
            raise FeedError("Temporary source session belongs to a different race day")
    if timestamp(snapshot.get("report_deadline")) != deadline:
        raise FeedError("Report deadline must be Sunday at 15:00 CET")
    content = checked_bytes(root, posts[0]["content"]).decode("utf-8")
    report_url = snapshot.get("report_channel_url", "")
    if (not re.fullmatch(r"https://discord\.com/channels/[0-9]{17,20}/[0-9]{17,20}", report_url)
            or report_url not in content
            or f"<t:{int(deadline.timestamp())}:R>" not in content
            or "TEMPORARY RESULTS" not in content
            or "pending race review" not in content.lower()
            or "final results will be posted sunday evening" not in content.lower()):
        raise FeedError("Temporary post needs its status, report link/countdown and Sunday evening notice")
    if re.search(r"\b\d+\s*(?:pts?|points?)\b", content, re.IGNORECASE):
        raise FeedError("Temporary results must not publish points")


def validate_dependencies(manifests: list[dict]) -> None:
    by_id = {manifest["sequence_id"]: manifest for manifest in manifests}
    visiting, done = set(), set()

    def visit(sid):
        if sid in visiting:
            raise FeedError("Cyclic publication dependency")
        if sid in done:
            return
        visiting.add(sid)
        for dependency in by_id[sid].get("requires_sequences", []):
            if dependency not in by_id:
                raise FeedError("Unknown publication dependency")
            visit(dependency)
        visiting.remove(sid)
        done.add(sid)

    for sid in by_id:
        visit(sid)
    for announcement in manifests:
        if announcement["phase"] != "results_announcement":
            continue
        target = announcement["link_targets"]["results_start"]
        source = by_id[target["sequence_id"]]
        if source["phase"] != "post_race" or (source["league_id"], source["round"]) != (announcement["league_id"], announcement["round"]):
            raise FeedError("Announcement must reference this round's complete Results sequence")
        posts = announcement["posts"]
        if posts[0]["attachments"]:
            raise FeedError("Announcement message 1 must contain text only")
        source_images = [asset for post in source["posts"] for asset in post["attachments"]]
        individual = [asset for asset in source_images if asset.get("role") == "race_classification"]
        teams = [asset for asset in source_images if asset.get("role") == "team_standings"]
        if len(individual) != 1 or len(teams) != 1:
            raise FeedError("Results source needs one individual classification and one team standings poster")
        first = individual + teams
        selected = {asset["path"] for asset in first}
        remaining = [asset for asset in source_images if asset["path"] not in selected]
        if posts[1]["attachments"] != first or posts[2]["attachments"] != remaining:
            raise FeedError("Announcement must include the two results posters then every remaining source poster exactly in order")


def validate_presentation(post: dict) -> None:
    presentation = post.get("presentation", {})
    mode = presentation.get("mode")
    if mode == "direct":
        if len(post["attachments"]) > 10:
            raise FeedError("Direct messages permit at most ten attachments")
        if presentation.get("screens"):
            raise FeedError("Direct posters cannot contain carousel screens")
        return
    if mode != "carousel":
        raise FeedError("Unknown presentation mode")
    if post["category"] in {"practice_highlights", "pre_race_briefing", "race_results", "standings", "forecast", "next_round_forecast", "pre_race_announcement", "temporary_results"}:
        raise FeedError("This category keeps its posters directly visible")
    if post["category"] == "race_results_announcement" and post["order"] != 3:
        raise FeedError("Only the third results announcement is a carousel")
    screens = presentation.get("screens", [])
    if len(screens) < 2 or [screen["attachment_path"] for screen in screens] != [a["path"] for a in post["attachments"]]:
        raise FeedError("Carousel screens must cover every source poster in order")
    title = presentation.get("title", "")
    if not title or len(title) > 100:
        raise FeedError("Carousel needs a short clear heading")
    for screen in screens:
        if not screen.get("label") or len(screen["label"]) > 100:
            raise FeedError("Each screen needs a clear label")


def render_carousel(post: dict, page: int, viewer_key: str) -> dict:
    """Return a one-image embed update plus its file descriptor for CM to upload."""
    validate_presentation(post)
    if post["presentation"]["mode"] != "carousel":
        raise FeedError("Post is not a carousel")
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,48}", viewer_key):
        raise FeedError("Invalid persistent viewer key")
    screens = post["presentation"]["screens"]
    if type(page) is not int or page < 0 or page >= len(screens):
        raise FeedError("Invalid carousel page")
    screen = screens[page]
    asset = post["attachments"][page]
    heading = f"{post['presentation']['title']} | {screen['label']} ({page + 1}/{len(screens)})"
    message = {
        "embeds": [{"title": heading, "color": 0x0755FF,
                    "image": {"url": "attachment://" + asset["filename"]},
                    "footer": {"text": f"ACE / Page {page + 1} of {len(screens)}"}}],
        "components": [{"type": 1, "components": [
            {"type": 2, "style": 2, "label": "Previous", "custom_id": f"cm:viewer:{viewer_key}:previous", "disabled": page == 0},
            {"type": 2, "style": 2, "label": "Next", "custom_id": f"cm:viewer:{viewer_key}:next", "disabled": page == len(screens) - 1}]}],
        "allowed_mentions": {"parse": [], "users": [], "roles": [], "replied_user": False},
    }
    return {"message": message, "upload": asset, "page": page}


def validate_post_policy(post: dict) -> None:
    if post.get("kind") not in {"text", "media"}:
        raise FeedError("Unknown message kind")
    announcement = post["category"] in {"pre_race_announcement", "race_results_announcement"}
    if post["destination_key"] != ("announcements" if announcement else "results"):
        raise FeedError("Message routed to the wrong logical channel")
    must_ping = post["order"] == 1 and post["category"] in {
        "practice_highlights", "pre_race_announcement", "race_results_announcement", "temporary_results"}
    if post.get("mention_everyone") is not must_ping:
        raise FeedError("Invalid everyone policy")
    if post["kind"] == "media" and post["mention_everyone"]:
        raise FeedError("Media follow-ups cannot ping everyone")


def native_emoji(binding: dict, expected_name: str) -> str:
    """Serialize the bound guild emoji, preserving every underscore literally."""
    ident, name = binding.get("id"), binding.get("name")
    animated = binding.get("animated", False)
    if (not isinstance(ident, str) or not SNOWFLAKE.fullmatch(ident)
            or not isinstance(name, str) or name != expected_name
            or not re.fullmatch(r"[A-Za-z0-9_]{2,32}", name)
            or type(animated) is not bool):
        raise FeedError("Resolve destination guild emoji with its exact name, ID and animation flag")
    return f"<{'a' if animated else ''}:{name}:{ident}>"


def finalize_discord_content(content: str, *, emoji_tokens: list[str], mention_ids: list[str]) -> str:
    """Last boundary for both create and edit; repair names only for already-bound emoji IDs.

    Counts/IDs must come from canonical rendering, never from a damaged copy of the text.
    Unrecognized IDs, lost delimiters and HTML/double escaping fail before transmission.
    """
    canonical = {}
    for token in emoji_tokens:
        match = re.fullmatch(r"<a?:[A-Za-z0-9_]{2,32}:([0-9]{17,20})>", token)
        if not match:
            raise FeedError("Expected a canonical native emoji token")
        if match[1] in canonical and canonical[match[1]] != token:
            raise FeedError("Conflicting bindings for one emoji ID")
        canonical[match[1]] = token

    # A historical damaged name such as d or d\\_ is recoverable only by a known bound ID.
    def restore(match):
        ident = match[1]
        if ident not in canonical:
            raise FeedError("Outgoing custom emoji ID is not bound to this rendering")
        return canonical[ident]

    content = re.sub(r"<a?:[^:\n<>]+:([0-9]{17,20})>", restore, content)
    actual_emojis = re.findall(r"<a?:[A-Za-z0-9_]{2,32}:[0-9]{17,20}>", content)
    actual_mentions = re.findall(r"<@([0-9]{17,20})>", content)
    if sorted(actual_emojis) != sorted(emoji_tokens) or sorted(actual_mentions) != sorted(mention_ids):
        raise FeedError("Discord tokens were escaped, stripped or changed after rendering")
    stripped = re.sub(r"<a?:[A-Za-z0-9_]{2,32}:[0-9]{17,20}>|<@[0-9]{17,20}>", "", content)
    if ("{{" in content or "}}" in content or "<:" in stripped or "<a:" in stripped
            or "<@" in stripped or re.search(r"&(?:lt|gt);|&#(?:0*60|x0*3c);", content, re.IGNORECASE)
            or re.search(r"\\[<>]|<\\[:@]", content)
            or re.search(r":d_?:", stripped)):
        raise FeedError("Unresolved or malformed Discord markup in outgoing content")
    if utf16_units(content) > 2000:
        raise FeedError("Rendered Discord content exceeds 2,000 UTF-16 units")
    return content


def render_template(content: str, identities: dict, emoji_registry: dict, bindings: dict, *,
                    mention_everyone: bool = False, driver_mode: str = "native", prefix: str = "",
                    link_context: str = "delivery ledger") -> dict:
    """One writing engine for CM, manual copy and TEST. Do not transform its result."""
    if driver_mode not in {"native", "handles", "names"}:
        raise FeedError("Unsupported driver rendering mode")
    if content:
        validate_template(content, identities, emoji_registry, mention_everyone)
    mention_ids, emoji_tokens = [], []

    def replacement(match):
        kind, key = match.groups()
        if kind == "driver":
            if driver_mode != "native":
                driver = identities[key]
                handle = driver.get("known_discord_handle")
                if driver_mode == "handles" and handle:
                    return "@" + handle
                return driver["display_name"].replace("_", "\\_")
            value = bindings.get("drivers", {}).get(key)
            if not isinstance(value, str) or not SNOWFLAKE.fullmatch(value):
                raise FeedError(f"Resolve driver in CM database: {key}")
            mention_ids.append(value)
            return f"<@{value}>"
        if kind == "link":
            value = bindings.get("links", {}).get(key)
            if not isinstance(value, str) or not re.fullmatch(r"https://discord\.com/channels/[0-9]{17,20}/[0-9]{17,20}/[0-9]{17,20}", value):
                raise FeedError("Resolve results_start from " + link_context)
            return value
        value = bindings.get("emojis", {}).get(key, {})
        token = native_emoji(value, emoji_registry[key]["name"])
        emoji_tokens.append(token)
        return token

    # Tokens are substituted last. No subsequent Markdown conversion or escaping.
    content = TOKEN.sub(replacement, content)
    if mention_everyone:
        content = "@everyone\n" + content
    if prefix:
        content = prefix + ("\n" + content if content else "")
    content = finalize_discord_content(content, emoji_tokens=emoji_tokens, mention_ids=mention_ids)
    return {"content": content,
            "allowed_mentions": {"parse": ["everyone"] if mention_everyone else [], "users": sorted(set(mention_ids)), "roles": [], "replied_user": False}}


def render(root: Path, post: dict, bindings: dict) -> dict:
    """Bindings come from CM's existing driver DB and destination guild emoji lookup."""
    if post['post_id'].startswith('test-'):
        raise FeedError('Use TEST/tools/render_test.py for TEST posts; production rendering is forbidden')
    validate_post_policy(post)
    content = checked_bytes(root, post["content"]).decode("utf-8") if post["kind"] == "text" else ""
    return render_template(content, read_json(root / "config/identities.json")["drivers"],
                           read_json(root / "config/emojis.json")["emojis"], bindings,
                           mention_everyone=post["mention_everyone"])


def render_manual(root: Path, post: dict, bindings: dict) -> dict:
    """Manual copy shares the engine; actual emoji binding is still required, never a shortcode."""
    if post['post_id'].startswith('test-'):
        raise FeedError("Use the dedicated TEST renderer for TEST posts")
    validate_post_policy(post)
    content = checked_bytes(root, post["content"]).decode("utf-8") if post["kind"] == "text" else ""
    identities = read_json(root / "config/identities.json")["drivers"]
    message = render_template(content, identities, read_json(root / "config/emojis.json")["emojis"],
                              bindings, mention_everyone=post["mention_everyone"], driver_mode="handles")
    unresolved = sorted({key for kind, key in TOKEN.findall(content)
                         if kind == "driver" and not identities[key].get("known_discord_handle")})
    return {"message": message, "unresolved_driver_keys": unresolved}


def delivery_key(guild_id: str, channel_id: str, sequence_id: str, post_id: str) -> str:
    # Revision deliberately excluded: a content update never creates a duplicate message.
    return "/".join((guild_id, channel_id, sequence_id, post_id))


def message_nonce(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]


def due_sequences(manifests: list[dict], now: datetime, completed: set[str] | None = None) -> list[dict]:
    if now.tzinfo is None:
        raise FeedError("now must include a timezone")
    completed = completed or set()
    ready = []
    for manifest in manifests:
        if manifest["sequence_id"] in completed:
            continue
        if manifest["status"] != "ready":
            continue
        validate_owner_approval(manifest)
        if manifest.get("phase") in OWNER_APPROVAL_PHASES and timestamp(manifest["owner_approval"]["approved_at"]) > now:
            raise FeedError("Owner approval cannot occur in the future")
        if manifest["phase"] == "post_race" and manifest.get("race_review_complete") is not True:
            raise FeedError("Post-race review is incomplete")
        if manifest["scheduled_at"] is None:
            raise FeedError("Missing publication time")
        if timestamp(manifest["scheduled_at"]) > now:
            continue
        if manifest.get("expires_at") and now >= timestamp(manifest["expires_at"]):
            continue
        if not set(manifest.get("requires_sequences", [])).issubset(completed):
            continue
        ready.append(manifest)
    return sorted(ready, key=lambda manifest: (timestamp(manifest["scheduled_at"]), manifest["sequence_id"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["validate", "list", "plan", "render", "render-manual"])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--now", help="Timezone-aware ISO-8601 timestamp for planning")
    parser.add_argument("--bindings", type=Path)
    parser.add_argument("--sequence-id")
    parser.add_argument("--post-id")
    args = parser.parse_args()
    try:
        catalog, manifests = validate(args.root)
        if args.command == "validate":
            output = {"valid": True, "sequences": len(manifests), "posts": sum(len(m["posts"]) for m in manifests)}
        elif args.command == "list":
            output = catalog
        elif args.command == "plan":
            now = timestamp(args.now) if args.now else datetime.now(timezone.utc)
            output = [{"sequence_id": m["sequence_id"], "posts": [p["post_id"] for p in m["posts"]]}
                      for m in due_sequences(manifests, now)]
        else:
            if not args.bindings or not args.sequence_id or not args.post_id:
                raise FeedError("render requires --bindings, --sequence-id and --post-id")
            manifest = next(m for m in manifests if m["sequence_id"] == args.sequence_id)
            post = next(p for p in manifest["posts"] if p["post_id"] == args.post_id)
            renderer = render_manual if args.command == "render-manual" else render
            output = renderer(args.root, post, read_json(args.bindings))
        print(json.dumps(output, ensure_ascii=False, indent=2))
    except (FeedError, KeyError, ValueError, OSError, StopIteration) as exc:
        parser.exit(1, f"Feed error: {exc}\n")


if __name__ == "__main__":
    main()
