import hashlib
import hmac
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import urllib.error


spec = importlib.util.spec_from_file_location(
    "notify_cm", Path(__file__).resolve().parents[1] / "tools" / "notify_cm.py")
sender = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sender)


class NotificationTransportTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(sender.os.environ, {
            "CM_WEBHOOK_URL": "https://fixture.invalid/hooks/github/post-results",
            "CM_WEBHOOK_SECRET": "fixture-secret-not-a-credential-123",
            "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_EVENT_NAME": "schedule", "GH_TOKEN": "fixture-token",
        })
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.payload = {"after": "a" * 40}

    def response(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.status = 202
        response.read.return_value = b'{"ok":true,"state":"received"}'
        return response

    def test_unavailable_cm_retries_identical_signed_delivery(self):
        transport = Mock()
        transport.open.side_effect = [urllib.error.URLError("fixture unavailable"), self.response()]
        with patch.object(sender, "signal", return_value=self.payload), \
                patch.object(sender.urllib.request, "build_opener", return_value=transport), \
                patch.object(sender.time, "sleep") as sleep:
            sender.main()
        first, second = [call.args[0] for call in transport.open.call_args_list]
        self.assertIs(first, second)
        self.assertEqual(first.get_header("X-github-delivery"), "actions-123-1")
        self.assertEqual(first.get_header("X-hub-signature-256"), "sha256=" + hmac.new(
            sender.os.environ["CM_WEBHOOK_SECRET"].encode(), first.data, hashlib.sha256).hexdigest())
        sleep.assert_called_once_with(1)

    def test_retries_are_bounded_and_authentication_failure_is_not_retried(self):
        for failure, calls in [(urllib.error.URLError("outage"), 10),
                               (urllib.error.HTTPError("https://fixture.invalid", 403, "denied", {}, None), 1)]:
            transport = Mock()
            transport.open.side_effect = failure
            with self.subTest(failure=type(failure).__name__), \
                    patch.object(sender, "signal", return_value=self.payload), \
                    patch.object(sender.urllib.request, "build_opener", return_value=transport), \
                    patch.object(sender.time, "sleep"), self.assertRaises(RuntimeError):
                sender.main()
            self.assertEqual(transport.open.call_count, calls)

    def test_scheduled_reconciliation_signals_current_head_after_lost_push(self):
        response = self.response()
        response.read.return_value = json.dumps({"sha": "b" * 40}).encode()
        with patch.object(sender.urllib.request, "urlopen", return_value=response):
            payload = sender.signal()
        self.assertEqual(payload["after"], "b" * 40)
        self.assertEqual(payload["ref"], "refs/heads/main")
        self.assertEqual(payload["repository"]["full_name"], sender.REPOSITORY)
        self.assertTrue(sender.relevant(payload))

    def test_documentation_push_never_opens_transport(self):
        with tempfile.TemporaryDirectory() as directory:
            event = Path(directory) / "event.json"
            event.write_text(json.dumps({"ref": "refs/heads/main", "commits": [
                {"modified": ["Championship Manager/VSC_INTEGRATION.md"]}]}))
            with patch.dict(sender.os.environ, {"GITHUB_EVENT_NAME": "push", "GITHUB_EVENT_PATH": str(event)}), \
                    patch.object(sender.urllib.request, "build_opener") as opener:
                sender.main()
            opener.assert_not_called()

    def test_actions_payload_without_changed_files_resolves_exact_push_range(self):
        response = self.response()
        response.read.return_value = json.dumps({"files": [
            {"filename": "Championship Manager/catalog.json"}]}).encode()
        payload = {"ref": "refs/heads/main", "before": "a" * 40, "after": "b" * 40,
                   "repository": {"full_name": sender.REPOSITORY}, "commits": [{"id": "b" * 40}]}
        with patch.dict(sender.os.environ, {"GITHUB_EVENT_NAME": "push", "GITHUB_EVENT_PATH": "fixture"}), \
                patch.object(sender.Path, "read_text", return_value=json.dumps(payload)), \
                patch.object(sender.urllib.request, "urlopen", return_value=response) as fetch:
            discovered = sender.signal()
        self.assertTrue(sender.relevant(discovered))
        self.assertEqual(discovered["after"], "b" * 40)
        self.assertTrue(fetch.call_args.args[0].full_url.endswith("compare/" + "a" * 40 + "..." + "b" * 40))
        response.read.return_value = json.dumps({"files": [
            {"filename": "Championship Manager/VSC_INTEGRATION.md"}]}).encode()
        with patch.dict(sender.os.environ, {"GITHUB_EVENT_NAME": "push", "GITHUB_EVENT_PATH": "fixture"}), \
                patch.object(sender.Path, "read_text", return_value=json.dumps(payload)), \
                patch.object(sender.urllib.request, "urlopen", return_value=response), \
                patch.object(sender.urllib.request, "build_opener") as transport:
            sender.main()
        transport.assert_not_called()

    def test_configuration_cannot_expose_a_dashboard_or_embed_secrets_in_url(self):
        for url in ("http://fixture.invalid/hooks/github/post-results",
                    "https://fixture.invalid/", "https://user:secret@fixture.invalid/hooks/github/post-results",
                    "https://fixture.invalid/hooks/github/post-results?token=secret"):
            with self.subTest(url=url), patch.dict(sender.os.environ, {"CM_WEBHOOK_URL": url}), \
                    patch.object(sender, "signal", return_value=self.payload), \
                    patch.object(sender.urllib.request, "build_opener") as opener, \
                    self.assertRaises(RuntimeError):
                sender.main()
            opener.assert_not_called()

    def test_redirect_cannot_forward_signature_and_body(self):
        request = sender.urllib.request.Request(
            "https://fixture.invalid/hooks/github/post-results", data=b"private-body")
        with self.assertRaises(urllib.error.HTTPError):
            sender.NoRedirect().redirect_request(request, io.BytesIO(), 307, "redirect", {},
                                                  "https://different.invalid/receive")


if __name__ == "__main__":
    unittest.main()
