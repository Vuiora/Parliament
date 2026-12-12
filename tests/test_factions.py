import json
import unittest
from unittest.mock import Mock, patch

from seirei.demo import EXAMPLE
from seirei.engine import Workbench
from seirei.factions import BATCH_SIZE, OUTPUT_LIMIT, local_class
from seirei.router import OpenRouter


class FactionsTest(unittest.TestCase):
    def setUp(self):
        self.app = Workbench(EXAMPLE, Mock())
        self.profiles = [{"id": f"example/model-{i}", "description": "coding and testing " * 100,
                          "pricing": {"prompt": "0.00001", "completion": "0.00002"},
                          "other": "private metadata"} for i in range(BATCH_SIZE + 2)]
        self.data = {"judge": self.profiles[0]["id"], "models": [r["id"] for r in self.profiles[1:]],
                     "prompt": "private motion", "votes": ["private votes"]}
        with patch.object(OpenRouter, "request", return_value={"data": self.profiles}) as read:
            self.price = self.app.classify(self.data)
            read.assert_called_once_with("models")
        self.confirmed = self.data | {"confirm": True, "quote": self.price["quote"]}

    def test_no_key_preview_and_confirmed_batches(self):
        self.assertEqual(self.price["batches"], 2)
        self.assertGreater(float(self.price["total"]), 0)
        with self.assertRaisesRegex(ValueError, "密钥"):
            self.app.classify(self.confirmed)
        self.app.key = "stub"
        def send(path, body):
            self.assertEqual(path, "chat/completions")
            self.assertEqual(body["model"], self.data["judge"])
            self.assertEqual(body["max_tokens"], OUTPUT_LIMIT)
            self.assertNotIn("private", str(body))
            profiles = json.loads(body["messages"][1]["content"])["models"]
            self.assertLessEqual(len(profiles), BATCH_SIZE)
            self.assertLessEqual(len(profiles[0]["profile"]), 480)
            return {"choices": [{"message": {"content": json.dumps({"groups": ["build"] * len(profiles)})}}]}
        with patch.object(OpenRouter, "request", side_effect=send) as request:
            result = self.app.classify(self.confirmed)
        self.assertEqual(request.call_count, 2)
        self.assertEqual(result["assignments"], dict.fromkeys(self.data["models"], "build"))
        self.assertFalse(self.app.classifying)
        self.app.sandbox.check.assert_not_called()
        self.assertFalse(self.app.history())

    def test_disallow_stale_or_unknown_roster_before_call(self):
        self.app.key = "test"
        with patch.object(OpenRouter, "chat") as chat:
            for change in ({"models": []}, {"judge": "other/invalid"}, {"quote": "wrong"},
                           {"models": ["example/model-1"]*2}, {"models": self.data["models"][1:]}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    self.app.classify(self.confirmed | change)
            self.app.prices._expires = 0
            with self.assertRaisesRegex(ValueError, "过期"):
                self.app.classify(self.confirmed)
            chat.assert_not_called()

    def test_malformed_second_batch_is_not_saved(self):
        self.app.key = "stub"
        for bad in ([], ["fake"], ["reason", "create"], [7]):
            with patch.object(OpenRouter,"chat",side_effect=[
                    {"groups":["reason"] * BATCH_SIZE}, {"groups":bad}]):
                with self.assertRaisesRegex(ValueError, "判别结果"):
                    self.app.classify(self.confirmed)
            self.assertFalse(self.app.classifying)

    def test_local_classifier_uses_profile_not_provider(self):
        for desc, group in [("creative fiction writing", "create"), ("code coding tools", "build"),
                            ("efficient low latency", "lean"), ("complex mathematical reasoning", "reason"),
                            ("versatile general purpose", "general")]:
            self.assertEqual(local_class("same/model", desc), group)
