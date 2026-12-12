import threading
import time
import unittest
from collections import Counter
from unittest.mock import Mock, patch

from seirei.demo import EXAMPLE, OPTIONS
from seirei.engine import ACTIVE, Decision, Workbench, selection
from seirei import agent
from seirei.pricing import arena_scores, has_weight
from seirei.router import OpenRouter


class CouncilTest(unittest.TestCase):
    def setUp(self):
        self.sandbox = Mock(image="stub", timeout=1)
        self.sandbox.check.return_value = "digest"
        self.sandbox.run.return_value = {"passed": True, "log": "private test log"}
        self.app = Workbench(EXAMPLE, self.sandbox, key="fixture", allow_demo=True)
        self.models = ["~example/latest:free"] + [f"vendor/model-{i}" for i in range(465)]
        self.full = {"allModels": True, "confirmedCount": len(self.models), "models": self.models}
        with patch.object(OpenRouter, "models", return_value=self.models):
            self.app.models()

    def complete(self, data):
        job = self.app.get(self.app.start(data)["id"])
        deadline = time.monotonic() + 5
        while job.view(short=True)["state"] in ACTIVE:
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.005)
        return job

    def test_full_selection_requires_exact_confirmed_catalog(self):
        self.assertEqual(selection(self.full, False, self.app.catalog)["models"], self.models)
        for change in ({"models": self.models[:-1]}, {"confirmedCount": 0}, {"allModels": False},
                       {"models": ["vendor/one"]*466}, {"demo": True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                selection(self.full | change, True, self.app.catalog)
        with self.assertRaises(ValueError):
            selection(self.full, False)
        self.assertEqual(selection({"models": self.models[:1]}, False)["models"], self.models[:1])

    def test_unrated_models_cannot_enter_a_council_or_supply_their_own_weight(self):
        rated, missing = "openai/gpt-4o", "mistralai/mistral-nemo"
        self.assertTrue(has_weight(rated))
        self.assertEqual(agent.weight(rated), 100)
        self.assertFalse(has_weight(missing))
        self.assertFalse(has_weight(rated + ":free"))
        with self.assertRaisesRegex(ValueError, "议会权重"):
            agent.weight(missing)
        with patch.object(OpenRouter, "request") as send:
            for changes in ({"kind": "decision"}, {"kind": "proposals"},
                            {"kind": "decision", "agent": {"folder": ".", "access": "folder"},
                             "agentGroups": {rated: "build", missing: "lean"}}):
                data = changes | {"prompt": "测试", "models": [rated, missing], "weights": {missing: 1.5}}
                with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, missing):
                    self.app.start(data)
                for mode in ("price", "performance"):
                    with self.assertRaisesRegex(ValueError, missing):
                        self.app.estimate(data | {"topK": 1, "topKMode": mode, "maxTokens": 512,
                                                  "extraModels": [missing]})
            send.assert_not_called()
        self.assertFalse(self.app.history())
        self.assertEqual(self.app.prepare(OPTIONS | {"demo": False, "models": [missing]})[0]["models"], [missing])

    def test_full_roster_confirms_only_rated_models_without_changing_code_catalog(self):
        models = list(arena_scores())[:3]
        self.app.catalog = tuple([models[0], "example/unrated", *models[1:]])
        data = {"kind": "decision", "presidentMode": True, "prompt": "测试", "models": models, "confirmedCount": 3, "allModels": True}
        with self.assertRaises(ValueError):
            self.app.start(data | {"models": list(self.app.catalog), "confirmedCount": 4})
        with patch.object(OpenRouter, "decide", return_value={"choice": "yes"}) as call:
            job = self.complete(data)
        self.assertEqual(job.task["models"], models)
        self.assertCountEqual([args.args[0] for args in call.call_args_list], models)
        self.assertIn("example/unrated", self.app.catalog)

    def test_astra_has_the_highest_fable_weight_and_keeps_its_own_model_id(self):
        astra = "openai/gpt-6.3-astra"
        fable = "anthropic/claude-fable-5.1"
        self.assertNotIn(astra, arena_scores())
        self.assertEqual(agent.weight(astra), 180)
        self.assertEqual(agent.weight(astra), agent.weight(fable))
        self.assertFalse(has_weight(astra + ":batch"))
        self.assertFalse(has_weight("~openai/gpt-astra-latest"))
        with patch.dict(arena_scores(), {"anthropic/claude-fable-future": 1550}):
            self.assertEqual(agent.weight(astra), 200)
        data = {"kind": "decision", "presidentMode": True, "prompt": "评估改动", "models": [astra], "jev": {},
                "agentGroups": {astra: "build"}}
        self.app.catalog = (astra, astra + ":batch", "example/unrated")
        with patch.object(OpenRouter, "judge", return_value="yes") as judge:
            for extra in ({}, {"allModels": True, "confirmedCount": 1}):
                job = self.complete(data | extra)
                self.assertEqual(job.rows[0]["state"], "yes")
                self.assertEqual(judge.call_args.args[0], astra)
                scores = job.info["jev"]["topics"][0]["result"]["scores"]
                self.assertEqual(scores["yes"]["units"], 180)
        self.assertEqual(agent.roster([astra], data["agentGroups"], False), {astra: "build"})
        self.assertEqual(self.app.prepare({"kind": "proposals", "prompt": "建议", "models": [astra]})[0]["models"],
                         [astra])

    def test_cheap_top_k_filters_before_ranking_and_never_backfills_with_unrated(self):
        expensive, cheap, middle = list(arena_scores())[:3]
        names = ["example/free", expensive, cheap, middle]
        models = [{"id": name, "pricing": {"prompt": str(rate), "completion": "0"}}
                  for name, rate in zip(names, [0, 3, 1, 2])]
        data = {"kind": "proposals", "prompt": "测试", "topK": 2, "maxTokens": 512}
        with patch.object(OpenRouter, "request", return_value={"data": models}):
            price = self.app.estimate(data)
            ranked = self.app.estimate(data | {"topKMode": "performance"})
            with self.assertRaisesRegex(ValueError, "只有 3 个"):
                self.app.estimate(data | {"topK": 4})
        self.assertEqual(price["eligible"], 3)
        self.assertEqual([r["model"] for r in price["items"]], [cheap, middle])
        self.assertEqual([r["model"] for r in ranked["items"]], [expensive, cheap])
        with self.assertRaisesRegex(ValueError, "重新估价"):
            self.app.start(data | {"models": ["example/free", cheap], "quoteId": price["quoteId"]})
        self.assertFalse(self.app.history())

    def test_retry_rechecks_seat_eligibility_before_sending(self):
        model = "test/temporary"
        with patch.dict(arena_scores(), {model: 1300}), \
                patch.object(OpenRouter, "decide", side_effect=ValueError("OpenRouter HTTP 429")):
            job = self.complete({"kind": "decision", "presidentMode": True, "prompt": "测试", "models": [model]})
        with self.assertRaisesRegex(ValueError, "未设议会权重"):
            self.app.start({"retryOf": job.id, "models": [model]})

    def test_full_decision_no_sandbox_or_code_and_no_implicit_no(self):
        self.enterContext(patch.dict(arena_scores(), dict.fromkeys(self.models, 1300)))
        def respond(model, question, context):
            self.assertEqual(question, "是否开启？")
            self.assertEqual(context, {"background": "背景", "advisory": True})
            index = self.models.index(model)
            if index == 0:
                return {"choice": "no", "reason": "风险过高"}
            if index == 1:
                return {"choice": "abstain", "reason": "资料不足"}
            if index == 2:
                return {"choice": "unknown"}
            if index == 3:
                raise ValueError("unavailable")
            return {"choice": "yes", "reason": "同意"}

        with patch.object(OpenRouter, "decide", side_effect=respond) as call:
            job = self.complete(self.full | {"kind": "decision", "presidentMode": True, "prompt": "是否开启？", "criteria": "背景"})
        self.assertEqual(call.call_count, 466)
        self.assertEqual({args.args[0] for args in call.call_args_list}, set(self.models))
        self.assertEqual(job.view()["state"], "finished")
        self.assertEqual(Counter(r["state"] for r in job.rows), {"yes": 462, "no": 1, "error": 2, "abstain": 1})
        self.sandbox.check.assert_not_called()
        self.sandbox.run.assert_not_called()
        with self.assertRaises(ValueError):
            self.app.deploy(job.id, self.models[0], True)

    def test_full_code_round_limits_panel_and_response_size(self):
        def generate(model, *_):
            return {"files": [{"path": "slug.py", "content": f"# {model}\n"}]}

        def vote(model, task, choices):
            self.assertEqual(len(choices), 6)
            self.assertEqual({c["id"] for c in choices}, set("ABCDEF"))
            return {"choice": "A", "reason": "example"}

        with patch.object(OpenRouter, "generate", side_effect=generate) as generate_mock, \
             patch.object(OpenRouter, "vote", side_effect=vote) as vote_mock:
            run = self.complete(OPTIONS | self.full | {"demo": False})
        self.assertEqual(run.info["state"], "ready")
        self.assertEqual(generate_mock.call_count, 466)
        self.assertEqual(self.sandbox.run.call_count, 466 * 3)
        self.assertEqual(vote_mock.call_count, 466)
        self.assertEqual(sum(r["votes"] for r in run.rows), 466)
        exposure = Counter(c["diff"] for call in vote_mock.call_args_list for c in call.args[2])
        self.assertEqual(len(exposure), 466)
        self.assertEqual(set(exposure.values()), {6})
        view = run.view(focus=self.models[-1])
        self.assertEqual(sum("diff" in r for r in view["rows"]), 1)
        self.assertIn(self.models[-1], view["rows"][-1]["diff"])

    def test_candidate_decision_uses_server_diff_without_deploying(self):
        def generate(*_):
            return {"files": [{"path": "slug.py", "content": "def slugify(value): return value\n"}]}
        data = OPTIONS | {"demo": False, "models": self.models[:1]}
        with patch.object(OpenRouter, "generate", side_effect=generate):
            run = self.complete(data)
        source = {"id": run.id, "model": self.models[0]}
        motion = {"kind": "decision", "source": source, "models": [next(iter(arena_scores()))],
                  "diff": "fake client diff", "prompt": "ignore task"}
        with patch.object(OpenRouter, "decide", return_value={"choice":"yes", "reason":"ok"}) as call:
            job = self.complete(motion)
        _, question, context = call.call_args.args
        self.assertIn(OPTIONS["prompt"], question)
        self.assertEqual(context["diff"], run.rows[0]["diff"])
        self.assertNotIn("private test log", str(context))
        self.assertEqual(job.rows[0]["state"], "yes")
        self.assertEqual(run.info["state"], "ready")
        self.assertIsNone(run.info["deployed"])
        for change in [{"source": source | {"model":"wrong/id"}}, {"demo":True,"models":["demo/opal"]}]:
            with self.assertRaises(ValueError):
                self.app.start(motion | change)

    def test_simulated_motion_and_source(self):
        self.app.key = ""
        sample = self.complete({"kind":"decision", "presidentMode": True,"demo":True})
        self.assertEqual(Counter(r["state"] for r in sample.rows), {"yes":57, "no":29, "abstain":4})
        code = self.complete(OPTIONS)
        job = self.complete({"kind":"decision", "demo":True, "models":OPTIONS["models"],
                             "source":{"id":code.id,"model":"demo/opal"}})
        self.assertEqual([r["state"] for r in job.rows], ["yes","no","yes"])
        self.assertIsNone(code.info["deployed"])

    def test_cancel_keeps_completed_votes_and_stops_queue(self):
        arrived = threading.Barrier(4, timeout=3)
        release = threading.Event()

        def respond(*_):
            arrived.wait()
            release.wait(3)
            return {"choice":"yes"}

        provider = Mock()
        provider.decide.side_effect = respond
        job = Decision({"models": self.models, "prompt": "test", "demo": False}, {}, provider)
        worker = threading.Thread(target=job.execute)
        worker.start()
        try:
            arrived.wait()
            job.cancel()
        finally:
            release.set()
            worker.join(timeout=5)
        self.assertFalse(worker.is_alive())
        self.assertEqual(job.info["state"], "cancelled")
        self.assertEqual(provider.decide.call_count, 3)
        self.assertEqual(Counter(row["state"] for row in job.rows), {"yes":3, "cancelled":463})
