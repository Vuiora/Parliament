import http.client
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from seirei import agent
from seirei.demo import EXAMPLE
from seirei.engine import ACTIVE, Workbench
from seirei.project import available
from seirei.router import OpenRouter
from seirei.sandbox import Docker
from seirei.server import make_server


READ = {"action": "read", "paths": ["input.py"]}
WRITE = {"action": "write", "summary": "修复并创建说明", "files": [
    {"path": "input.py", "content": "value = 2\n"}, {"path": "note.md", "content": "# 更新\n"}]}


class AgentTest(unittest.TestCase):
    def setUp(self):
        fixtures = ["vote/a", "vote/b", "vote/c", "vote/extra", "author/a"] + [f"seat/{i}" for i in range(8)]
        self.enterContext(patch.dict(agent.arena_scores(), dict.fromkeys(fixtures, 1300)))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / "src"
        self.folder.mkdir()
        (self.folder / "input.py").write_text("value = 1\n", encoding="utf-8")
        (self.folder / "lib.py").write_text("READ_ONLY", encoding="utf-8")
        (self.folder / "spec.py").write_text("LOCAL_ONLY", encoding="utf-8")
        (self.root / "input.py").write_text("DO_NOT_TOUCH", encoding="utf-8")
        self.sandbox = Mock(image="fixture", timeout=15)
        self.sandbox.check.return_value = "fixture"
        self.sandbox.run.return_value = {"passed": True, "log": "LOCAL_LOG"}
        self.app = Workbench(self.root, self.sandbox, key="test-only")
        self.plan = {"folder": "src", "checks": ["python spec.py"],
                     "editable": ["input.py"], "files": ["input.py", "lib.py"], "support": ["spec.py"],
                     "steps": 4, "maxTokens": 2048}
        self.data = {"kind": "decision", "models": ["vote/a", "vote/b", "vote/c"],
                     "agentGroups": {"vote/a": "build", "vote/b": "lean", "vote/c": "reason"},
                     "prompt": "将 value 改为 2", "agent": self.plan}

    def wait(self, rid):
        job = self.app.get(rid)
        end = time.monotonic() + 5
        while job.view(short=True)["state"] in ACTIVE:
            self.assertLess(time.monotonic(), end)
            time.sleep(.005)
        return job.view()

    def proposal_source(self):
        with patch.object(OpenRouter, "propose", return_value={"title": "主题", "content": "实际提案"}):
            prior = self.wait(self.app.start({"kind": "proposals", "prompt": "议题", "models": ["author/a"]})["id"])
        return {"id": prior["id"], "model": "author/a", "type": "proposal"}

    def vote(self, votes=None, **data):
        if votes and "source" not in data:
            data["source"] = self.proposal_source()
        votes = votes or {}
        def decide(model, question, context):
            self.assertIn("agent", context)
            for private in ["value = 1", "READ_ONLY", "LOCAL_ONLY", str(self.root)]:
                self.assertNotIn(private, str(context))
            self.assertNotIn("support", context["agent"])
            return {"choice": votes.get(model, "yes")}
        with patch.object(OpenRouter, "decide", side_effect=decide):
            return self.wait(self.app.start(self.data | data)["id"])

    def action(self, run, action="start", **data):
        return self.app.agent_action({"id": run["id"], "action": action, "confirm": True} | data)

    def execute(self, run, *replies):
        def reply(model, system, data):
            return replies[run["task"]["agent"]["steps"] - data["stepsLeftIncludingThis"]]
        with patch.object(OpenRouter, "chat", side_effect=reply) as call, \
                patch.object(OpenRouter, "adopt", return_value={"choice": "P1"}) as adopt:
            result = self.wait(self.action(run)["id"])
            models = set(run["task"]["models"])
            self.assertEqual({c.args[0] for c in call.call_args_list}, models)
            if result["execution"].get("final"):
                self.assertEqual({c.args[0] for c in adopt.call_args_list}, models)
                self.assertEqual(adopt.call_count, len(models))
            self.assertNotIn("LOCAL_", str(adopt.call_args_list))
            self.assertNotIn("LOCAL_", str(call.call_args_list))
            if not any("lib.py" in r.get("paths", []) for r in replies):
                self.assertNotIn("READ_ONLY", str(call.call_args_list))
            return result["execution"], call

    def test_read_modify_create_test_preview_and_bound_confirmation(self):
        run = self.vote()
        self.assertEqual(run["execution"]["state"], "approved")
        self.sandbox.run.assert_not_called()
        with self.assertRaises(ValueError):
            self.action(run, confirm=False)
        view, chat = self.execute(run, READ, WRITE)
        self.assertEqual(chat.call_args_list[0].args[2]["contents"], {})
        second = [c.args[2] for c in chat.call_args_list if c.args[2]["contents"]]
        self.assertEqual(len(second), 3)
        self.assertTrue(all("value = 1" in c["contents"]["input.py"] for c in second))
        self.assertEqual(self.sandbox.run.call_count, 3)
        self.assertEqual(view["state"], "preview", view)
        self.assertEqual(view["selected"], "P1")
        self.assertEqual({m["option"] for m in view["members"]}, {"P1"})
        self.assertEqual(view["final"]["scores"]["P1"]["votes"], 3)
        self.assertIn("note.md", view["diff"])
        self.assertEqual(self.sandbox.run.call_args.args[1]["spec.py"], "LOCAL_ONLY")
        self.assertEqual(self.sandbox.run.call_args.args[2], "python spec.py")
        with self.assertRaises(ValueError):
            self.action(run, "apply", previewId="earlier")
        with self.assertRaises(ValueError):
            self.action(run, "apply", previewId=view["previewId"], confirm=False)
        self.assertFalse((self.folder / "note.md").exists())
        self.assertEqual((self.folder / "input.py").read_text(), "value = 1\n")
        result = self.action(run, "apply", previewId=view["previewId"])
        self.assertEqual(result["execution"]["state"], "applied")
        self.assertEqual((self.folder / "input.py").read_text(), "value = 2\n")
        self.assertTrue((self.folder / "note.md").is_file())
        self.assertEqual((self.root / "input.py").read_text(), "DO_NOT_TOUCH")
        with self.assertRaises(ValueError):
            self.action(run, "apply", previewId=view["previewId"])
        with self.assertRaises(ValueError):
            self.app.deploy(run["id"], "agent/one", True)

    def test_failed_tests_block_apply_and_feed_back_only_result(self):
        self.sandbox.run.return_value = {"passed": False, "log": "LOCAL_LOG"}
        run = self.vote(agent=self.plan | {"steps": 2})
        view, _ = self.execute(run, READ, WRITE)
        self.assertEqual(view["state"], "failed")
        self.assertNotIn("previewId", view)
        with self.assertRaises(ValueError):
            self.action(run, "apply", previewId="fake")
        self.sandbox.run.side_effect = lambda digest, files, cmd: {
            "passed": "3" in files["input.py"], "log": "LOCAL_LOG"}
        fix = WRITE | {"files": [{"path": "input.py", "content": "value = 3\n"}]}
        view, chat = self.execute(self.vote(), READ, WRITE, fix)
        self.assertEqual(view["state"], "preview")
        self.assertEqual(chat.call_args_list[-1].args[2]["testResults"], [{"index": 1, "passed": False}])
        expected = (self.folder / "input.py").read_bytes().decode().replace("1", "2")
        self.assertEqual(chat.call_args_list[-1].args[2]["contents"]["input.py"], expected)

    def test_decision_is_server_computed_no_or_no_valid_cannot_start(self):
        for vote, expected in [("no", "rejected"), ("abstain", "absent")]:
            run = self.vote(dict.fromkeys(self.data["models"], vote))
            self.assertEqual(run["execution"]["state"], expected)
            with self.assertRaises(ValueError):
                self.action(run, outcome="yes")
            with self.assertRaises(ValueError):
                self.action(run, "rule", choice="yes", reason="覆盖")
        with self.assertRaises(ValueError):
            self.app.start(self.data | {"agentGroups": {"vote/a": "lean"}})
        with self.assertRaises(ValueError):
            self.app.start(self.data | {"retryOf": run["id"]})

    def test_conflict_needs_one_explicit_ruling(self):
        run = self.vote({"vote/c": "no"}, agentGroups={"vote/a": "lean", "vote/b": "lean", "vote/c": "build"})
        self.assertEqual(run["execution"]["state"], "disputed")
        with self.assertRaises(ValueError):
            self.action(run)
        with self.assertRaises(ValueError):
            self.action(run, "rule", choice="yes", reason="")
        result = self.action(run, "rule", choice="yes", reason="审查完成")
        self.assertEqual(result["rows"], run["rows"])
        with self.assertRaises(ValueError):
            self.action(run, "rule", choice="no", reason="重复裁决")
        self.assertEqual(self.execute(result, READ, WRITE)[0]["state"], "preview")

    def test_rejects_escaped_folders_and_injected_paths_before_vote(self):
        (self.root / ".private").mkdir()
        (self.root / "empty").mkdir()
        folders = []
        available(self.root, folders=folders)
        self.assertEqual(set(folders), {".", "src", "empty"})
        with patch.object(OpenRouter, "decide") as call:
            for change in [{"folder": x} for x in ("..", "/src", "src/..", ".private", "src\\..", "D:/x")] + [
                    {"new": ["../note.md"]}, {"files": ["../input.py"]}, {"editable": ["spec.py"]},
                    {"steps": 0}, {"checks": [""]}, {"model": "other/executor"},
                    {"models": ["vote/c"]}, {"maxTokens": -1}]:
                with self.subTest(change=change), self.assertRaises((ValueError, OSError)):
                    self.app.start(self.data | {"agent": self.plan | change})
            call.assert_not_called()

    def test_model_cannot_change_scope_run_commands_or_read_support(self):
        for replies in [
                [{"action": "read", "paths": ["spec.py"]}],
                [{"action": "read", "paths": ["../input.py"]}],
                [{"action": "test", "command": "invalid"}],
                [{"action": "delete", "summary": "invalid"}],
                [WRITE],
                [READ, WRITE | {"files": [{"path": "../input.py", "content": "bad"}]}],
                [{"action": "read", "paths": ["lib.py"]}, WRITE | {"files": [{"path": "lib.py", "content": "bad"}]}]]:
            with self.subTest(replies=replies):
                view, _ = self.execute(self.vote(), *replies)
                self.assertEqual(view["state"], "failed")
                self.assertNotIn("previewId", view)
        self.sandbox.run.assert_not_called()
        self.assertEqual((self.folder / "lib.py").read_text(), "READ_ONLY")

    def test_guard_local_edits_before_agent_and_before_apply(self):
        run = self.vote()
        (self.folder / "lib.py").write_text("updated")
        with self.assertRaisesRegex(ValueError, "变化"):
            self.action(run)
        run = self.vote()
        view, _ = self.execute(run, READ, WRITE)
        (self.folder / "input.py").write_text("updated locally")
        with self.assertRaisesRegex(ValueError, "变化"):
            self.action(run, "apply", previewId=view["previewId"])
        self.assertFalse((self.folder / "note.md").exists())

    def test_partial_replacements_are_unique_and_keep_line_endings(self):
        path = self.folder / "input.py"
        path.write_bytes(b"# ok\r\nvalue = 1\r\n")
        patch_file = {"path": "input.py", "edits": [{"before": "value = 1\n", "after": "value = 2\n"}]}
        run = self.vote()
        view, _ = self.execute(run, READ, WRITE | {"files": [patch_file]})
        self.action(run, "apply", previewId=view["previewId"])
        self.assertEqual(path.read_bytes(), b"# ok\r\nvalue = 2\r\n")
        for prefix in ["missing", " ", ""]:
            patch_file["edits"][0]["before"] = prefix
            failed, _ = self.execute(self.vote(), READ, WRITE | {"files": [patch_file]})
            self.assertEqual(failed["state"], "failed")
            self.assertNotIn("previewId", failed)

    def test_agent_from_existing_proposal_uses_original_text(self):
        source = self.proposal_source()
        run = self.vote(source=source, statement={"content": "伪造的正文"})
        view, calls = self.execute(run, READ, WRITE)
        self.assertEqual(view["state"], "preview")
        self.assertEqual(calls.call_args.args[2]["task"]["statement"]["content"], "实际提案")

    def test_one_step_creation_without_read_and_no_tests(self):
        plan = self.plan | {"editable": [], "files": [], "support": [], "checks": [], "steps": 1}
        run = self.vote(agent=plan)
        view, _ = self.execute(run, WRITE | {"files": [WRITE["files"][1]]})
        self.assertEqual(view["state"], "preview")
        self.sandbox.check.assert_not_called()
        self.assertFalse((self.folder / "note.md").exists())

    def test_folder_access_browses_reads_and_tests_before_a_single_apply(self):
        nested = self.folder / "module"
        nested.mkdir()
        target = nested / "main.py"
        target.write_text("value = 1\n", encoding="utf-8")
        plan = {"access": "folder", "folder": "src", "checks": ["python spec.py"]}
        run = self.vote(agent=plan)
        self.assertNotIn("module/main.py", str(self.app.get(run["id"]).context))
        self.assertIn("module/main.py", run["execution"]["folderFiles"])
        self.assertEqual(run["execution"]["folderCount"], 2)
        view, chat = self.execute(run, {"action": "list", "path": "module"},
                                  {"action": "read", "paths": ["module/main.py"]},
                                  WRITE | {"files": [
                                      {"path": "module/main.py", "edits": [{"before": "1", "after": "2"}]},
                                      {"path": "new/usage.md", "content": "guide"}]})
        self.assertEqual(view["state"], "preview", view)
        for call in chat.call_args_list:
            payload = call.args[2]
            self.assertNotIn(str(self.root), str(payload))
            self.assertNotIn("DO_NOT_TOUCH", str(payload))
            self.assertNotIn("READ_ONLY", str(payload))
            self.assertNotIn("LOCAL_ONLY", str(payload))
            if payload["stepsLeftIncludingThis"] == 5:
                self.assertEqual(payload["directory"]["folders"], ["module"])
            else:
                self.assertEqual(payload["directory"]["files"], ["module/main.py"])
            expected = {"module/main.py": target.read_bytes().decode()} if payload["stepsLeftIncludingThis"] == 3 else {}
            self.assertEqual(payload["contents"], expected)
        self.assertEqual(len(chat.call_args_list), 9)
        self.assertTrue(all("浏览目录 · module" in m["events"] for m in view["members"]))
        inputs = self.sandbox.run.call_args.args[1]
        self.assertEqual(inputs["spec.py"], "LOCAL_ONLY")
        self.assertEqual(inputs["module/main.py"].splitlines(), ["value = 2"])
        self.assertEqual(inputs["new/usage.md"], "guide")
        self.assertEqual(target.read_text(), "value = 1\n")
        self.assertFalse((self.folder / "new").exists())
        self.action(run, "apply", previewId=view["previewId"])
        self.assertEqual(target.read_text(), "value = 2\n")
        self.assertEqual((self.folder / "new" / "usage.md").read_text(), "guide")

    def test_folder_access_cannot_read_outside_or_expand_its_frozen_scope(self):
        (self.folder / "secret.json").write_text("PRIVATE")
        (self.folder / ".hidden").mkdir()
        (self.folder / ".hidden" / "notes.txt").write_text("PRIVATE")
        (self.folder / "binary.py").write_bytes(b"\0x")
        plan = {"access": "folder", "folder": "src", "steps": 1}
        for reply in [
            {"action": "list", "path": ".."}, {"action": "list", "path": ".hidden"},
            {"action": "read", "paths": ["secret.json"]}, {"action": "read", "paths": ["binary.py"]},
            {"action": "read", "paths": ["../input.py"]},
            {"action": "read", "paths": ["late.py"]}, WRITE,
            WRITE | {"files": [{"path": "../out.py", "content": "bad"}]},
        ]:
            with self.subTest(reply=reply):
                run = self.vote(agent=plan)
                self.assertCountEqual(run["execution"]["folderFiles"], ["input.py", "lib.py", "spec.py"])
                late = self.folder / "late.py"
                late.write_text("added after vote")
                try:
                    view, _ = self.execute(run, reply)
                finally:
                    late.unlink()
                self.assertEqual(view["state"], "failed")
                self.assertNotIn("previewId", view)
        self.assertFalse((self.root / "out.py").exists())
        self.assertEqual((self.folder / "input.py").read_text(), "value = 1\n")

    def test_folder_permissions_are_separate_from_manual_and_bound_to_quote(self):
        plan = {"access": "folder", "folder": "src"}
        data = self.data | {"agent": plan, "topK": 3, "maxTokens": 512}
        models = [{"id": m, "pricing": {"prompt": "0", "completion": "0"}} for m in self.data["models"]]
        with patch.object(OpenRouter, "request", return_value={"data": models}):
            price = self.app.estimate(data)
        with self.assertRaisesRegex(ValueError, "重新估价"):
            self.app.start(data | {"agent": plan | {"access": "manual"}, "quoteId": price["quoteId"]})
        for change in ({"access": "any"}, {"access": True}, {"support": ["spec.py"]},
                       {"files": ["input.py"]}, {"folder": ".."}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.app.estimate(data | {"agent": plan | change})
        run = self.vote(agent={"folder": "src"})
        self.assertNotIn("folderFiles", run["execution"])
        self.assertEqual(self.execute(run, READ)[0]["state"], "failed")

    def test_folder_access_large_project_and_local_changes(self):
        for i in range(50):
            (self.folder / f"part_{i}.py").write_text("x = 0")
        path = self.folder / "input.py"
        before = "x" * 105000 + "\nold"
        path.write_text(before, encoding="utf-8")
        plan = {"access": "folder", "folder": "src"}
        run = self.vote(agent=plan)
        view, _ = self.execute(run, READ, WRITE | {"files": [
            {"path": "input.py", "edits": [{"before": "old", "after": "new"}]},
            {"path": "doc/usage.md", "content": "guide"}]})
        self.assertEqual(view["state"], "preview")
        path.write_text("local update")
        with self.assertRaisesRegex(ValueError, "变化"):
            self.action(run, "apply", previewId=view["previewId"])
        self.assertFalse((self.folder / "doc").exists())
        self.assertEqual(path.read_text(), "local update")
        run = self.vote(agent=plan)
        (self.folder / "part_0.py").write_text("local update")
        with self.assertRaisesRegex(ValueError, "变化"):
            self.action(run)

    @unittest.skipUnless(os.getenv("SEIREI_DOCKER_TESTS") == "1", "requires Docker")
    def test_automatic_folder_runs_real_test_on_the_copy_not_the_project(self):
        self.app.sandbox = Docker()
        (self.folder / "spec.py").write_text("from input import value\nassert value == 2\n")
        plan = {"access": "folder", "folder": "src", "checks": ["python spec.py"]}
        run = self.vote(agent=plan, models=["vote/a"], agentGroups={"vote/a": "build"})
        with patch.object(OpenRouter, "chat", side_effect=[READ, WRITE]), \
                patch.object(OpenRouter, "adopt", return_value={"choice": "P1"}):
            self.action(run)
            job = self.app.get(run["id"])
            end = time.monotonic() + 45
            while job.view(short=True)["state"] in ACTIVE:
                self.assertLess(time.monotonic(), end)
                time.sleep(.05)
        view = job.view()["execution"]
        self.assertEqual(view["state"], "preview", view)
        self.assertTrue(view["tests"][0]["passed"])
        self.assertEqual((self.folder / "input.py").read_text(), "value = 1\n")
        self.assertFalse((self.folder / "note.md").exists())

    def test_folder_only_vote_creates_nested_output_only_on_confirmation(self):
        run = self.vote(agent={"folder": "src"})
        self.assertTrue(run["task"]["agent"]["autoCreate"])
        self.assertNotIn("new", run["task"]["agent"])
        answer = WRITE | {"files": [{"path": "新模块/src/hello.py", "content": "answer=42"},
                                   {"path": "新模块/说明.md", "content": "# 说明"}]}
        view, calls = self.execute(run, answer)
        self.assertNotIn("new", calls.call_args.args[2]["scope"])
        self.assertEqual(view["state"], "preview")
        self.assertEqual(view["final"]["valid"], 3)
        self.assertIn("新模块/src/hello.py", view["diff"])
        self.assertFalse((self.folder / "新模块").exists())
        self.action(run, "apply", previewId=view["previewId"])
        self.assertEqual((self.folder / "新模块/src/hello.py").read_text(), "answer=42")
        self.assertEqual((self.folder / "新模块/说明.md").read_text(encoding="utf-8"), "# 说明")
        self.assertFalse((self.root / "新模块").exists())

    def test_unselected_file_conflict_retries_without_reading_or_overwriting(self):
        run = self.vote(agent={"folder": "src", "steps": 2})
        collision = WRITE | {"files": [{"path": "lib.py", "content": "bad"}]}
        replacement = WRITE | {"files": [{"path": "generated/lib.py", "content": "new"}]}
        view, calls = self.execute(run, collision, replacement)
        self.assertEqual(view["state"], "preview")
        self.assertEqual(view["paths"], ["generated/lib.py"])
        self.assertEqual(sum("pathConflict" in c.args[2] for c in calls.call_args_list), 3)
        self.action(run, "apply", previewId=view["previewId"])
        self.assertEqual((self.folder / "lib.py").read_text(), "READ_ONLY")
        self.assertEqual((self.folder / "generated/lib.py").read_text(), "new")

    def test_folder_only_cannot_write_existing_files_or_escape(self):
        for path in ("lib.py", "spec.py", "../parent.py", "app/../../escape.py",
                     "/absolute.py", "D:/temp/file.py", ".git/config.py", "a/.env", "file.exe"):
            with self.subTest(path=path):
                run = self.vote(agent={"folder": "src", "steps": 1})
                view, _ = self.execute(run, WRITE | {"files": [{"path": path, "content": "bad"}]})
                self.assertEqual(view["state"], "failed")
                self.assertNotIn("previewId", view)
        self.assertEqual((self.folder / "lib.py").read_text(), "READ_ONLY")
        self.assertEqual((self.folder / "spec.py").read_text(), "LOCAL_ONLY")
        self.assertFalse((self.root / "parent.py").exists())

    def test_final_selected_member_keeps_its_own_new_paths(self):
        run = self.vote(agent={"folder": "src", "checks": ["run tests"]})
        def write(model, system, data):
            return WRITE | {"files": [{"path": f"new/{model[-1]}.py", "content": model[-1]}]}
        with patch.object(OpenRouter, "chat", side_effect=write), \
                patch.object(OpenRouter, "adopt", return_value={"choice": "P2"}):
            view = self.wait(self.action(run)["id"])["execution"]
        self.assertEqual(view["paths"], ["new/b.py"])
        self.assertEqual({tuple(c.args[1]) for c in self.sandbox.run.call_args_list},
                         {("new/a.py",), ("new/b.py",), ("new/c.py",)})
        self.assertFalse((self.folder / "new").exists())
        self.action(run, "apply", previewId=view["previewId"])
        self.assertEqual([p.name for p in (self.folder / "new").iterdir()], ["b.py"])

    def test_file_created_by_user_after_preview_blocks_the_entire_write(self):
        run = self.vote()
        view, _ = self.execute(run, READ, WRITE)
        note = self.folder / "note.md"
        note.write_text("created locally", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "冲突"):
            self.action(run, "apply", previewId=view["previewId"])
        self.assertEqual(note.read_text(), "created locally")
        self.assertEqual((self.folder / "input.py").read_text(), "value = 1\n")

    def test_readonly_input_can_inform_a_new_file_without_editing_source(self):
        run = self.vote(agent={"folder": "src", "files": ["input.py"]})
        view, _ = self.execute(run, READ, WRITE | {"files": [{"path": "docs/intro.md", "content": "one"}]})
        self.assertEqual(view["state"], "preview")
        self.action(run, "apply", previewId=view["previewId"])
        self.assertEqual((self.folder / "docs/intro.md").read_text(), "one")
        self.assertEqual((self.folder / "input.py").read_text(), "value = 1\n")

    @unittest.skipUnless(os.getenv("SEIREI_DOCKER_TESTS") == "1", "requires Docker")
    def test_new_nested_tree_is_tested_in_containers_before_writing(self):
        self.app.sandbox = Docker()
        run = self.vote(agent={"folder": "src", "checks": ["python module/app.py"]})
        answer = WRITE | {"files": [{"path": "module/app.py", "content": "print(42)\n"}]}
        with patch.object(OpenRouter, "chat", return_value=answer), \
                patch.object(OpenRouter, "adopt", return_value={"choice": "P1"}):
            self.action(run)
            job = self.app.get(run["id"])
            end = time.monotonic() + 50
            while job.view(short=True)["state"] in ACTIVE:
                self.assertLess(time.monotonic(), end)
                time.sleep(.1)
        view = job.view()["execution"]
        self.assertEqual(view["state"], "preview", view)
        self.assertTrue(all("42" in m["tests"][0]["log"] for m in view["members"]))
        self.assertFalse((self.folder / "module").exists())
        self.action(run, "apply", previewId=view["previewId"])
        self.assertEqual((self.folder / "module/app.py").read_text(), "print(42)\n")

    def test_analysis_without_test_has_no_write_action(self):
        run = self.vote(agent=self.plan | {"editable": [], "checks": []})
        view, _ = self.execute(run, READ, {"action": "finish", "summary": "已阅读"})
        self.assertEqual(view["state"], "reported")
        self.sandbox.check.assert_not_called()
        with self.assertRaises(ValueError):
            self.action(run, "apply", previewId="fake")

    def test_top_k_quote_covers_permissions_and_binds_the_same_council(self):
        names = list(agent.arena_scores())[:2]
        data = self.data | {"topKMode": "performance", "topK": 2, "maxTokens": 512}
        catalog = [{"id": n, "pricing": {"prompt": "0", "completion": "0"}} for n in names]
        with patch.object(OpenRouter, "request", return_value={"data": catalog}):
            q = self.app.estimate(data)
        for change in ({"steps": 2}, {"checks": []}, {"editable": []}):
            with self.assertRaisesRegex(ValueError, "重新估价"):
                self.app.start(data | {"agent": self.plan | change, "quoteId": q["quoteId"], "models": names})
        run = self.vote(**(data | {"agentGroups": dict.fromkeys(names, "build"), "quoteId": q["quoteId"], "models": names}))
        self.assertEqual(run["execution"]["state"], "approved")
        self.assertEqual(self.execute(run, READ, WRITE)[0]["state"], "preview")

    def test_top_k_additions_join_authorization_execution_and_final_vote(self):
        names = list(agent.arena_scores())[:2] + ["vote/extra"]
        data = self.data | {"topKMode": "performance", "topK": 2, "maxTokens": 512,
                            "extraModels": [names[0], names[2]]}
        catalog = [{"id": n, "pricing": {"prompt": "0", "completion": "0"}} for n in names]
        with patch.object(OpenRouter, "request", return_value={"data": catalog}):
            q = self.app.estimate(data)
        body = data | {"quoteId": q["quoteId"], "models": names}
        with self.assertRaisesRegex(ValueError, "派系名单"):
            self.app.start(body | {"agentGroups": dict.fromkeys(names[:2], "build")})
        run = self.vote(**(body | {"agentGroups": dict.fromkeys(names, "build")}))
        self.assertEqual([row["model"] for row in run["rows"]], names)
        result, _ = self.execute(run, READ, WRITE)
        self.assertEqual(result["state"], "preview")
        self.assertEqual([row["model"] for row in result["members"]], names)
        self.assertCountEqual([row["model"] for row in result["final"]["rows"]], names)

    def test_stop_does_not_undo_vote_or_enable_writing(self):
        run = self.vote()
        entered, unblock = threading.Event(), threading.Event()
        def step(*args):
            entered.set()
            unblock.wait(3)
            return READ
        with patch.object(OpenRouter, "chat", side_effect=step):
            self.action(run)
            self.assertTrue(entered.wait(2))
            self.app.get(run["id"]).cancel()
            unblock.set()
            result = self.wait(run["id"])
        self.assertEqual(result["state"], "finished")
        self.assertEqual(result["execution"]["state"], "cancelled")
        self.assertEqual(result["rows"], run["rows"])

    def contest(self, run, choices):
        def write(model, system, data):
            if not data["contents"]:
                return READ
            return {"action": "write", "summary": "实现", "files": [
                {"path": "input.py", "content": f"value = '{model[-1]}'\n"}]}

        def vote(model, goal, candidates):
            choice = choices[model]
            if isinstance(choice, Exception):
                raise choice
            return {"choice": choice, "reason": f"选择 {choice}"}

        with patch.object(OpenRouter, "chat", side_effect=write), \
                patch.object(OpenRouter, "adopt", side_effect=vote) as adopt:
            result = self.wait(self.action(run, model="other/executor", models=["vote/a"])["id"])
        self.assertEqual(result["rows"], run["rows"])
        self.assertEqual({c.args[0] for c in adopt.call_args_list}, set(run["task"]["models"]))
        return result["execution"], adopt

    def test_parallel_private_copies_entire_house_votes_only_after_checks(self):
        barrier = threading.Barrier(3, timeout=2)
        def test(digest, inputs, command):
            self.assertEqual(command, "python spec.py")
            barrier.wait()
            return {"passed": "'c'" not in inputs["input.py"], "log": "LOCAL_LOG"}
        self.sandbox.run.side_effect = test
        run = self.vote({"vote/b": "no"}, agent=self.plan | {"steps": 2})
        view, adopt = self.contest(run, {"vote/a": "P2", "vote/b": "P1", "vote/c": "P2"})
        self.assertEqual(view["state"], "preview", view)
        self.assertEqual(view["winner"], "vote/b")
        self.assertEqual(view["final"]["scores"]["P2"]["votes"], 2)
        self.assertEqual([m["state"] for m in view["members"]], ["eligible", "eligible", "failed"])
        self.assertEqual(self.sandbox.run.call_count, 3)
        for call in adopt.call_args_list:
            self.assertEqual({c["id"] for c in call.args[2]}, {"P1", "P2"})
            for private in ["'c'", "LOCAL_", "vote/", "spec.py':", "READ_ONLY", str(self.root)]:
                self.assertNotIn(private, str(call.args[1:]))
        self.assertEqual((self.folder / "input.py").read_text(), "value = 1\n")
        self.action(run, "apply", previewId=view["previewId"], choice="P1")
        self.assertEqual((self.folder / "input.py").read_text(), "value = 'b'\n")

    def test_final_disagreement_separate_from_original_decision_and_bound_to_eligible_options(self):
        run = self.vote(agentGroups={"vote/a": "build", "vote/b": "build", "vote/c": "lean"})
        view, _ = self.contest(run, {"vote/a": "P1", "vote/b": "P1", "vote/c": "P3"})
        self.assertEqual(view["state"], "split")
        self.assertEqual(view["outcome"], "direct")
        self.assertEqual(view["final"]["outcome"], "disputed")
        for op, fields in [("apply", {"previewId": "x"}), ("start", {}),
                           ("rule", {"choice": "yes", "reason": "x"}),
                           ("resolve", {"choice": "P4", "reason": "x"}),
                           ("resolve", {"choice": "P1", "reason": ""}),
                           ("resolve", {"choice": "P3", "reason": "x", "confirm": False})]:
            with self.assertRaises(ValueError):
                self.action(run, op, **fields)
        done = self.action(run, "resolve", choice="P3", reason="符合要求")["execution"]
        self.assertEqual(done["state"], "preview")
        self.assertEqual(done["final"]["rows"], view["final"]["rows"])
        self.assertEqual(done["final"]["ruling"]["choice"], "P3")
        self.assertIn("'c'", done["diff"])
        self.assertNotIn("ruling", done)
        with self.assertRaises(ValueError):
            self.action(run, "resolve", choice="P1", reason="重复裁决")
        self.assertEqual((self.folder / "input.py").read_text(), "value = 1\n")

    def test_empty_votes_decline_and_invalid_replies_cannot_approve(self):
        for choice, state in [("reject", "declined"), ("abstain", "unresolved"), ("P99", "unresolved")]:
            run = self.vote()
            view, _ = self.contest(run, {"vote/a": choice, "vote/b": choice, "vote/c": ValueError("不可用")})
            self.assertEqual(view["state"], state)
            self.assertNotIn("previewId", view)
            with self.assertRaises(ValueError):
                self.action(run, "resolve", choice="P1", reason="覆盖")
            with self.assertRaises(ValueError):
                self.action(run, "apply", previewId="fake")

    def test_a_single_eligible_result_is_still_voted_on(self):
        run = self.vote()
        def chat(model, system, data):
            if model != "vote/a":
                raise ValueError("没有提交")
            return WRITE if data["contents"] else READ
        with patch.object(OpenRouter, "chat", side_effect=chat), \
                patch.object(OpenRouter, "adopt", return_value={"choice": "reject"}) as vote:
            result = self.wait(self.action(run)["id"])["execution"]
        self.assertEqual(vote.call_count, 3)
        self.assertEqual(result["state"], "declined")
        self.assertNotIn("previewId", result)

    def test_full_roster_independent_reports_and_on_demand_detail(self):
        models = [f"seat/{i}" for i in range(8)]
        self.app.catalog = tuple(models)
        plan = self.plan | {"editable": [], "checks": []}
        run = self.vote(models=models, agent=plan, agentGroups=dict.fromkeys(models, "lean"),
                        allModels=True, confirmedCount=len(models))
        def chat(model, system, data):
            return {"action": "finish", "summary": model} if data["contents"] else READ
        with patch.object(OpenRouter, "chat", side_effect=chat), \
                patch.object(OpenRouter, "adopt", return_value={"choice": "P7"}) as vote:
            view = self.wait(self.action(run)["id"])["execution"]
        self.assertEqual(view["state"], "reported")
        self.assertEqual(view["summary"], "seat/6")
        self.assertEqual(vote.call_count, 8)
        self.assertEqual(len(vote.call_args.args[2]), 8)
        self.assertNotIn("summary", view["members"][0])
        other = self.app.get(run["id"]).view(focus="seat/0")["execution"]
        self.assertEqual(other["members"][0]["summary"], "seat/0")
        self.assertNotIn("previewId", other)

    def test_weighted_majority_with_faction_ties_and_abstentions(self):
        groups = {"demo/opal": "build", "demo/amber": "build", "demo/cobalt": "lean"}
        rows = [{"model": m, "choice": c} for m, c in zip(groups, ("P1", "P2", "abstain"))]
        report = agent.tally(rows, groups, ["P1", "P2", "reject"])
        self.assertEqual(report["outcome"], "P1")
        self.assertEqual(report["active"], 1)
        self.assertEqual(report["scores"]["P1"]["parties"], ["build"])
        rows[2]["choice"] = "P2"
        self.assertEqual(agent.tally(rows, groups, ["P1", "P2"])["outcome"], "disputed")

    def test_router_sends_anonymous_candidates_and_keeps_complete_local_preview(self):
        run = self.vote()
        requests = []
        def api(path, body):
            self.assertEqual(path, "chat/completions")
            self.assertEqual(body["max_tokens"], 2048)
            payload = json.loads(body["messages"][1]["content"])
            if "candidates" in payload:
                requests.append(payload)
                answer = {"choice": "P2", "reason": "简洁"}
            elif payload["contents"]:
                answer = {"action": "write", "summary": "方案", "files": [
                    {"path": "input.py", "content": body["model"][-1] + "x"*35000 + "Z"}]}
            else:
                answer = READ
            return {"choices": [{"message": {"content": json.dumps(answer)}}]}
        with patch.object(OpenRouter, "request", side_effect=api):
            x = self.wait(self.action(run)["id"])["execution"]
        self.assertEqual(x["state"], "preview")
        self.assertEqual(len(requests), 3)
        for payload in requests:
            self.assertEqual({c["id"] for c in payload["candidates"]}, {"P1", "P2", "P3"})
            self.assertTrue(all(c["excerpt"] and c["paths"] == ["input.py"] for c in payload["candidates"]))
            for private in ["LOCAL_", "vote/", str(self.root), "READ_ONLY", "agentGroups"]:
                self.assertNotIn(private, str(payload))
        self.assertTrue(x["final"]["excerpt"])
        self.assertIn("b" + "x"*35000 + "Z", x["diff"])

    def test_final_split_can_be_declined_without_mutating_the_original_authorization(self):
        run = self.vote()
        view, _ = self.contest(run, {"vote/a": "P1", "vote/b": "P2", "vote/c": "reject"})
        self.assertEqual(view["state"], "split")
        denied = self.action(run, "resolve", choice="reject", reason="需补充测试")["execution"]
        self.assertEqual(denied["state"], "declined")
        self.assertEqual(denied["outcome"], "direct")
        self.assertNotIn("previewId", denied)
        self.assertEqual(denied["final"]["rows"], view["final"]["rows"])

    def test_no_test_passing_report_does_not_reach_final(self):
        self.sandbox.run.return_value = {"passed": False, "log": "LOCAL_LOG"}
        plan = self.plan | {"editable": [], "steps": 2}
        view, _ = self.execute(self.vote(agent=plan), READ, {"action": "finish", "summary": "报告"})
        self.assertEqual(view["state"], "failed")
        self.assertNotIn("final", view)

    def test_cancelling_during_final_vote_cannot_create_preview(self):
        entered, unblock = threading.Event(), threading.Event()
        run = self.vote()
        def adopt(*args):
            entered.set()
            unblock.wait(3)
            return {"choice": "P1"}
        with patch.object(OpenRouter, "chat", side_effect=lambda m, s, d: WRITE if d["contents"] else READ), \
                patch.object(OpenRouter, "adopt", side_effect=adopt):
            self.action(run)
            self.assertTrue(entered.wait(2))
            self.app.get(run["id"]).cancel()
            unblock.set()
            view = self.wait(run["id"])["execution"]
        self.assertEqual(view["state"], "cancelled")
        self.assertNotIn("previewId", view)
        self.assertEqual((self.folder / "input.py").read_text(), "value = 1\n")

    @unittest.skipUnless(os.getenv("SEIREI_DOCKER_TESTS") == "1", "requires Docker")
    def test_demo_end_to_end_over_http_in_temporary_project(self):
        shutil.copytree(EXAMPLE, self.root, dirs_exist_ok=True)
        app = Workbench(self.root, Docker(), allow_demo=True)
        server = make_server(app, 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        def request(path, data=None):
            conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
            try:
                conn.request("POST" if data else "GET", "/api/" + path, json.dumps(data) if data else None,
                             {"Content-Type": "application/json", "X-Seirei": "1"})
                res = conn.getresponse()
                body = json.loads(res.read())
                self.assertIn(res.status, (200, 202), body)
                return body
            finally:
                conn.close()
        def done(view):
            end = time.monotonic()+50
            while view["state"] in ACTIVE:
                self.assertLess(time.monotonic(), end)
                time.sleep(.2)
                view = request("runs/" + view["id"])
            return view
        config = request("config")
        self.assertIn("src", config["folders"])
        self.assertTrue(config["folderAccess"])
        before = (self.root / "slug.py").read_bytes()
        ballot = done(request("runs", {"kind": "decision", "agent": {}, "demo": True}))
        self.assertEqual(ballot["execution"]["state"], "approved")
        data = {"id": ballot["id"], "confirm": True}
        result = done(request("agent", data | {"action": "start"}))["execution"]
        self.assertEqual(result["state"], "preview", result)
        self.assertEqual(result["winner"], "demo/opal")
        self.assertEqual(len(result["final"]["rows"]), 3)
        self.assertEqual(sum(m["state"] == "eligible" for m in result["members"]), 2)
        self.assertEqual(len(result["tests"]), 3)
        self.assertEqual((self.root / "slug.py").read_bytes(), before)
        applied = request("agent", data | {"action": "apply", "previewId": result["previewId"]})
        self.assertEqual(applied["execution"]["state"], "applied")
        self.assertNotEqual((self.root / "slug.py").read_bytes(), before)
