import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from seirei.engine import ACTIVE, Workbench
from seirei.pricing import arena_scores
from seirei.router import OpenRouter
from seirei.server import WRITE_HEADER, make_server


class ConstitutionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "project"
        self.root.mkdir()
        self.db = self.root.parent / "rules.db"
        self.sandbox = Mock(image="fixture", timeout=5)
        self.sandbox.run.return_value = {"passed": True, "log": "OK"}
        self.app = Workbench(self.root, self.sandbox, "fixture", constitution_db=self.db)
        self.models = ["seat/a", "seat/b", "seat/c"]
        self.enterContext(patch.dict(arena_scores(), dict(zip(self.models, [1460, 1350, 1400]))))
        self.request = {"kind": "decision", "prompt": "保留接口", "models": self.models,
                        "agentGroups": dict.fromkeys(self.models, "build"), "jev": {}}

    def save(self, text):
        return self.app.save_constitution({"text": text, "confirm": True,
                                           "revision": self.app.constitution.read()["revision"]})

    def done(self, view):
        end = time.monotonic() + 5
        job = self.app.get(view["id"])
        while job.view(short=True)["state"] in ACTIVE:
            self.assertLess(time.monotonic(), end)
            time.sleep(.005)
        self.assertEqual(job.view()["state"], "finished", job.view().get("error"))
        return job.view()

    def test_save_offline_through_http_and_restart_per_project(self):
        self.app.key = ""
        server = make_server(self.app, 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def api(path, data=None, expected=200):
            conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=4)
            try:
                conn.request("POST" if data else "GET", "/api/" + path, json.dumps(data) if data else None,
                             {"Content-Type": "application/json", WRITE_HEADER: "1"})
                response = conn.getresponse()
                result = json.loads(response.read())
                self.assertEqual(response.status, expected, result)
                return result
            finally:
                conn.close()

        with patch.object(OpenRouter, "request") as calls:
            initial = api("config")["constitution"]
            self.assertFalse(self.db.exists())
            data = {"text": "新增功能需要测试", "confirm": True, "revision": initial["revision"]}
            for change in ({"confirm": False}, {"text": ""}, {"text": "A"*8001}, {"clear": True}):
                api("constitution", data | change, 400)
            active = api("constitution", data)
            self.assertEqual(active, api("constitution"))
            self.assertEqual(active["text"], data["text"])
            self.assertEqual(api("runs"), [])
            calls.assert_not_called()
        again = Workbench(self.root, self.sandbox, constitution_db=self.db)
        other = Workbench(self.root.parent, self.sandbox, constitution_db=self.db)
        self.assertEqual(again.constitution.read(), active)
        self.assertEqual(other.constitution.read(), initial)
        api("constitution", data | {"text": "过期修改"}, 400)
        cleared = api("constitution", {"text": "", "clear": True, "confirm": True, "revision": active["revision"]})
        self.assertEqual(cleared, initial)
        self.assertEqual(again.constitution.read(), initial)

    def test_only_explicit_presidential_consultation_can_vote_on_user_prompt(self):
        self.save("有效宪法")
        with patch.object(OpenRouter, "request") as calls:
            for fields in ({}, {"presidentMode": False}, {"presidentMode": 1}, {"presidentMode": "true"},
                           {"presidentMode": True, "kind": "proposals"}, {"source": {"id": "fake"}}):
                with self.assertRaises(ValueError):
                    self.app.start(self.request | fields)
            calls.assert_not_called()
        self.assertEqual(self.app.history(), [])

    def test_presidential_veto_does_not_prevent_user_adoption(self):
        saved = self.save("旧要求")
        with patch.object(OpenRouter, "judge", return_value="no"), \
                patch.object(OpenRouter, "chat", return_value={"text": "议员的质疑"}):
            result = self.done(self.app.start(self.request | {"presidentMode": True, "constitution": "伪造"}))
        self.assertTrue(result["veto"]["challenged"])
        self.assertEqual(result["task"]["constitution"], saved["text"])
        self.assertEqual(result["userDecision"], "pending")
        self.assertEqual(self.app.constitution.read(), saved)
        data = {"id": result["id"], "choice": "adopt", "confirm": True, "text": "伪造"}
        with self.assertRaises(ValueError):
            self.app.advice_action(data | {"confirm": False})
        self.app.advice_action(data)
        self.assertEqual(self.app.constitution.read()["text"], self.request["prompt"])
        with self.assertRaises(ValueError):
            self.app.advice_action(data | {"choice": "dismiss"})

    def test_even_unanimous_support_needs_user_and_cannot_replace_a_newer_revision(self):
        with patch.object(OpenRouter, "judge", return_value="yes"):
            view = self.done(self.app.start(self.request | {"presidentMode": True}))
        self.assertEqual(view["userDecision"], "pending")
        self.assertEqual(self.app.constitution.read()["text"], "")
        self.save("新版本")
        action = {"id": view["id"], "confirm": True}
        with self.assertRaisesRegex(ValueError, "宪法已更新"):
            self.app.advice_action(action | {"choice": "adopt"})
        self.app.advice_action(action | {"choice": "dismiss"})
        self.assertEqual(self.app.constitution.read()["text"], "新版本")

    def test_agent_consultation_can_continue_after_unanimous_veto(self):
        original = self.save("保留公开接口")
        data = self.request | {"presidentMode": True, "autoExecute": True,
                               "agent": {"folder": ".", "checks": ["python check.py"]}}
        with patch.object(OpenRouter, "judge", return_value="no"), \
                patch.object(OpenRouter, "chat", return_value={"text": "风险"}):
            view = self.done(self.app.start(data))
        self.assertEqual(view["execution"]["state"], "advisory")
        self.assertTrue(view["veto"]["challenged"])
        self.sandbox.check.assert_not_called()
        action = {"id": view["id"], "action": "start", "confirm": True}
        with self.assertRaises(ValueError):
            self.app.agent_action(action | {"confirm": False})
        calls = []

        def answer(_, body):
            calls.append(body["messages"][0]["content"])
            payload = json.loads(body["messages"][1]["content"])
            if payload.get("stage") == "rank":
                self.assertTrue(payload["context"]["userAuthorized"])
                obj = {"order": ["P1"]}
            elif "decision" in payload:
                obj = {"choice": "通过"}
            else:
                obj = {"action": "write", "summary": "新增", "files": [{"path": "check.py", "content": "pass"}]}
            return {"choices": [{"message": {"content": json.dumps(obj)}}]}

        with patch.object(OpenRouter, "request", side_effect=answer):
            result = self.done(self.app.agent_action(action))
        self.assertEqual(result["userDecision"], "continue")
        self.assertEqual(result["execution"]["state"], "preview", result["execution"].get("error"))
        self.assertEqual(len(calls), 9)
        self.assertTrue(all(original["text"] in prompt for prompt in calls))
        self.assertEqual(self.sandbox.run.call_count, 3)
        self.assertFalse((self.root / "check.py").exists())
        self.assertEqual(self.app.constitution.read(), original)
        with self.assertRaises(ValueError):
            self.app.advice_action({"id": view["id"], "choice": "dismiss", "confirm": True})

    def test_direct_agent_skips_user_vote_stops_only_first_candidate_and_accepts_second(self):
        original = self.save("必须保留接口")
        data = self.request | {"agent": {"folder": "."}, "autoExecute": True, "jev": {"vetoPercent": 30}}

        def answer(model, system, payload):
            if payload.get("stage") == "rank":
                return {"order": ["P3", "P2"]}
            if "stage" in payload:
                return {"text": "缺少测试"}
            return {"action": "write", "summary": model, "files": [{"path": "a.txt", "content": model}]}

        def judge(model, state, *_):
            return "no" if model == "seat/b" and state["topic"] == "P1" else "yes"

        with patch.object(OpenRouter, "judge", side_effect=judge) as votes, \
                patch.object(OpenRouter, "chat", side_effect=answer):
            result = self.done(self.app.start(data))
        self.assertTrue(result["task"]["directExecution"])
        self.assertEqual([t["id"] for t in result["jev"]["topics"]], ["P1", "P3", "P2"])
        self.assertEqual(votes.call_count, 9)
        self.assertNotIn("veto", result)
        info = result["execution"]
        self.assertEqual(info["state"], "preview")
        polls = info["final"]["polls"]
        self.assertTrue(polls["P1"]["stopped"])
        self.assertEqual(polls["P1"]["outcome"], "yes")
        self.assertFalse(polls["P3"]["stopped"])
        self.assertEqual(info["selected"], "P3")
        self.assertFalse((self.root / "a.txt").exists())
        self.assertEqual(self.app.constitution.read(), original)

    def test_constitution_in_quote_prompt_and_native_judgment(self):
        catalog = [{"id": m, "pricing": {"prompt": "0", "completion": "0"}} for m in self.models]
        data = self.request | {"topK": 2, "maxTokens": 512, "agent": {"folder": ".", "maxTokens": 2048}}
        old = self.app.constitution.read()
        with patch.object(self.app.prices, "catalog", return_value=catalog):
            before = self.app.estimate(data)
            rule = self.save("每次改动都要有测试")["text"]
            after = self.app.estimate(data)
            self.assertLess(before["inputTokens"], after["inputTokens"])
            self.assertNotEqual(before["quoteId"], after["quoteId"])
            self.assertEqual(after["maxTokens"], 2048)
            self.assertTrue(after["directExecution"])
            with self.assertRaisesRegex(ValueError, "宪法已更新"):
                self.app.estimate(data | {"constitutionRevision": old["revision"]})
        result = {"answers": {"vote": {"type": "choice", "choice": "yes"}}}
        with patch.object(OpenRouter, "request", return_value=result) as calls:
            view = self.done(self.app.start(self.request | {"presidentMode": True, "jev": {"mode": "native"}}))
        self.assertEqual(view["veto"]["yes"], 3)
        for call in calls.call_args_list:
            self.assertIn(rule, json.dumps(call.args[1], ensure_ascii=False))
