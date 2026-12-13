import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from seirei.engine import ACTIVE, Workbench
from seirei.minority import settings, threshold
from seirei.pricing import arena_scores
from seirei.router import OpenRouter


def rank(payload):
    return {"order": sorted(o["id"] for o in payload["options"])}


class CommandTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "project"
        self.root.mkdir()
        (self.root / "main.py").write_text("original_content")
        self.sandbox = Mock()
        self.sandbox.run.return_value = {"passed": True, "log": "local"}
        self.app = Workbench(self.root, self.sandbox, "fixture", constitution_db=self.root.parent / "rules.db")
        self.models = ["seat/a", "seat/b", "seat/c"]
        self.enterContext(patch.dict(arena_scores(), dict(zip(self.models, [1350, 1450, 1300]))))
        self.task = {"kind": "decision", "prompt": "增加测试", "commandMode": True,
                     "models": self.models, "agentGroups": dict.fromkeys(self.models, "build"),
                     "agent": {"folder": ".", "access": "folder", "checks": ["python verify.py"]}}
        self.client = Mock()
        self.client.propose.side_effect = lambda m, _: {"title": m, "content": "实施 " + m}
        self.client.judge.return_value = "yes"
        self.client.chat.side_effect = lambda m, s, p: rank(p) if p.get("stage") == "rank" else {"text": "检查覆盖范围"}
        self.app.client = Mock(return_value=self.client)

    def save(self, text):
        return self.app.save_constitution({"confirm": True, "text": text,
                                           "revision": self.app.constitution.read()["revision"]})

    def wait(self, view, state="finished"):
        job = self.app.get(view["id"])
        deadline = time.monotonic() + 5
        while job.view(short=True)["state"] in ACTIVE:
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.005)
        result = job.view()
        self.assertEqual(result["state"], state, result.get("error"))
        return result

    def action(self, view, action, **extras):
        return self.app.agent_action({"id": view["id"], "action": action, "confirm": True} | extras)

    def research_task(self, size, opponents, *, choices=None, votes=None, config=None, revote=None):
        models = [f"seat/member-{i}" for i in range(size)]
        self.app.catalog = models
        self.enterContext(patch.dict(arena_scores(), dict.fromkeys(models, 1300)))

        def judge(model, state, *_):
            if state["candidate"]["kind"] == "minorityStudy":
                return (votes or {}).get(model, "yes")
            against = revote if revote is not None and state["history"] else opponents
            return "no" if state["topic"] == "C1" and model in models[:against] else "yes"

        def chat(model, system, payload):
            stage = payload["stage"]
            if stage == "rank":
                return rank(payload)
            if stage == "counter":
                if revote is not None:
                    first = next(m for m in payload["state"]["broadcasts"] if m["role"] == "veto")
                    return {"replies": [{"id": first["id"], "text": "有验证依据"}]}
                return {"replies": []}
            if stage == "nominate":
                return {"direction": "替代路径" + str(models.index(model) % 2)}
            if stage == "endorse":
                return {"choice": choices[models.index(model)] if choices else "D1"}
            if stage == "investigate":
                return {"finding": "内部材料 " + model}
            if stage == "synthesize":
                return {"title": "独立报告", "content": payload["direction"]}
            return {"text": "核对范围"}

        self.client.chat.side_effect = chat
        self.client.judge.side_effect = judge
        return self.task | {"models": models, "allModels": True, "confirmedCount": size,
                            "agentGroups": dict.fromkeys(models, "build"), "jev": {"minority": config or {}}}

    def test_research_settings_are_opt_in_and_only_for_commands(self):
        self.assertEqual(settings({}), {"minSeats": 2, "percent": 20})
        self.assertEqual([threshold(settings({}), n) for n in (5, 10, 11, 20)], [2, 2, 3, 4])
        self.assertEqual(threshold(settings({"minSeats": 3, "percent": 25}), 17), 5)
        for value in (True, None, {"minSeats": 1}, {"minSeats": 501}, {"percent": 50},
                      {"percent": False}, {"percent": 0}, {"percent": 2.5}, {"members": ["seat/a"]}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.app.prepare(self.task | {"jev": {"minority": value}})
        for president in (True, False):
            with self.assertRaisesRegex(ValueError, "仅适用于命令模式"):
                self.app.prepare(self.task | {"commandMode": False, "presidentMode": president,
                                              "jev": {"minority": {}}})
        data = self.research_task(5, 2)
        del data["jev"]
        self.assertNotIn("minority", self.wait(self.app.start(data))["command"])
        self.assertFalse(any(c.args[2]["stage"] == "nominate" for c in self.client.chat.call_args_list))

    def test_final_minority_alone_researches_and_votes_without_affecting_command(self):
        data = self.research_task(10, 3, revote=2)
        data["jev"].update(mode="native", forkEvery=1)
        result = self.wait(self.app.start(data))
        command, models = result["command"], data["models"]
        study, = command["minority"]["studies"]
        group, = study["groups"]
        self.assertEqual(group["members"], models[:2])
        self.assertEqual(group["result"]["outcome"], "yes")
        self.assertEqual(group["votes"], dict.fromkeys(models[:2], "yes"))
        self.assertEqual(group["lead"], models[0])
        self.assertEqual(command["minority"]["required"], 2)
        self.assertEqual(command["selected"], "C1")
        self.assertEqual(result["userDecision"], "pending")
        self.assertEqual(set(command["ranking"]["ids"]), {f"C{i+1}" for i in range(10)})
        self.assertNotIn("独立报告", json.dumps(result["task"], ensure_ascii=False))
        self.assertNotIn(group["id"], str(result["jev"]))
        self.assertEqual(len(result["jev"]["topics"]), 10)
        for model, system, payload in (c.args for c in self.client.chat.call_args_list):
            if payload["stage"] in ("nominate", "endorse", "investigate", "synthesize"):
                self.assertIn(model, models[:2])
                self.assertNotIn("history", payload)
            else:
                self.assertNotIn("内部材料", str(payload))
        internal = [c.args for c in self.client.judge.call_args_list if c.args[1]["topic"] == group["id"]]
        self.assertCountEqual([args[0] for args in internal], models[:2])
        self.assertTrue(all(args[3] == "native" and not args[1]["broadcasts"] for args in internal))
        self.sandbox.check.assert_not_called()

    def test_research_requires_a_strict_minority_and_explicit_matching_signatures(self):
        for size, no, choices, config, expected in (
                (11, 2, None, {}, "belowThreshold"), (6, 2, None, {"minSeats": 3}, "belowThreshold"),
                (6, 3, None, {}, "notMinority"), (5, 2, ["D1", "D2"], {}, "noConsensus"),
                (5, 2, ["D1", ""], {}, "noConsensus"), (5, 2, ["D1", ["D1", "D2"]], {}, "noConsensus")):
            with self.subTest(size=size, no=no, choices=choices):
                self.client.reset_mock()
                data = self.research_task(size, no, choices=choices, config=config)
                study, = self.wait(self.app.start(data))["command"]["minority"]["studies"]
                self.assertEqual(study["state"], expected)
                self.assertEqual(study["groups"], [])
                phases = [c.args[2]["stage"] for c in self.client.chat.call_args_list]
                self.assertNotIn("investigate", phases)
                self.assertEqual("nominate" in phases, expected == "noConsensus")
        data = self.research_task(5, 2)
        data["jev"]["vetoPercent"] = 30
        run = self.wait(self.app.start(data))
        self.assertEqual(run["command"]["minority"]["studies"], [])
        self.assertEqual(run["command"]["selected"], "C2")

    def test_twenty_seats_two_isolated_groups_and_invalid_internal_votes(self):
        choices = ["D1"]*4 + ["D2"]*4 + ["invalid"]
        data = self.research_task(20, 9, choices=choices, votes={"seat/member-0": "no", "seat/member-1": "no",
                                                                "seat/member-4": "maybe", "seat/member-5": None})
        run = self.wait(self.app.start(data))
        record = run["command"]["minority"]
        self.assertEqual(record["required"], 4)
        study, = record["studies"]
        first, second = study["groups"]
        self.assertEqual(first["result"]["outcome"], "disputed")
        self.assertEqual(second["result"]["outcome"], "insufficient")
        self.assertEqual(len(study["errors"]), 3)
        self.assertEqual(run["command"]["selected"], "C1")
        for group, members in zip((first, second), (data["models"][:4], data["models"][4:8])):
            self.assertEqual(group["members"], members)
            for model, state, *_ in (c.args for c in self.client.judge.call_args_list):
                if state["topic"] == group["id"]:
                    self.assertIn(model, members)
                    self.assertEqual(state["candidate"]["findings"], ["内部材料 " + m for m in members])

    def test_offline_command_example_runs_research_without_touching_final_votes(self):
        self.app.allow_demo = True
        for path in ("slug.py", "test_slug.py"):
            (self.root / path).write_text("pass")
        run = self.wait(self.app.start({"kind": "decision", "demo": True, "agent": {},
                                        "commandMode": True, "jev": {"minority": {}}}))
        self.assertEqual(len(run["rows"]), 5)
        study, = run["command"]["minority"]["studies"]
        group, = study["groups"]
        self.assertEqual(group["result"]["yes"], 2)
        self.assertEqual(run["execution"]["state"], "preview")
        self.assertEqual(run["command"]["selected"], "C1")
        self.assertNotIn(group["id"], str(run["execution"]))
        self.app.client.assert_not_called()

    def test_top_k_includes_extra_seats_and_rechecks_the_research_settings(self):
        data = self.research_task(11, 3)
        catalog = [{"id": model, "pricing": {"prompt": "0", "completion": "0"}} for model in data["models"]]
        # Keep the manual addition outside the top ten, independently of model ID ordering.
        self.enterContext(patch.dict(arena_scores(), {data["models"][-1]: 1200}))
        data.update(allModels=False, topK=10, topKMode="performance", extraModels=[data["models"][-1]],
                    maxTokens=4096)
        with patch.object(self.app.prices, "catalog", return_value=catalog):
            quote = self.app.estimate(data)
            data.update(models=[item["model"] for item in quote["items"]], quoteId=quote["quoteId"])
            self.assertEqual(len(data["models"]), 11)
            with self.assertRaisesRegex(ValueError, "重新估价"):
                self.app.start(data | {"jev": {"minority": {"percent": 33}}})
            self.app.client.assert_not_called()
            run = self.wait(self.app.start(data))
        self.assertEqual(run["command"]["minority"]["required"], 3)
        study, = run["command"]["minority"]["studies"]
        self.assertEqual(len(study["groups"][0]["members"]), 3)

    def test_cancelling_during_research_prevents_internal_votes_and_execution(self):
        data = self.research_task(5, 2)
        chat = self.client.chat.side_effect
        entered, release = threading.Event(), threading.Event()

        def block(model, system, payload):
            if payload["stage"] == "investigate":
                entered.set()
                release.wait(3)
            return chat(model, system, payload)

        self.client.chat.side_effect = block
        view = self.app.start(data | {"autoExecute": True})
        self.assertTrue(entered.wait(2))
        self.app.get(view["id"]).cancel()
        release.set()
        end = self.wait(view, "cancelled")
        study, = end["command"]["minority"]["studies"]
        self.assertEqual(study["state"], "cancelled")
        self.assertEqual(study["groups"][0]["votes"], {})
        self.assertNotIn("approvedPlan", end["task"])
        self.assertNotIn("ranking", end["command"])
        self.sandbox.check.assert_not_called()

    def test_internal_rejection_and_research_errors_leave_original_plan_eligible(self):
        data = self.research_task(5, 2, votes={"seat/member-0": "no", "seat/member-1": "no"})
        chat = self.client.chat.side_effect

        def fail(model, system, payload):
            if payload["stage"] == "investigate":
                raise ValueError("研究请求失败")
            return chat(model, system, payload)

        for broken in (False, True):
            with self.subTest(broken=broken):
                self.client.chat.side_effect = fail if broken else chat
                end = self.wait(self.app.start(data))
                study, = end["command"]["minority"]["studies"]
                group, = study["groups"]
                if broken:
                    self.assertEqual(len(study["errors"]), 2)
                    self.assertEqual(group["state"], "incomplete")
                    self.assertNotIn("result", group)
                else:
                    self.assertEqual(group["result"]["outcome"], "challenged")
                self.assertEqual(end["command"]["selected"], "C1")
                self.assertEqual(end["userDecision"], "pending")

    def test_majority_veto_on_revote_eliminates_only_current_plan(self):
        models = self.models + ["seat/d"]
        self.enterContext(patch.dict(arena_scores(), {"seat/d": 1250}))

        def judge(model, state, *_):
            if state["topic"] != "C1":
                return "yes"
            opponents = models[:3] if state["history"] else models[:2]
            return "no" if model in opponents else "yes"

        def chat(model, system, payload):
            if payload["stage"] == "rank":
                return rank(payload)
            if payload["stage"] == "counter":
                return {"replies": [{"id": msg["id"], "text": "已有对应测试"}
                                    for msg in payload["state"]["broadcasts"] if msg["role"] == "veto"]}
            if payload["stage"] == "challenge":
                raise ValueError("未返回修订意见")
            return {"text": "需要补充测试"}

        self.client.judge.side_effect = judge
        self.client.chat.side_effect = chat
        data = self.task | {"models": models, "agentGroups": dict.fromkeys(models, "build")}
        result = self.wait(self.app.start(data))
        topics = result["jev"]["topics"]
        self.assertEqual([t["id"] for t in topics], ["C1", "C2", "C3", "C4"])
        self.assertEqual(result["command"]["ranking"]["ids"], ["C2", "C3", "C4"])
        first = topics[0]
        self.assertEqual([(r["no"], r["valid"], r["challenged"]) for r in first["rounds"]],
                         [(2, 4, False), (3, 4, True)])
        self.assertEqual(len(first["battles"]), 1)
        self.assertEqual(first["question"], "未收到针对本案的修订意见。")
        self.assertTrue(all(t["rounds"][0]["yes"] == 4 for t in topics[1:]))
        self.assertEqual(result["command"]["selected"], "C2")
        self.assertEqual(result["userDecision"], "pending")
        self.sandbox.check.assert_not_called()

    def simulate(self, ranking):
        def chat(model, system, payload):
            if payload.get("stage") == "rank":
                return {"order": ranking(model, rank(payload)["order"])}
            if "stage" in payload:
                return {"text": "评审"}
            return {"action": "write", "summary": model, "files": [{"path": "verify.py", "content": model}]}
        self.client.chat.side_effect = chat

    def test_two_rankings_auto_execute_only_winner_and_require_preview(self):
        self.simulate(lambda m, ids: ids[2:] + ids[:2] if ids[0][0] == "C" else ids[1:] + ids[:1])
        result = self.wait(self.app.start(self.task | {"autoExecute": True, "approvedPlan": {"id": "fake"}}))
        self.assertEqual(result["command"]["selected"], "C3")
        self.assertEqual(result["command"]["ranking"]["valid"], 3)
        payloads = [c.args[2] for c in self.client.chat.call_args_list]
        self.assertEqual([p["task"]["approvedPlan"]["id"] for p in payloads if "task" in p], ["C3"]*3)
        rankings = [p for p in payloads if p.get("stage") == "rank"]
        self.assertEqual(len(rankings), 6)
        self.assertTrue(all("approvedPlan" not in p["context"] for p in rankings[:3]))
        self.assertTrue(all("model" not in opt and opt["tests"] == [True]
                            for p in rankings[3:] for opt in p["options"]))
        self.assertEqual(self.sandbox.run.call_count, 3)
        x = result["execution"]
        self.assertEqual(set(x["final"]["polls"]), {"P1", "P2", "P3"})
        self.assertEqual(x["final"]["ranking"]["winner"], "P2")
        self.assertEqual(x["final"]["ranking"]["titles"]["P2"], "seat/b")
        self.assertEqual(x["winner"], "seat/b")
        self.assertEqual(x["state"], "preview")
        target = self.root / "verify.py"
        with self.assertRaises(ValueError):
            self.action(result, "apply", previewId="fake")
        self.assertFalse(target.exists())
        self.action(result, "apply", previewId=x["previewId"])
        self.assertEqual(target.read_text(), "seat/b")

    def test_ties_need_separate_rulings_and_never_auto_write(self):
        self.simulate(lambda m, ids: ids if m == "seat/a" else ids[::-1])
        models = self.models[:2]
        task = self.task | {"autoExecute": True, "models": models, "agentGroups": dict.fromkeys(models, "build")}
        with patch.dict(arena_scores(), dict.fromkeys(models, 1350)):
            initial = self.wait(self.app.start(task))
            self.assertEqual(initial["command"]["phase"], "rankTie")
            self.assertNotIn("approvedPlan", initial["task"])
            for action in ("start", "retryRank", "chooseRank", "resolve", "apply"):
                with self.assertRaises(ValueError):
                    self.action(initial, action, stage="command", choice="C3", reason="无效")
            self.sandbox.run.assert_not_called()
            view = self.wait(self.action(initial, "chooseRank", stage="command", choice="C2"))
            self.assertEqual(view["command"]["selected"], "C2")
            self.assertEqual(view["execution"]["state"], "rankTie")
            self.assertNotIn("previewId", view["execution"])
            with self.assertRaises(ValueError):
                self.action(view, "chooseRank", stage="command", choice="C1")
            end = self.wait(self.action(view, "chooseRank", stage="final", choice="P2"))
            self.assertEqual(end["execution"]["state"], "preview")
            self.assertEqual(end["execution"]["selected"], "P2")
            self.assertTrue(end["execution"]["final"]["ranking"]["ruling"])
            self.assertEqual(self.sandbox.run.call_count, 2)
            self.assertFalse((self.root / "verify.py").exists())

    def test_incomplete_rankings_pause_and_retry_only_invalid_seats(self):
        attempts = []
        def respond(model, ids):
            key = model, ids[0][0]
            attempts.append(key)
            return ids if model == "seat/a" or attempts.count(key) > 1 else ids[:-1]
        self.simulate(respond)
        initial = self.wait(self.app.start(self.task | {"autoExecute": True}))
        self.assertEqual(initial["command"]["phase"], "needsRanks")
        self.assertEqual(initial["command"]["ranking"]["valid"], 1)
        self.assertNotIn("approvedPlan", initial["task"])
        self.sandbox.check.assert_not_called()
        with self.assertRaises(ValueError):
            self.action(initial, "retryRank", stage="command", confirm=False)
        view = self.wait(self.action(initial, "retryRank", stage="command"))
        self.assertEqual(view["execution"]["state"], "needsRanks")
        self.assertNotIn("previewId", view["execution"])
        end = self.wait(self.action(view, "retryRank", stage="final"))
        self.assertEqual(end["execution"]["state"], "preview")
        self.assertEqual(self.sandbox.run.call_count, 3)
        self.assertEqual(len(attempts), 10)
        self.assertEqual([m for m, stage in attempts if m == "seat/a"], ["seat/a"]*2)
        with self.assertRaises(ValueError):
            self.action(end, "retryRank", stage="final")

    def test_changed_files_block_automatic_execution_after_ranking(self):
        self.simulate(lambda m, ids: [])
        view = self.wait(self.app.start(self.task | {"autoExecute": True}))
        (self.root / "main.py").write_text("new_content")
        with self.assertRaises(ValueError):
            self.action(view, "retryRank", stage="command")
        self.sandbox.check.assert_not_called()

    def test_cancel_during_command_ranking_never_starts_agent(self):
        entered, release = threading.Event(), threading.Event()
        def respond(model, ids):
            entered.set()
            release.wait(3)
            return ids
        self.simulate(respond)
        view = self.app.start(self.task | {"autoExecute": True})
        self.assertTrue(entered.wait(2))
        self.app.get(view["id"]).cancel()
        release.set()
        end = self.wait(view, "cancelled")
        self.assertNotIn("approvedPlan", end["task"])
        self.assertEqual(end["command"]["ranking"]["state"], "cancelled")
        self.sandbox.check.assert_not_called()

    def test_quorum_with_one_invalid_ranking_ignores_its_weight(self):
        self.simulate(lambda m, ids: [ids[0]]*len(ids) if m == "seat/b" else ids)
        view = self.wait(self.app.start(self.task | {"autoExecute": True}))
        self.assertEqual(view["execution"]["state"], "preview")
        for ranking in (view["command"]["ranking"], view["execution"]["final"]["ranking"]):
            self.assertEqual(ranking["valid"], 2)
            self.assertEqual(ranking["scores"][0]["first"], 215)
            self.assertEqual(ranking["scores"][0]["points"], 430)
            self.assertEqual(ranking["rows"][0]["replyIssue"], "format")

    def test_each_member_proposes_and_receives_discussion_before_any_vote(self):
        votes = []

        def judge(model, state, question, mode):
            votes.append((model, state, self.client.propose.call_count))
            return "no" if state["topic"] == "C1" and model == "seat/c" else "yes"

        self.client.judge.side_effect = judge
        data = self.task | {"jev": {"vetoPercent": 30}, "approvedPlan": {"id": "fake"}}
        result = self.wait(self.app.start(data))
        self.assertEqual({call.args[0] for call in self.client.propose.call_args_list}, set(self.models))
        self.assertEqual(len(votes), 9)
        for model, state, completed in votes:
            self.assertEqual(completed, 3)
            self.assertIn(state["topic"], ["C1", "C2", "C3"])
            self.assertEqual(state["candidate"]["kind"], "commandPlan")
            self.assertEqual({msg["model"] for msg in state["broadcasts"] if msg["role"] == "review"},
                             set(self.models))
            self.assertNotIn("original_content", str(state))
        self.assertEqual([r["model"] for r in result["rows"]], ["seat/b", "seat/a", "seat/c"])
        self.assertTrue(result["jev"]["topics"][0]["challenged"])
        self.assertEqual(result["command"]["ranking"]["ids"], ["C2", "C3"])
        self.assertEqual(result["command"]["selected"], "C2")
        self.assertEqual(result["task"]["approvedPlan"]["content"], "实施 seat/a")
        self.assertFalse(result["task"]["autoExecute"])
        self.assertEqual(result["userDecision"], "pending")
        self.sandbox.check.assert_not_called()
        self.assertEqual(result["execution"]["members"], [])
        with self.assertRaises(ValueError):
            self.action(result, "start", confirm=False)
        self.action(result, "dismiss")
        with self.assertRaises(ValueError):
            self.action(result, "start")

    def test_conflict_needs_explicit_one_time_exception_then_separate_execution(self):
        saved = self.save("禁止新增文件")
        def chat(m, system, data):
            if data.get("stage") == "check":
                return {"conflict": "新增文件" if m=="seat/b" else ""}
            if data.get("stage") == "rank":
                return rank(data)
            if "stage" in data:
                return {"text": "评审"}
            return {"action": "write", "summary": "验证", "files": [{"path": "verify.py", "content": "pass"}]}

        self.client.chat.side_effect = chat
        data = self.task | {"commandException": True, "autoExecute": False, "maxTokens": 6800,
                            "agent": self.task["agent"] | {"maxTokens": 12288}}
        initial = self.wait(self.app.start(data))
        self.assertEqual(initial["command"]["phase"], "conflict")
        self.assertEqual(len(initial["command"]["checks"]), 3)
        self.client.propose.assert_not_called()
        self.client.judge.assert_not_called()
        for action in ("start", "rule", "resolve", "apply"):
            with self.assertRaises(ValueError):
                self.action(initial, action, choice="yes", reason="跳过")
        with self.assertRaises(ValueError):
            self.action(initial, "exception", confirm=False)
        approved = self.wait(self.action(initial, "exception"))
        self.assertTrue(approved["task"]["commandException"])
        self.assertEqual(approved["command"]["phase"], "approved")
        self.sandbox.run.assert_not_called()
        with self.assertRaises(ValueError):
            self.action(approved, "exception")
        finished = self.wait(self.action(approved, "start", approvedPlan={"id": "fake"}))
        self.assertEqual([c.args[0] for c in self.app.client.call_args_list], [6800, 6800, 12288])
        self.assertEqual(finished["execution"]["state"], "preview")
        self.assertEqual(finished["userDecision"], "continue")
        self.assertEqual(self.sandbox.run.call_count, 3)
        self.assertFalse((self.root / "verify.py").exists())
        tasks = [call.args[2]["task"] for call in self.client.chat.call_args_list if "task" in call.args[2]]
        self.assertEqual([t["approvedPlan"] for t in tasks], [approved["task"]["approvedPlan"]]*3)
        self.assertEqual(self.client.judge.call_args.args[1]["context"]["approvedPlan"], tasks[0]["approvedPlan"])
        self.assertEqual(self.app.constitution.read(), saved)
        self.assertEqual(self.wait(self.app.start(self.task))["command"]["phase"], "conflict")

    def test_failed_check_and_changed_charter_cannot_resume_silently(self):
        self.save("提交前需要测试")
        self.client.chat.side_effect = ValueError("检查不可用")
        result = self.wait(self.app.start(self.task))
        self.assertEqual(result["command"]["phase"], "conflict")
        self.assertIn("error", result["command"]["checks"]["seat/a"])
        self.save("条款已变化")
        with self.assertRaisesRegex(ValueError, "宪法已更新"):
            self.action(result, "exception")
        with self.assertRaisesRegex(ValueError, "宪法已更新"):
            self.action(result, "recheck")
        self.action(result, "dismiss")
        self.client.propose.assert_not_called()

    def test_recheck_only_failed_seats_and_keep_existing_conflict(self):
        self.save("限制新增文件")
        def check(model, _system, payload):
            self.assertEqual(payload["stage"], "check")
            if model == "seat/c":
                raise ValueError("未完成")
            return {"conflict": "禁止新增" if model == "seat/a" else ""}

        self.client.chat.side_effect = check
        initial = self.wait(self.app.start(self.task | {"maxTokens": 8192}))
        self.assertTrue(initial["command"]["canRecheck"])
        self.assertEqual(self.client.chat.call_count, 3)
        with self.assertRaises(ValueError):
            self.action(initial, "recheck", confirm=False)
        self.client.chat.reset_mock()
        self.client.chat.side_effect = None
        self.client.chat.return_value = {"conflict": ""}
        result = self.wait(self.action(initial, "recheck", models=["seat/a"], maxTokens=16))
        self.app.client.assert_called_with(8192)
        self.client.chat.assert_called_once()
        self.assertEqual(self.client.chat.call_args.args[0], "seat/c")
        self.assertEqual(result["command"]["checks"]["seat/a"]["conflict"], "禁止新增")
        self.assertFalse(result["command"]["canRecheck"])
        self.assertEqual(result["userDecision"], "pending")
        self.assertNotIn("commandException", result["task"])
        with self.assertRaises(ValueError):
            self.action(result, "recheck")
        self.client.propose.assert_not_called()

    def test_schema_capabilities_and_retry_clear_only_failed_checks(self):
        del self.app.client
        self.save("先检查再执行")
        models = [{"id": m, "pricing": {"prompt": "0", "completion": "0"},
                   "supported_parameters": ["max_tokens", *params]} for m, params in zip(
                       self.models, (["structured_outputs"], ["response_format"], ["structured_outputs", "response_format"]))]
        attempts = []
        def answer(endpoint, body=None):
            if endpoint == "models":
                return {"data": models}
            payload = json.loads(body["messages"][1]["content"])
            if payload.get("stage") == "check":
                attempts.append(body)
                text = {"seat/a": '[{"conflict":""}]', "seat/b": 'JSON: {"conflict":""}',
                        "seat/c": 'PRIVATE {"conflict":""}' if len(attempts) <= 3 else '{"conflict":""}'}[body["model"]]
            else:
                response = (rank(payload) if payload.get("stage") == "rank" else
                            {"choice": "通过"} if "decision" in payload else
                            {"text": "已核对"} if "stage" in payload else {"title": "建议", "content": "实施"})
                text = json.dumps(response)
            return {"choices": [{"message": {"content": text}}]}

        with patch.object(OpenRouter, "request", side_effect=answer) as calls:
            self.app.models()
            self.assertIn("seat/a", self.app.client(1024).schema_models)
            data = self.task | {"topK": 3, "maxTokens": 8192}
            quote = self.app.estimate(data)
            data.update(models=[m["model"] for m in quote["items"]], quoteId=quote["quoteId"])
            first = self.wait(self.app.start(data))
            self.assertEqual(len(attempts), 3)
            self.assertEqual(first["command"]["checks"]["seat/c"]["replyIssue"], "format")
            self.assertNotIn("PRIVATE", str(first))
            self.assertEqual(first["command"]["phase"], "conflict")
            self.assertTrue(first["command"]["canRecheck"])
            last = self.wait(self.action(first, "recheck"))
        self.assertEqual(len(attempts), 4)
        self.assertEqual(attempts[-1]["model"], "seat/c")
        for body in attempts:
            self.assertEqual(body["max_tokens"], 8192)
            fmt = body["response_format"]
            if body["model"] == "seat/b":
                self.assertEqual(fmt, {"type": "json_object"})
            else:
                self.assertEqual(fmt["type"], "json_schema")
                self.assertTrue(fmt["json_schema"]["strict"])
                self.assertEqual(fmt["json_schema"]["schema"]["required"], ["conflict"])
                self.assertFalse(fmt["json_schema"]["schema"]["additionalProperties"])
                self.assertTrue(body["provider"]["require_parameters"])
        for call in calls.call_args_list:
            if call.args[0] != "models" and call.args[1] not in attempts:
                body = call.args[1]
                fmt = body.get("response_format", {})
                if json.loads(body["messages"][1]["content"]).get("stage") == "rank" and body["model"] != "seat/b":
                    self.assertEqual(fmt["json_schema"]["name"], "priority_ranking")
                else:
                    self.assertNotEqual(fmt.get("type"), "json_schema")
        self.assertEqual(last["command"]["phase"], "approved")
        self.assertNotIn("commandException", last["task"])
        self.assertEqual(last["userDecision"], "pending")
        self.assertFalse(last["execution"]["members"])
        self.sandbox.check.assert_not_called()

    def test_qwen_flash_check_and_explicit_recheck_use_distinct_formats(self):
        del self.app.client
        self.save("先核对")
        qwen = "qwen/qwen3.5-flash-02-23"
        models = [{"id": qwen, "pricing": {"prompt": "0", "completion": "0"},
                   "supported_parameters": ["max_tokens", "structured_outputs", "response_format",
                                            "reasoning", "tools", "tool_choice"]}]
        task = self.task | {"topK": 1, "models": [qwen], "maxTokens": 4096, "agentGroups": {qwen: "build"}}
        calls = []

        def answer(endpoint, body=None):
            if endpoint == "models":
                return {"data": models}
            calls.append(body)
            if len(calls) == 1:
                return {"choices": [{"finish_reason": "stop", "message": {"content": '"PRIVATE"'}}]}
            tool = {"type": "function", "function": {"name": "report_constitution_check",
                                                     "arguments": '{"conflict":"仍有冲突"}'}}
            return {"choices": [{"finish_reason": "tool_calls", "message": {"content": None, "tool_calls": [tool]}}]}

        with patch.object(OpenRouter, "request", side_effect=answer):
            task["quoteId"] = self.app.estimate(task)["quoteId"]
            first = self.wait(self.app.start(task))
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0]["response_format"], {"type": "json_object"})
            self.assertNotIn("tools", calls[0])
            self.assertIn("字符串", first["command"]["checks"][qwen]["error"])
            self.assertNotIn("PRIVATE", str(first))
            self.assertTrue(first["command"]["canRecheck"])
            result = self.wait(self.action(first, "recheck"))
        self.assertEqual(len(calls), 2)
        for body in calls:
            self.assertEqual(body["reasoning"], {"enabled": False})
            self.assertTrue(body["provider"]["require_parameters"])
            self.assertEqual(body["max_tokens"], 4096)
        self.assertNotIn("response_format", calls[1])
        self.assertEqual(calls[1]["tool_choice"]["function"]["name"], "report_constitution_check")
        self.assertEqual(calls[1]["tools"][0]["function"]["parameters"]["required"], ["conflict"])
        self.assertEqual(result["command"]["checks"][qwen], {"conflict": "仍有冲突"})
        self.assertEqual(result["command"]["phase"], "conflict")
        self.assertNotIn("commandException", result["task"])
        self.sandbox.check.assert_not_called()

    def test_all_plans_vetoed_or_missing_do_not_grant_permission(self):
        self.client.judge.return_value = "no"
        for failed in (False, True):
            if failed:
                self.client.propose.side_effect = ValueError("未返回方案")
            result = self.wait(self.app.start(self.task))
            self.assertEqual(result["command"]["phase"], "unresolved")
            self.assertEqual(len(result["jev"]["topics"]), 0 if failed else 3)
            self.assertNotIn("approvedPlan", result["task"])
            with self.assertRaises(ValueError):
                self.action(result, "start")
        self.sandbox.run.assert_not_called()

    def test_command_cannot_be_combined_with_president_or_reused_source(self):
        for changes in ({"presidentMode": True}, {"commandMode": "yes"}, {"source": {}}, {"agent": None},
                        {"kind": "proposals"}, {"models": ["unrated/no"]}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.app.start(self.task | changes)
        with self.assertRaises(ValueError):
            self.app.start({k: v for k, v in self.task.items() if k != "agent"})
        self.assertEqual(self.app.history(), [])

    def test_cancel_during_deliberation_preserves_no_permission(self):
        entered, release = threading.Event(), threading.Event()
        def review(*args):
            entered.set()
            release.wait(3)
            return {"text": "意见"}
        self.client.chat.side_effect = review
        view = self.app.start(self.task)
        self.assertTrue(entered.wait(2))
        self.app.get(view["id"]).cancel()
        release.set()
        self.wait(view, "cancelled")
        self.client.judge.assert_not_called()
        with self.assertRaises(ValueError):
            self.action(view, "start")

    def test_manual_and_full_chamber_limits_reach_each_chat_and_preserve_history(self):
        del self.app.client
        self.app.catalog = tuple(self.models)
        self.save("先评审")

        def answer(endpoint, body):
            payload = json.loads(body["messages"][1]["content"])
            if payload.get("stage") == "check":
                response = {"conflict": ""}
            elif payload.get("stage") == "rank":
                response = rank(payload)
            elif "decision" in payload:
                response = {"choice": "通过"}
            elif "stage" in payload:
                response = {"text": "可验证"}
            elif body["max_tokens"] == 1024:
                return {"choices": [{"finish_reason": "length", "message": {"content": "{"}}]}
            else:
                response = {"title": "方案", "content": "实施"}
            return {"choices": [{"message": {"content": json.dumps(response)}}]}

        for full in (False, True):
            data = self.task | {"allModels": full, "confirmedCount": len(self.models)}
            for limit in (1024, 6789):
                with patch.object(OpenRouter, "request", side_effect=answer) as calls:
                    run = self.wait(self.app.start(data | {"maxTokens": limit}))
                self.assertEqual(run["task"]["maxTokens"], limit)
                self.assertEqual(run["task"]["agent"]["maxTokens"], 4096)
                self.assertEqual(calls.call_count, (2 if limit == 1024 else 9)*len(self.models))
                for call in calls.call_args_list:
                    self.assertEqual(call.args[1]["max_tokens"], limit)
                if limit == 1024:
                    original = run["id"]
                    self.assertEqual(run["command"]["phase"], "unresolved")
                    self.assertTrue(all(row["replyIssue"] == "length" for row in run["rows"]))
                else:
                    self.assertEqual(run["command"]["phase"], "approved")
                    self.assertEqual(run["userDecision"], "pending")
                    self.assertEqual(self.app.get(original).task["maxTokens"], 1024)
        self.sandbox.check.assert_not_called()

    def test_invalid_limit_rejected_before_any_request(self):
        self.app.catalog = tuple(self.models)
        for full in (False, True):
            for limit in (None, True, 0, -1, 3.5, "4096", 1_000_001):
                with self.subTest(full=full, limit=limit), self.assertRaisesRegex(ValueError, "输出上限"):
                    self.app.start(self.task | {"allModels": full, "confirmedCount": len(self.models),
                                                "maxTokens": limit})
        self.app.client.assert_not_called()

    def test_top_k_native_vote_receives_same_command_and_rules(self):
        del self.app.client
        self.save("禁止删除原文件")
        models = [{"id": model, "pricing": {"prompt": "0", "completion": "0"}} for model in self.models]
        data = self.task | {"topK": 2, "topKMode": "performance", "maxTokens": 8192,
                            "extraModels": ["seat/c"], "jev": {"mode": "native"}}
        with patch.object(self.app.prices, "catalog", return_value=models):
            quote = self.app.estimate(data)
            self.assertTrue(quote["commandMode"])
            self.assertEqual(quote["maxTokens"], 8192)
            data.update(models=[row["model"] for row in quote["items"]], quoteId=quote["quoteId"])
            self.assertEqual(len(data["models"]), 3)
            with self.assertRaisesRegex(ValueError, "重新估价"):
                self.app.start(data | {"commandMode": False})
            with self.assertRaisesRegex(ValueError, "重新估价"):
                self.app.start(data | {"maxTokens": 1024})
            def answer(endpoint, body):
                if endpoint == "decisions":
                    return {"answers": {"vote": {"type": "choice", "choice": "yes"}}}
                payload = json.loads(body["messages"][1]["content"])
                response = (rank(payload) if payload.get("stage") == "rank" else
                            {"conflict": ""} if payload.get("stage")=="check" else
                            {"text": "可验证"} if "stage" in payload else {"title": "计划", "content": "实施"})
                return {"choices": [{"message": {"content": json.dumps(response)}}]}
            with patch.object(OpenRouter, "request", side_effect=answer) as calls:
                result = self.wait(self.app.start(data))
        self.assertEqual(result["command"]["phase"], "approved")
        self.assertEqual(calls.call_count, 27)
        for call in calls.call_args_list:
            endpoint, body = call.args
            raw = json.dumps(body, ensure_ascii=False)
            self.assertIn("禁止删除原文件", raw)
            self.assertIn(self.task["prompt"], raw)
            if endpoint=="decisions":
                self.assertFalse(json.loads(body["state"])["userCommand"]["exceptionConfirmed"])
            else:
                self.assertEqual(body["max_tokens"], 8192)
        self.save("新的要求")
        with self.assertRaisesRegex(ValueError, "宪法已更新"):
            self.action(result, "start")
