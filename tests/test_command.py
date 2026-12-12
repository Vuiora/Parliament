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
        self.client.chat.return_value = {"text": "检查覆盖范围"}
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

    def test_each_member_proposes_and_receives_discussion_before_any_vote(self):
        votes = []

        def judge(model, state, question, mode):
            votes.append((model, state, self.client.propose.call_count))
            return "no" if state["topic"] == "C1" and model == "seat/c" else "yes"

        self.client.judge.side_effect = judge
        data = self.task | {"autoExecute": True, "jev": {"vetoPercent": 30}, "approvedPlan": {"id": "fake"}}
        result = self.wait(self.app.start(data))
        self.assertEqual({call.args[0] for call in self.client.propose.call_args_list}, set(self.models))
        self.assertEqual(len(votes), 6)
        for model, state, completed in votes:
            self.assertEqual(completed, 3)
            self.assertIn(state["topic"], ["C1", "C2"])
            self.assertEqual(state["candidate"]["kind"], "commandPlan")
            self.assertEqual({msg["model"] for msg in state["broadcasts"] if msg["role"] == "review"},
                             set(self.models))
            self.assertNotIn("original_content", str(state))
        self.assertEqual([r["model"] for r in result["rows"]], ["seat/b", "seat/a", "seat/c"])
        self.assertTrue(result["jev"]["topics"][0]["challenged"])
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
            if "stage" in data:
                return {"text": "评审"}
            return {"action": "write", "summary": "验证", "files": [{"path": "verify.py", "content": "pass"}]}

        self.client.chat.side_effect = chat
        data = self.task | {"commandException": True, "autoExecute": True, "maxTokens": 6800,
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
                response = ({"choice": "通过"} if "decision" in payload else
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
                self.assertNotEqual(call.args[1].get("response_format", {}).get("type"), "json_schema")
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
                self.assertEqual(calls.call_count, (2 if limit == 1024 else 4)*len(self.models))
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
                response = ({"conflict": ""} if payload.get("stage")=="check" else
                            {"text": "可验证"} if "stage" in payload else {"title": "计划", "content": "实施"})
                return {"choices": [{"message": {"content": json.dumps(response)}}]}
            with patch.object(OpenRouter, "request", side_effect=answer) as calls:
                result = self.wait(self.app.start(data))
        self.assertEqual(result["command"]["phase"], "approved")
        self.assertEqual(calls.call_count, 12)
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
