import http.client
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from seirei.demo import EXAMPLE, OPTIONS, SOLUTIONS, Demo
from seirei.engine import Run, Workbench, validate
from seirei.project import Snapshot, available, validate_path
from seirei.router import OpenRouter
from seirei.sandbox import Docker, LOG_LIMIT
from seirei.server import make_server


class FixtureSandbox:
    image = "test:local"
    timeout = 20

    def check(self):
        return "sha256:fixture"

    def run(self, digest, files, command):
        return {"passed": not ("unicode" in command and "a-z" in files["slug.py"]), "log": ""}


class ProjectTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        shutil.copytree(EXAMPLE, self.root, dirs_exist_ok=True)
        self.file = self.root / "slug.py"
        self.before = self.file.read_bytes()
        self.sandbox = FixtureSandbox()

    def snapshot(self):
        return Snapshot.take(self.root, OPTIONS["files"], OPTIONS["editable"])

    def run_task(self, provider=None, **options):
        task = OPTIONS | options
        run = Run(task, self.snapshot(), self.sandbox, self.sandbox.check(), provider or Demo())
        run.execute()
        return run

    def test_confirmation_and_manual_deployment(self):
        run = self.run_task()
        self.assertEqual(run.info["recommended"], "demo/opal")
        self.assertEqual([r["score"] for r in run.rows], [93.33, 53.33, 86.67])
        self.assertEqual(self.file.read_bytes(), self.before)
        for model, confirm in [("demo/opal", False), ("x/missing", True)]:
            with self.assertRaises(ValueError):
                run.deploy(model, confirm)
        self.assertEqual(self.file.read_bytes(), self.before)
        run.deploy("demo/amber", True)
        self.assertEqual(self.file.read_text(), SOLUTIONS["demo/amber"][1])
        with self.assertRaises(ValueError):
            run.deploy("demo/opal", True)

    def test_conflict_with_read_only_input(self):
        run = self.run_task()
        (self.root / "test_slug.py").write_text("edited locally")
        with self.assertRaisesRegex(ValueError, "发生变化"):
            run.deploy("demo/opal", True)
        self.assertEqual(self.file.read_bytes(), self.before)

    def test_new_file_changes_and_crlf(self):
        self.file.write_bytes(b"one\r\ntwo\r\n")
        snapshot = self.snapshot()
        changes = snapshot.changes([{"path": "slug.py", "content": "two\nthree\n"},
                                    {"path": "extra.py", "content": "hello"}])
        self.assertIn("/dev/null", snapshot.diff(changes))
        snapshot.deploy(changes)
        self.assertEqual(self.file.read_bytes(), b"two\r\nthree\r\n")
        self.assertEqual((self.root / "extra.py").read_bytes(), b"hello")

    def test_new_file_cannot_overwrite(self):
        snapshot = self.snapshot()
        other = self.root / "extra.py"
        other.write_text("keep")
        with self.assertRaises(ValueError):
            snapshot.deploy({"extra.py": "overwrite"})
        self.assertEqual(other.read_text(), "keep")

    def test_rollback(self):
        with patch("seirei.project.install_new", side_effect=OSError("fail second file")):
            with self.assertRaises(OSError):
                self.snapshot().deploy({"slug.py": "updated", "extra.py": "new"})
        self.assertEqual(self.file.read_bytes(), self.before)
        self.assertFalse((self.root / "extra.py").exists())
        self.assertFalse(list(self.root.glob("tmp*")))

    def test_nested_creation_rolls_back_only_new_empty_directories(self):
        (self.root / "existing").mkdir()
        with patch("seirei.project.install_new", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.snapshot().deploy({"slug.py": "updated", "existing/inner/docs/file.md": "add"})
        self.assertEqual(self.file.read_bytes(), self.before)
        self.assertTrue((self.root / "existing").is_dir())
        self.assertFalse(list((self.root / "existing").iterdir()))

    def test_auto_create_validates_the_whole_tree_without_touching_disk(self):
        snapshot = self.snapshot()
        for paths in (["New/a.md", "new/A.md"], ["a.py", "a.py/file.md"],
                      ["slug.py/nested.py"], ["test_slug.py"], ["slug.py", "SLUG.py"],
                      [f"auto/{i}.py" for i in range(39)]):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                snapshot.changes([{"path": p, "content": "test"} for p in paths])
        self.assertFalse((self.root / "auto").exists())
        self.assertIn("b/new/empty.txt", snapshot.diff({"new/empty.txt": ""}))

    def test_evaluation_can_create_from_no_inputs(self):
        app = Workbench(self.root, self.sandbox, key="test-only")
        task, snap = app.prepare({"models": ["x/code"], "prompt": "make a file",
                                  "checks": [{"name": "test", "command": "python generated/a.py"}]})
        self.assertNotIn("new", task)
        output = {"files": [{"path": "generated/a.py", "content": "print(1)"}]}
        run = Run(task, snap, self.sandbox, self.sandbox.check(), OpenRouter("test"))
        with patch.object(OpenRouter, "chat", return_value=output) as call:
            run.execute()
        self.assertTrue(call.call_args.args[2]["autoCreate"])
        self.assertNotIn("new", call.call_args.args[2])
        self.assertEqual(run.info["state"], "ready")
        self.assertFalse((self.root / "generated").exists())
        run.deploy("x/code", True)
        self.assertEqual((self.root / "generated/a.py").read_text(), "print(1)")

    def test_path_and_scope(self):
        for name in ("../a.py", "D:/x.py", "/root.py", "dir\\a.py", "a.py:b.py",
                     ".env", "dist/x.py", "nul.py", "secrets.json", "dir./x.py", "a//b.py"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_path(name)
        snapshot = self.snapshot()
        (self.root / "other.py").write_text("unselected", encoding="utf-8")
        for path in ("test_slug.py", "other.py", "../a.py"):
            with self.assertRaises(ValueError):
                snapshot.changes([{"path": path, "content": "bad"}])
        with self.assertRaises(ValueError):
            snapshot.deploy({"test_slug.py": "bad"})

    def test_hard_links(self):
        try:
            os.link(self.file, self.root / "alias.py")
        except PermissionError:
            self.skipTest("Creating hard links is restricted on this host")
        self.assertNotIn("alias.py", available(self.root))
        self.assertNotIn("alias.py", Snapshot.take_folder(self.root).files)
        with self.assertRaises(ValueError):
            self.snapshot()

    def test_invalid_configuration(self):
        for config in ({"models": []}, {"models": ["demo/opal"]*2}, {"models": ["a/x"]}):
            with self.assertRaises(ValueError):
                validate(OPTIONS | config, True)
        with self.assertRaises(ValueError):
            validate(OPTIONS, False)
        with self.assertRaises(ValueError):
            validate(OPTIONS | {"demo": False, "models": ["a/model"], "checks": []}, False)

    def test_sandbox_only_inputs(self):
        (self.root / "fixture.txt").write_text("local-fixture-contents")
        snapshot = Snapshot.take(self.root, ["slug.py"], ["slug.py"], ["fixture.txt"])
        with self.assertRaises(ValueError):
            Snapshot.take(self.root, ["slug.py"], ["slug.py"], ["slug.py"])
        with self.assertRaises(ValueError):
            snapshot.changes([{"path": "fixture.txt", "content": "replacement"}])
        client = OpenRouter("test")
        with patch.object(client, "chat", return_value={}) as chat:
            client.generate("example/model", OPTIONS, snapshot)
            payload = json.dumps(chat.call_args.args[2])
            self.assertNotIn("local-fixture-contents", payload)
            self.assertNotIn("fixture.txt", payload)
        with patch.object(self.sandbox, "run", return_value={"passed": True}) as sandbox:
            run = Run(OPTIONS, snapshot, self.sandbox, "fixture", Demo())
            run.execute()
            self.assertEqual(sandbox.call_args.args[1]["fixture.txt"], "local-fixture-contents")
        (self.root / "fixture.txt").write_text("changed")
        with self.assertRaises(ValueError):
            run.deploy("demo/opal", True)

    def test_no_votes_and_tie(self):
        class BadJudge(Demo):
            def vote(self, *args):
                return {"choice": "z"}

        run = self.run_task(BadJudge())
        self.assertTrue(all("error" in b for b in run.info["ballots"]))
        self.assertEqual([r["score"] for r in run.rows], [100, 66.67, 100])
        self.assertEqual(run.info["recommended"], "demo/opal")
        self.assertFalse(self.run_task(voting=False).info["ballots"])

    def test_isolate_provider_errors(self):
        class Failing(Demo):
            def generate(self, model, *args):
                if model == "demo/opal":
                    raise ValueError("provider failure")
                return super().generate(model, *args)

        run = self.run_task(Failing())
        self.assertEqual(run.info["recommended"], "demo/amber")
        self.assertEqual(run.rows[0]["state"], "error")
        with self.assertRaises(ValueError):
            run.deploy("demo/opal", True)

    def test_no_passing_candidates(self):
        with patch.object(self.sandbox, "run", return_value={"passed": False}):
            run = self.run_task()
        self.assertEqual(run.info["state"], "failed")
        self.assertIsNone(run.info["recommended"])
        with self.assertRaises(ValueError):
            run.deploy("demo/opal", True)

    def test_openrouter_payload_and_parse(self):
        client = OpenRouter("only-for-this-test")
        snapshot = self.snapshot()
        response = {"choices": [{"message": {"content": '```json\n{"files":[]}\n```'}}]}
        with patch.object(client, "request", return_value=response) as call:
            self.assertEqual(client.generate("example/code", OPTIONS, snapshot), {"files": []})
            endpoint, body = call.call_args.args
            self.assertEqual(endpoint, "chat/completions")
            self.assertEqual(body["model"], "example/code")
            self.assertNotIn(client.key, json.dumps(body))
            self.assertEqual(json.loads(body["messages"][1]["content"])["files"], snapshot.files)
        with patch.object(client, "request", return_value={"choices": []}):
            with self.assertRaises(ValueError):
                client.vote("example/code", OPTIONS, [])

    def test_http_live_flow_with_stubbed_chat(self):
        app = Workbench(self.root, self.sandbox, key="test-only")
        server = make_server(app, 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def request(path, data=None, status=200, headers=None):
            with closing(http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)) as connection:
                connection.request("POST" if data else "GET", "/api/" + path,
                                   json.dumps(data) if data else None,
                                   headers or {"Content-Type": "application/json", "X-Seirei": "1"})
                res = connection.getresponse()
                body = json.loads(res.read())
                self.assertEqual(res.status, status, body)
                return body

        config = request("config")
        self.assertNotIn(app.key, json.dumps(config))
        self.assertEqual(config["writeHeader"], "X-Seirei")
        request("config", headers={"Origin": "https://example.org"}, status=403)
        request("key", {"key": "changed"}, headers={"Content-Type": "application/json"}, status=403)
        self.assertEqual(app.key, "test-only")
        task = OPTIONS | {"demo": False, "models": ["a/code", "b/code"]}

        def reply(model, system, payload):
            if "candidates" in payload:
                self.assertTrue(all(c["id"] in ("A", "B") for c in payload["candidates"]))
                chosen = next(c["id"] for c in payload["candidates"] if "isalnum" in c["diff"])
                return {"choice": chosen, "reason": "test"}
            code = SOLUTIONS["demo/amber" if model == "b/code" else "demo/opal"][1]
            return {"files": [{"path": "slug.py", "content": code}]}

        with patch.object(OpenRouter, "chat", side_effect=reply):
            result = request("runs", task, 202)
            for _ in range(50):
                result = request("runs/" + result["id"])
                if result["state"] not in ("running", "voting"):
                    break
                time.sleep(.01)
        self.assertEqual(result["recommended"], "b/code")
        deploy = {"id": result["id"], "model": "b/code"}
        request("deploy", deploy, 400)
        self.assertEqual(self.file.read_bytes(), self.before)
        self.assertEqual(request("deploy", deploy | {"confirm": True})["state"], "deployed")
        self.assertIn("isalnum", self.file.read_text())


@unittest.skipUnless(os.getenv("SEIREI_DOCKER_TESTS") == "1", "set SEIREI_DOCKER_TESTS=1")
class ContainerTest(unittest.TestCase):
    def setUp(self):
        self.docker = Docker()
        self.digest = self.docker.check()

    def test_isolation(self):
        files = {"src/示例.py": "print(123)"}
        command = ('test "$(id -u)" = 65534 && test ! -e /var/run/docker.sock && '
                   'test ! -e /sys/class/net/eth0 && test -z "$OPENROUTER_API_KEY" && '
                   'touch marker && python src/示例.py')
        first = self.docker.run(self.digest, files, command)
        self.assertTrue(first["passed"], first)
        self.assertIn("123", first["log"])
        self.assertTrue(self.docker.run(self.digest, files, "test ! -f marker")["passed"])

    def test_timeout_and_log_limit(self):
        self.docker.timeout = 2
        result = self.docker.run(self.digest, {}, "sleep 30")
        self.assertFalse(result["passed"])
        self.assertIsNone(result["exit"])
        self.docker.timeout = 20
        output = self.docker.run(self.digest, {}, "python -c 'print(1_000_000 * chr(120))'")
        self.assertTrue(output["passed"])
        self.assertLess(len(output["log"]), LOG_LIMIT+100)
        self.assertIn("12 KiB", output["log"])

    def test_sandbox_to_deployment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            shutil.copytree(EXAMPLE, root, dirs_exist_ok=True)
            snapshot = Snapshot.take(root, OPTIONS["files"], OPTIONS["editable"])
            run = Run(OPTIONS, snapshot, self.docker, self.digest, Demo())
            run.execute()
            self.assertEqual([r["passed"] for r in run.rows], [3, 2, 3])
            self.assertEqual((root / "slug.py").read_bytes(), (EXAMPLE / "slug.py").read_bytes())
            run.deploy(run.info["recommended"], True)
            self.assertEqual((root / "slug.py").read_text(), SOLUTIONS["demo/opal"][1])


if __name__ == "__main__":
    unittest.main()
