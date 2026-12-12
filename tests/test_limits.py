import io
import json
import threading
import time
import unittest
from email.utils import formatdate
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from seirei.demo import EXAMPLE
from seirei.engine import ACTIVE, Workbench
from seirei.limits import RateLimit, RequestGate, delay_hint
from seirei.pricing import arena_scores
from seirei.router import OpenRouter


def error(code=429, **headers):
    content = json.dumps({"error": {"code": code, "message": "private"}}).encode()
    return HTTPError("https://example.org", code, "error", headers, io.BytesIO(content))


class LimitsTest(unittest.TestCase):
    def test_wait_times(self):
        now = 1790000000
        self.assertEqual(delay_hint({"Retry-After": "17"}, now), 17)
        self.assertEqual(delay_hint({"retry-after": formatdate(now+11, usegmt=True)}, now), 11)
        self.assertEqual(delay_hint({"X-RateLimit-Reset": (now+33)*1000, "Retry-After": "9"}, now), 33)
        self.assertEqual(delay_hint({"X-RateLimit-Reset": now-1, "Retry-After": "nan"}, now), 0)

    def test_throttles_only_free_group_and_cancels(self):
        gate, stop = RequestGate(), Mock()
        stop.is_set.return_value = False
        with patch("seirei.limits.time.monotonic", side_effect=[101, 101.5, 101.8, 105]):
            gate.before("m/a:free", stop)
            gate.before("m/b", stop)
            stop.wait.assert_not_called()
            gate.before("m/c:free", stop)
            self.assertAlmostEqual(stop.wait.call_args.args[0], 2.3)
        stop.is_set.return_value = True
        with self.assertRaisesRegex(ValueError, "已停止"):
            gate.before("m/a", stop)

    def test_backoff_exponential_and_limited(self):
        client = OpenRouter()
        with patch.object(client.gate, "before"), patch("seirei.limits.random.uniform", return_value=0), \
             patch("seirei.router.build_opener") as opener:
            opener.return_value.open.side_effect = [error(), error(), error()]
            client.report_limit = Mock()
            with self.assertRaisesRegex(RateLimit, "429") as caught:
                client.request("chat/completions", {"model": "m/a"})
            self.assertNotIn("private", str(caught.exception))
            self.assertEqual(opener.return_value.open.call_count, 3)
            self.assertEqual([c.args[1:] for c in client.report_limit.call_args_list],
                             [(2, True), (4, True), (8, False)])

    def test_success_after_hint_and_no_duplicate(self):
        client = OpenRouter()
        with patch("seirei.limits.time.monotonic", side_effect=[100, 100, 100, 114]), \
             patch("seirei.router.build_opener") as opener, patch.object(client.stopped, "wait") as wait:
            opener.return_value.open.side_effect = [error(**{"Retry-After": "13"}), io.BytesIO(b'{"ok": true}')]
            self.assertEqual(client.request("chat/completions", {"model": "m/a"}), {"ok": True})
            wait.assert_called_once_with(13)
            self.assertEqual(opener.return_value.open.call_count, 2)

    def test_long_delay_and_other_errors_are_not_retried(self):
        for code in [401, 402, 403, 429, 500]:
            with self.subTest(code=code), patch("seirei.router.build_opener") as opener:
                opener.return_value.open.side_effect = error(code, **{"Retry-After": "600"})
                with self.assertRaisesRegex(ValueError, str(code)):
                    OpenRouter().request("chat/completions", {"model": "m/a"})
                self.assertEqual(opener.return_value.open.call_count, 1)

    def test_stop_during_backoff(self):
        reported = threading.Event()
        client = OpenRouter()
        client.report_limit = lambda *_: reported.set()
        with patch.object(client, "_request_once", side_effect=RateLimit({"Retry-After": "55"})) as send:
            thread = threading.Thread(target=lambda: self.assertRaises(
                ValueError, client.request, "chat/completions", {"model": "m/a"}))
            thread.start()
            self.assertTrue(reported.wait(2))
            client.stopped.set()
            thread.join(2)
            self.assertFalse(thread.is_alive())
            send.assert_called_once()

    def test_selective_retry_keeps_cap_and_original(self):
        app = Workbench(EXAMPLE, Mock(), key="stub")
        models = ["x/a", "x/b"]
        self.enterContext(patch.dict(arena_scores(), dict.fromkeys(models, 1300)))
        data = {"kind": "proposals", "topK": 1, "extraModels": ["x/b"], "maxTokens": 123, "prompt": "topic"}
        catalog = [{"id": m, "pricing": {"prompt": "0", "completion": "0"}} for m in models]
        with patch.object(OpenRouter, "request", return_value={"data": catalog}):
            price = app.estimate(data)

        def complete(task):
            job = app.get(app.start(task)["id"])
            end = time.monotonic()+3
            while job.view(short=True)["state"] in ACTIVE:
                self.assertLess(time.monotonic(), end)
                time.sleep(.005)
            return job

        good = {"title": "test", "content": "proposal"}
        def generate(model, task):
            if model == "x/a":
                raise RateLimit()
            return good
        with patch.object(OpenRouter, "propose", side_effect=generate):
            source = complete(data | {"models": models, "quoteId": price["quoteId"]})
        for change in [{"models": models}, {"models": ["x/a"], "demo": True}, {"models": ["x/c"]}]:
            with self.assertRaises(ValueError):
                app.start({"retryOf": source.id} | change)
        before = source.view()
        with patch.object(OpenRouter, "request", return_value={"choices": [
                {"message": {"content": json.dumps(good)}}]}) as sent:
            job = complete({"retryOf": source.id, "models": ["x/a"], "maxTokens": 9999, "prompt": "fake"})
        self.assertEqual(sent.call_count, 1)
        self.assertEqual(sent.call_args.args[1]["max_tokens"], 123)
        self.assertEqual(job.task["prompt"], data["prompt"])
        self.assertEqual(job.task["models"], ["x/a"])
        self.assertNotIn("topKMode", job.task)
        self.assertNotIn("extraModels", job.task)
        self.assertEqual(before, source.view())
