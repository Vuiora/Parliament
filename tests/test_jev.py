import json
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from seirei import agent, jev
from seirei.demo import EXAMPLE, SEATS
from seirei.engine import ACTIVE, Workbench
from seirei.router import DECISIONS, JEV_MODEL, OpenRouter, ReplyError


class JevTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "project"
        shutil.copytree(EXAMPLE, self.root)
        self.sandbox = Mock()
        self.sandbox.run.return_value = {"passed": True, "log": "local log"}
        self.app = Workbench(self.root, self.sandbox, key="fixture", allow_demo=True)
        self.models = ["seat/a", "seat/b", "seat/c", "seat/d", "seat/e"]
        self.enterContext(patch.dict(agent.arena_scores(), dict(zip(self.models, [1350, 1400, 1280, 1350, 1500]))))
        self.data = {"kind": "decision", "presidentMode": True, "prompt": "是否允许本次变更？", "criteria": "可验证",
                     "models": self.models, "agentGroups": dict.fromkeys(self.models, "build"),
                     "jev": {"forkEvery": 2, "goals": {"seat/a": "检查回归风险"}}}
        self.client = Mock()
        self.app.client = Mock(return_value=self.client)

    def done(self, view):
        job = self.app.get(view["id"])
        end = time.monotonic() + 8
        while job.view(short=True)["state"] in ACTIVE:
            self.assertLess(time.monotonic(), end)
            time.sleep(.005)
        return job.view()

    def run_job(self, data):
        view = self.done(self.app.start(data))
        self.assertEqual(view["state"], "finished", view.get("error"))
        return view

    def test_typed_judgment_never_extracts_prose_or_extra_fields(self):
        client = OpenRouter()
        for obj in ({"choice": "弃权"}, {"choice": "通过", "reason": "附加文字"},
                    {"choice": "不通过"}, {"choice": True}, {"choice": "no"}, {}):
            with patch.object(client, "chat", return_value=obj), self.assertRaises(ReplyError):
                client.judge("seat/a", {}, "是否通过", "member")
        for answer, code in (("通过", "yes"), ("否决", "no")):
            with patch.object(client, "chat", return_value={"choice": answer}):
                self.assertEqual(client.judge("seat/a", {}, "是否通过", "member"), code)

    def test_native_jev_route_and_malformed_response(self):
        client = OpenRouter()
        data = {"answers": {"vote": {"type": "choice", "choice": "no", "confidence": .8}}}
        with patch("seirei.router.build_opener") as opener:
            transport = opener.return_value.open
            transport.return_value.__enter__.return_value.read.return_value = json.dumps(data).encode()
            self.assertEqual(client.judge("seat/a", {"goal": "目标"}, "是否通过", "native"), "no")
            req = transport.call_args.args[0]
            self.assertEqual(req.full_url, DECISIONS)
            body = json.loads(req.data)
            self.assertEqual(body["model"], JEV_MODEL)
            self.assertEqual(json.loads(body["state"]), {"goal": "目标"})
            self.assertEqual(set(body["questions"]["vote"]["criteria"]), {"yes", "no"})
        with patch.object(client, "request", return_value={"answers": {"vote": {"choice": "yes"}}}):
            with self.assertRaises(ReplyError):
                client.judge("seat/a", {}, "是否通过", "native")

    def test_broadcast_weight_order_private_forks_and_revotes(self):
        calls = []
        def judge(model, state, question, mode):
            calls.append((model, state, mode))
            return "no" if model in self.models[-2:] else "yes"
        def chat(model, system, payload):
            if payload["stage"] == "counter":
                self.assertEqual([m["model"] for m in payload["state"]["broadcasts"]], ["seat/e", "seat/d"])
                return {"replies": [{"id": 2, "text": "依据乙"}, {"id": 1, "text": "依据甲"}]}
            return {"text": model + "发言"}
        self.client.judge.side_effect = judge
        self.client.chat.side_effect = chat
        v = self.run_job(self.data)
        j = v["jev"]
        self.assertFalse(j["errors"])
        topic = j["topics"][0]
        self.assertEqual([b["no"] for b in topic["battles"]], ["seat/e", "seat/d"])
        self.assertEqual([b["yes"] for b in topic["battles"]], ["seat/b", "seat/b"])
        self.assertEqual(len(topic["rounds"]), 3)
        self.assertEqual(len(calls), 15)
        for model, state, mode in calls[-5:]:
            self.assertEqual(mode, "member")
            self.assertEqual(state["branch"], 1)
            self.assertEqual(state["question"], self.data["prompt"])
            self.assertEqual(len(state["history"]), 2)
            self.assertEqual(len(state["broadcasts"]), 8)
            self.assertEqual({t["choice"] for t in state["history"]},
                             {"no" if model in self.models[-2:] else "yes"})
            self.assertEqual(state["goal"] == "检查回归风险", model == "seat/a")
        self.assertEqual(len(j["threads"]["seat/a"][0]["turns"]), 2)
        self.assertEqual(j["threads"]["seat/a"][1]["parent"], 0)
        self.assertEqual(j["threads"]["seat/a"][1]["at"], 2)
        self.assertEqual(j["threads"]["seat/a"][1]["heard"], 5)

    def test_demo_fork_interval_cap_and_fresh_issue(self):
        data = {"kind": "decision", "presidentMode": True, "demo": True, "jev": {}}
        full = self.run_job(data)["jev"]
        self.assertEqual(len(full["topics"][0]["rounds"]), 6)
        self.assertEqual(len(full["threads"]), len(SEATS))
        self.assertTrue(all([b["at"] for b in chain] == [0, 5] for chain in full["threads"].values()))
        capped = self.run_job(data | {"jev": {"maxBattles": 1}})["jev"]
        self.assertEqual(len(capped["topics"][0]["battles"]), 1)
        self.assertEqual(len(capped["threads"][SEATS[0]]), 1)
        self.assertEqual(capped["messages"][0]["id"], 1)

    def test_no_counter_and_equal_threshold_do_not_trigger_debate_or_challenge(self):
        self.client.judge.side_effect = lambda model, *_: "no" if model in self.models[-2:] else "yes"
        self.client.chat.side_effect = lambda m, s, p: {"replies": []} if p["stage"] == "counter" else {"text": "风险"}
        v = self.run_job(self.data | {"jev": {"vetoPercent": 40}})
        topic = v["jev"]["topics"][0]
        self.assertFalse(topic["challenged"])
        self.assertFalse(topic["battles"])
        self.assertEqual(self.client.judge.call_count, 5)
        self.assertEqual(len(v["jev"]["messages"]), 2)

    def test_default_threshold_invalid_votes_do_not_count_or_fork(self):
        self.client.judge.side_effect = lambda m, *_: "no" if m in self.models[:2] else "yes" if m=="seat/c" else "abstain"
        self.client.chat.return_value = {"text": "请提供边界条件。"}
        v = self.run_job(self.data | {"jev": {"forkEvery": 1}})
        topic = v["jev"]["topics"][0]
        self.assertEqual(topic["rounds"][0]["valid"], 3)
        self.assertTrue(topic["challenged"])
        self.assertEqual(topic["question"], "请提供边界条件。")
        self.assertEqual(len(v["jev"]["threads"]["seat/e"]), 1)
        self.assertEqual(v["rows"][-1]["state"], "error")

    def test_agent_challenge_blocks_all_execution_and_manual_bypass(self):
        self.client.propose.return_value = {"title": "方案", "content": "内容"}
        prior = self.done(self.app.start({"kind": "proposals", "prompt": "任务", "models": ["seat/e"]}))
        source = {"id": prior["id"], "model": "seat/e", "type": "proposal"}
        self.client.judge.side_effect = lambda m, *_: "no" if m in self.models[:2] else "yes"
        self.client.chat.return_value = {"text": "意见"}
        data = self.data | {"presidentMode": False, "source": source, "excludeAuthor": False,
                            "agent": {"folder": "."}, "autoExecute": True, "jev": {"vetoPercent": 30}}
        v = self.run_job(data)
        self.assertEqual(v["execution"]["state"], "challenged")
        self.assertEqual(v["jev"]["topics"][0]["result"]["outcome"], "yes")
        self.sandbox.check.assert_not_called()
        for action in ("start", "rule", "resolve", "apply"):
            with self.assertRaises(ValueError):
                self.app.agent_action({"id": v["id"], "action": action, "confirm": True,
                                       "reason": "跳过质疑", "choice": "yes"})

    def test_revote_can_trigger_challenge_before_execution(self):
        self.client.judge.side_effect = lambda m, s, *_: "no" if m=="seat/a" or s["history"] else "yes"
        self.client.chat.side_effect = lambda m,s,p: ({"replies": [{"id": 1, "text": "有依据"}]}
                                                      if p["stage"]=="counter" else {"text": "重新核对"})
        v = self.run_job(self.data | {"agent": {"folder": ".", "checks": ["python test_slug.py"]},
                                      "autoExecute": True})
        self.assertEqual(v["execution"]["state"], "advisory")
        self.assertEqual(v["userDecision"], "pending")
        self.assertEqual([r["no"] for r in v["jev"]["topics"][0]["rounds"]], [1, 5])
        self.sandbox.run.assert_not_called()

    def test_online_auto_execution_requires_explicit_scope_and_binary_final(self):
        data = self.data | {"presidentMode": False, "agent": {"folder": ".", "checks": ["python test_slug.py"]},
                            "jev": {"mode": "native", "forkEvery": 1}}
        with self.assertRaisesRegex(ValueError, "自动执行"):
            self.app.start(data)
        def judge(model, state, question, mode):
            self.assertEqual(mode, "native")
            self.assertNotEqual(state["topic"], "motion")
            self.assertIn("diff", state["candidate"])
            self.assertEqual(state["branch"], 0)
            return "yes"
        self.client.judge.side_effect = judge
        self.client.chat.return_value = {"action": "write", "summary": "新增文件",
                                         "files": [{"path": "result.txt", "content": "ok"}]}
        self.client.chat.side_effect = lambda m, s, p: (
            {"order": ["P1"]} if p.get("stage") == "rank" else self.client.chat.return_value)
        v = self.run_job(data | {"autoExecute": True})
        x = v["execution"]
        self.assertEqual(x["state"], "preview", x.get("error"))
        self.assertEqual(self.client.judge.call_count, 5)
        self.client.adopt.assert_not_called()
        self.assertEqual([c.args[-1] for c in self.sandbox.run.call_args_list], ["python test_slug.py"]*5)
        self.assertFalse((self.root / "result.txt").exists())
        self.app.agent_action({"id": v["id"], "action": "apply", "confirm": True, "previewId": x["previewId"]})
        self.assertEqual((self.root / "result.txt").read_text(), "ok")

    def test_final_challenge_cannot_write_even_after_authorization(self):
        self.client.judge.side_effect = lambda m,s,*_: "yes" if s["topic"]=="motion" else "no"
        self.client.chat.side_effect = lambda m,system,p: ({"text": "请澄清范围"} if "stage" in p else
            {"action": "write", "summary": m, "files": [{"path": "result.txt", "content": m}]})
        v = self.run_job(self.data | {"presidentMode": False, "agent": {"folder": "."}, "autoExecute": True})
        self.assertEqual(v["execution"]["state"], "unresolved")
        self.assertEqual(len(v["jev"]["topics"]), 5)
        self.assertTrue(all(p["stopped"] for p in v["execution"]["final"]["polls"].values()))
        self.assertNotIn("previewId", v["execution"])
        self.assertEqual(v["jev"]["topics"][0]["id"], "P5")
        self.assertFalse((self.root / "result.txt").exists())

    def test_cancel_before_revote_prevents_auto_execution(self):
        flag, release = threading.Event(), threading.Event()
        def chat(m, system, payload):
            flag.set()
            release.wait(4)
            return {"text": "意见"}
        self.client.judge.side_effect = lambda m,*_: "no" if m=="seat/a" else "yes"
        self.client.chat.side_effect = chat
        v = self.app.start(self.data | {"agent": {"folder": "."}, "autoExecute": True})
        self.assertTrue(flag.wait(3))
        self.app.get(v["id"]).cancel()
        release.set()
        self.assertEqual(self.done(v)["state"], "cancelled")
        self.sandbox.run.assert_not_called()

    def test_reject_invalid_settings_before_any_call(self):
        for cfg in (None, {"forkEvery": 0}, {"forkEvery": True}, {"maxBattles": 11}, {"vetoPercent": 101},
                    {"mode": "random"}, {"goals": {"other/seat": "目标"}}, {"goals": {"seat/a": " "}}):
            with self.subTest(cfg=cfg), self.assertRaises(ValueError):
                self.app.start(self.data | {"jev": cfg})
        self.assertEqual(self.app.history(), [])
        self.assertEqual(jev.settings({}), jev.DEFAULTS)

    def test_quote_covers_mode_and_settings_and_preserves_top_k_goals(self):
        catalog = [{"id": m, "pricing": {"prompt": "0.0001", "completion": "0.0002"}}
                   for m in [*self.models, JEV_MODEL]]
        data = self.data | {"topK": 2, "topKMode": "performance", "maxTokens": 512,
                            "extraModels": ["seat/a"], "jev": {"mode": "native"}}
        with patch.object(self.app.prices, "catalog", return_value=catalog):
            q = self.app.estimate(data)
            self.assertGreater(float(q["nativeEstimate"]), 0)
            ids = [row["model"] for row in q["items"]]
            self.assertEqual(ids, ["seat/e", "seat/b", "seat/a"])
            request = data | {"models": ids, "agentGroups": dict.fromkeys(ids, "general"), "quoteId": q["quoteId"]}
            for changed in ({"mode": "member"}, {"mode": "native", "maxBattles": 3}):
                with self.assertRaisesRegex(ValueError, "重新估价"):
                    self.app.start(request | {"jev": changed})
            self.client.judge.return_value = "yes"
            v = self.run_job(request | {"jev": {"mode": "native", "goals": {"seat/a": "验收"}}})
            self.assertEqual(v["jev"]["goals"]["seat/a"], "验收")
            self.assertEqual(len(v["rows"]), 3)

    def test_proposal_uses_original_material_and_excludes_author(self):
        source = self.done(self.app.start({"kind": "proposals", "demo": True}))
        self.assertEqual(source["state"], "collected")
        proposal = source["rows"][0]
        v = self.run_job({"kind": "decision", "demo": True, "jev": {"maxBattles": 1},
                          "source": {"type": "proposal", "id": source["id"], "model": proposal["model"]}})
        self.assertEqual(v["task"]["statement"]["content"], proposal["content"])
        self.assertNotIn(proposal["model"], v["jev"]["threads"])
        self.assertEqual(len(v["jev"]["topics"][0]["rounds"]), 2)

    def test_failed_speeches_cannot_change_votes_or_create_a_battle(self):
        self.client.judge.side_effect = lambda m, *_: "no" if m == "seat/a" else "yes"
        self.client.chat.return_value = {"choice": "yes", "action": "write"}
        v = self.run_job(self.data)
        self.assertEqual(v["rows"][0]["state"], "no")
        self.assertEqual(len(v["jev"]["errors"]), 1)
        self.assertFalse(v["jev"]["messages"])
        self.assertFalse(v["jev"]["topics"][0]["battles"])
