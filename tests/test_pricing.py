import json
import tempfile
import time
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch

from seirei.demo import OPTIONS
from seirei.engine import ACTIVE, Workbench
from seirei.pricing import arena_scores, model_estimate, quote
from seirei.router import OpenRouter


NOW = datetime(2026, 12, 12, 23, 30, tzinfo=timezone.utc)
MOTION = {"kind": "decision", "presidentMode": True, "prompt": "是否通过本方案？", "topK": 2, "maxTokens": 512}


def model(name, prompt="0", completion="0", **extra):
    return {"id": "test/" + name, "pricing": {"prompt": prompt, "completion": completion}, **extra}


def submit(data, estimate):
    return data | {"quoteId": estimate["quoteId"], "models": [r["model"] for r in estimate["items"]]}


class PriceTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.sandbox = Mock(image="stub")
        self.sandbox.check.return_value = "local"
        self.sandbox.run.return_value = {"passed": True, "log": ""}
        self.app = Workbench(self.root, self.sandbox)
        self.models = [model("free"), model("b", "0.000001"), model("a", "0", "0.000001")]
        self.code = OPTIONS | {"demo": False, "voting": False, "models": [], "topK": 2, "maxTokens": 2048,
                               "files": ["main.py"], "editable": ["main.py"], "support": ["local.txt"]}
        (self.root / "main.py").write_text("x=1")
        (self.root / "local.txt").write_text("local-only"*2000)

    def complete(self, data):
        job = self.app.get(self.app.start(data)["id"])
        deadline = time.monotonic() + 5
        while job.view(short=True)["state"] in ACTIVE:
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.01)
        return job

    def test_prompt_output_and_fixed_prices(self):
        m = model("fees", ".00002", ".000001")
        m["pricing"]["request"] = "0.02"
        cost, item = model_estimate(m, 200, 300, NOW)
        self.assertEqual(cost, Decimal(".0243"))
        self.assertEqual(Decimal(item["input"]), Decimal(".004"))
        self.assertEqual(Decimal(item["output"]), Decimal(".0003"))

    def test_rate_threshold_and_midnight_window(self):
        m = model("tier", "0.000001")
        m["pricing"]["overrides"] = [
            {"min_prompt_tokens": 500, "prompt": "0.000002"},
            {"utc_start": 2300, "utc_end": 100, "utc_days": ["saturday"], "completion": "0.000003"},
            {"unknown_condition": 1, "completion": "10"},
        ]
        self.assertEqual(model_estimate(m, 500, 1, NOW)[0], Decimal("0.000503"))
        self.assertEqual(model_estimate(m, 501, 1, NOW)[0], Decimal("0.001005"))

    def test_free_and_paid_order_and_dedup(self):
        rows = self.models + [model("free"), model("z-free")]
        self.enterContext(patch.dict(arena_scores(), {r["id"]: 1300 for r in rows}))
        data = MOTION | {"paidOnly": False}
        result = quote(rows, data, {}, NOW)
        self.assertEqual([r["model"] for r in result["items"]], ["test/free", "test/z-free"])
        self.assertEqual(Decimal(result["total"]), 0)
        paid = quote(rows, data | {"paidOnly": True}, {}, NOW)
        self.assertEqual([r["model"] for r in paid["items"]], ["test/b", "test/a"])
        self.assertEqual(Decimal(paid["total"]), (paid["inputTokens"]+512)*Decimal(".000001"))
        short = quote(rows, data | {"paidOnly": True, "maxTokens": 8}, {}, NOW)
        self.assertEqual(short["items"][0]["model"], "test/a")

    def test_exclude_unknown_or_incompatible_entries(self):
        rows = [
            model("negative", "-1"), model("missing", None), model("invalid", "NaN"),
            model("batch", endpoints=["/api/v1/batches"]), model("short", context_length=10),
            model("tool", supported_parameters=["tools"]),
            model("music", architecture={"output_modalities":["text","audio"]}),
            model("small", top_provider={"max_completion_tokens": 127}), model("ok"),
        ]
        data = MOTION | {"paidOnly": False}
        self.enterContext(patch.dict(arena_scores(), {r["id"]: 1300 for r in rows}))
        with self.assertRaisesRegex(ValueError, "只有 1 个"):
            quote(rows, data, {}, NOW)

    def test_top_price_additions_preserve_order_cost_and_one_request_per_model(self):
        catalog = self.models + [model("z", ".0002"), model("z", ".001")]
        self.enterContext(patch.dict(arena_scores(), {r["id"]: 1300 for r in catalog}))
        data = MOTION | {"extraModels": ["test/z", "test/free", "test/a", "test/z"]}
        with patch.object(OpenRouter, "request", return_value={"data": catalog}):
            base = self.app.estimate(MOTION)
            result = self.app.estimate(data)
        self.assertEqual(result["items"][:2], base["items"])
        self.assertEqual(result["extraCount"], 2)
        self.assertEqual(result["topK"], 2)
        self.assertEqual(result["eligible"], 4)
        extra = Decimal(".0002") * result["inputTokens"] + Decimal(".000001") * 512
        self.assertEqual(Decimal(result["extraTotal"]), extra)
        self.assertEqual(Decimal(result["total"]), Decimal(base["total"]) + extra)
        body = submit(data, result)
        self.assertEqual(body["models"], ["test/free", "test/b", "test/z", "test/a"])
        self.app.key = "test"
        with patch.object(OpenRouter, "decide", return_value={"choice": "yes"}) as vote:
            for change in ({"extraModels": []}, {"extraModels": ["test/z", "test/a"]},
                           {"models": body["models"][:2]}, {"extraModels": ["test/a", "test/z"]}):
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, "重新估价"):
                    self.app.start(body | change)
            vote.assert_not_called()
            job = self.complete(body)
        self.assertCountEqual([c.args[0] for c in vote.call_args_list], body["models"])
        self.assertEqual(job.task["extraModels"], ["test/z", "test/free", "test/a"])
        self.assertEqual(job.view(short=True)["count"], 4)

    def test_code_performance_additions_allow_unranked_but_do_not_change_automatic_ranking(self):
        names = list(arena_scores())[:3]
        rows = self.models + [model("rated", ".01", id=name) for name in names]
        data = self.code | {"topKMode": "performance", "extraModels": [names[0], "test/free", names[2]]}
        with patch.object(OpenRouter, "request", return_value={"data": rows}):
            result = self.app.estimate(data)
            with self.assertRaisesRegex(ValueError, "Arena.*只有 3 个"):
                self.app.estimate(data | {"topK": 4})
        self.assertEqual(result["eligible"], 3)
        self.assertEqual([r["model"] for r in result["items"]], [*names[:2], "test/free", names[2]])
        self.assertNotIn("arenaScore", result["items"][2])
        self.assertEqual(result["items"][3]["arenaScore"], arena_scores()[names[2]])
        self.assertEqual(result["extraCount"], 2)

    def test_additions_must_meet_filters_and_have_valid_prices(self):
        for invalid in ("test/free", None, [""], [3], [{}], ["demo/opal"]):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "追加模型"):
                self.app.estimate(MOTION | {"extraModels": invalid})
        rows = self.models + [model("short", context_length=1), model("bad", "-1")]
        self.enterContext(patch.dict(arena_scores(), {r["id"]: 1300 for r in rows}))
        with patch.object(OpenRouter, "request", return_value={"data": rows}):
            for name in ("test/missing", "test/short", "test/bad"):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                    self.app.estimate(MOTION | {"extraModels": [name]})
            with self.assertRaisesRegex(ValueError, "test/free.*仅付费"):
                self.app.estimate(MOTION | {"extraModels": ["test/free"], "paidOnly": True})
            with self.assertRaisesRegex(ValueError, "启用 Top K"):
                self.app.prepare({"models": ["test/a"], "extraModels": ["test/b"]})
        self.assertFalse(self.app.runs)

    def test_additions_cross_six_models_and_bind_same_roster_to_k(self):
        rows = [model(str(i)) for i in range(7)]
        data = self.code | {"topK": 3, "extraModels": [r["id"] for r in rows[3:]]}
        with patch.object(OpenRouter, "request", return_value={"data": rows}):
            result = self.app.estimate(data)
            changed = self.app.estimate(data | {"topK": 4})
        self.assertEqual(result["items"], changed["items"])
        self.assertNotEqual(result["quoteId"], changed["quoteId"])
        self.app.key = "test"
        response = {"files": [{"path": "main.py", "content": "x=2"}]}
        with patch.object(OpenRouter, "generate", return_value=response) as generate:
            job = self.complete(submit(data, result))
        self.assertEqual(generate.call_count, 7)
        self.assertEqual(job.info["state"], "ready")
        self.assertFalse(job.info["ballots"])
        focused = job.view(focus="test/6")["rows"]
        self.assertIn("diff", focused[6])
        self.assertNotIn("diff", focused[0])

    def test_astra_reference_changes_ranking_but_not_price_or_model(self):
        astra, fable = "openai/gpt-6.3-astra", "anthropic/claude-fable-5.1"
        rows = [model("astra", ".000008", id=astra), model("fable", ".000010", id=fable),
                model("cheap", ".000001", id="anthropic/claude-fable-5.2"),
                model("unrated", id=astra + ":batch")]
        task = MOTION | {"paidOnly": False}
        result = quote(rows, task | {"topKMode": "performance"}, {}, NOW)
        first, second = result["items"]
        self.assertEqual((first["model"], second["model"]), (astra, fable))
        self.assertEqual(first["scoreReference"], fable)
        self.assertEqual(first["arenaScore"], second["arenaScore"])
        self.assertEqual(Decimal(first["input"]), result["inputTokens"] * Decimal(".000008"))
        cheap = quote(rows, task | {"topK": 1, "extraModels": [astra]}, {}, NOW)
        self.assertEqual([r["model"] for r in cheap["items"]], ["anthropic/claude-fable-5.2", astra])
        self.assertEqual(quote(rows[:1], task | {"topK": 1}, {}, NOW)["items"][0]["model"], astra)

    def test_performance_uses_exact_arena_ratings_then_cost_and_id(self):
        high, tied1, tied2 = "google/gemini-4-carbon", "meta/muse-spark-1.3", "xiaomi/mimo-v2.6-pro"
        self.assertEqual(len(arena_scores()), 125)
        rows = [model("unknown"), model("alias", id=high + ":free"),
                model("first", ".000009", id=tied1), model("second", ".000001", id=tied2),
                model("top", ".00002", id=high), model("duplicate", id=high)]
        data = MOTION | {"topKMode": "performance", "paidOnly": False}
        result = quote(rows, data, {}, NOW)
        self.assertEqual(result["eligible"], 3)
        self.assertEqual(result["topKMode"], "performance")
        self.assertEqual([(i["model"], i["arenaScore"]) for i in result["items"]],
                         [(high, 1538.9), (tied2, 1492.9)])
        self.assertEqual(Decimal(result["total"]), result["inputTokens"] * Decimal(".000021"))
        rows[2]["pricing"]["prompt"] = ".000001"
        self.assertEqual(quote(rows, data, {}, NOW)["items"][1]["model"], tied1)
        with self.assertRaisesRegex(ValueError, "Arena.*只有 3 个"):
            quote(rows, data | {"topK": 4}, {}, NOW)

    def test_performance_filters_before_selecting_and_never_fills_with_unknowns(self):
        names = list(arena_scores())[:5]
        rows = [model("no-score"), model("short", id=names[0], context_length=1),
                model("unknown-rate", "-1", id=names[1]), model("free", id=names[2]),
                model("paid", ".000002", id=names[3]), model("paid", ".000001", id=names[4])]
        with patch.object(OpenRouter, "request", return_value={"data": rows}):
            data = MOTION | {"topKMode": "performance"}
            all_models = self.app.estimate(data)
            paid = self.app.estimate(data | {"paidOnly": True})
        self.assertEqual([i["model"] for i in all_models["items"]], names[2:4])
        self.assertEqual([i["model"] for i in paid["items"]], names[3:5])
        self.assertFalse(self.app.runs)

    def test_performance_code_quote_is_bound_to_strategy_and_order(self):
        names = list(arena_scores())[:2]
        rows = [model("scored", rate, id=name) for name, rate in zip(names, [".000001", ".000002"])]
        data = self.code | {"topKMode": "performance"}
        with patch.object(OpenRouter, "request", return_value={"data": rows}):
            price = self.app.estimate(self.code)
            ranked = self.app.estimate(data)
        self.assertEqual([r["model"] for r in price["items"]], names)
        self.assertNotEqual(price["quoteId"], ranked["quoteId"])
        self.app.key = "test"
        response = {"files": [{"path": "main.py", "content": "x=2"}]}
        with patch.object(OpenRouter, "generate", return_value=response) as generate:
            body = submit(data, ranked)
            for change in ({"topKMode": "price"}, {"models": names[::-1]}, {"quoteId": price["quoteId"]}):
                with self.assertRaisesRegex(ValueError, "重新估价"):
                    self.app.start(body | change)
            generate.assert_not_called()
            job = self.complete(body)
        self.assertEqual(job.task["models"], names)
        self.assertEqual(self.app.history()[0]["topKMode"], "performance")
        self.assertEqual(generate.call_count, 2)
        self.assertFalse(job.info["ballots"])

    def test_unauthenticated_estimate_and_recheck(self):
        with patch.object(OpenRouter, "request", return_value={"data":self.models}) as request:
            result = self.app.estimate(self.code)
            self.assertLess(result["inputTokens"], 2000)
            request.assert_called_once_with("models")
        self.sandbox.check.assert_not_called()
        self.assertFalse(self.app.runs)
        self.app.key = "test"
        body = submit(self.code, result)
        for change in ({"models":["test/free"]}, {"quoteId":"fake"}, {"voting":True},
                       {"prompt":"different"}, {"maxTokens":1024}, {"paidOnly":True}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.app.start(body | change)
        (self.root / "main.py").write_text("x=2")
        with self.assertRaisesRegex(ValueError, "重新估价"):
            self.app.start(body)
        self.assertFalse(self.app.runs)

    def test_expiry_and_invalid_inputs(self):
        self.enterContext(patch.dict(arena_scores(), {r["id"]: 1300 for r in self.models}))
        for change in ({"topK":0}, {"topK":True}, {"maxTokens":0}, {"maxTokens":1.2},
                       {"demo":True}, {"allModels":True}, {"paidOnly":"false"},
                       {"topKMode": "random"}, {"topKMode": None}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.app.estimate(MOTION | change)
        with patch.object(OpenRouter, "request", return_value={"data":self.models}):
            result = self.app.estimate(MOTION)
        self.app.key = "test"
        self.app.prices._expires = 0
        with self.assertRaisesRegex(ValueError, "过期"):
            self.app.start(submit(MOTION, result))

    def test_single_round_more_than_six_and_output_cap(self):
        rows = [model(str(i), "0.000001") for i in range(10)]
        self.app.key = "test"
        code = self.code | {"topK": 8}
        with patch.object(OpenRouter, "request", return_value={"data":rows}):
            result = self.app.estimate(code)
        response = {"files": [{"path":"main.py","content":"x=2"}]}
        with patch.object(OpenRouter, "request", return_value={"choices":[
                {"message":{"content":json.dumps(response)}}]}) as call:
            job = self.complete(submit(code, result))
        self.assertEqual(job.info["state"], "ready")
        self.assertEqual(len(job.rows), 8)
        self.assertEqual(call.call_count, 8)
        self.assertFalse(job.info["ballots"])
        self.assertEqual(job.task["estimate"]["total"], result["total"])
        for args in call.call_args_list:
            self.assertEqual(args.args[1]["max_tokens"], 2048)
            self.assertNotIn("local-only", str(args))
        self.assertEqual((self.root / "main.py").read_text(), "x=1")

    def test_single_round_decision(self):
        self.enterContext(patch.dict(arena_scores(), {r["id"]: 1300 for r in self.models}))
        with patch.object(OpenRouter, "request", return_value={"data":self.models}):
            result = self.app.estimate(MOTION)
        self.app.key = "test"
        with patch.object(OpenRouter, "decide", return_value={"choice":"yes"}) as vote:
            job = self.complete(submit(MOTION, result))
        self.assertEqual(vote.call_count, 2)
        self.assertEqual(job.info["state"], "finished")
        self.sandbox.check.assert_not_called()

    def test_proposal_reprices_the_diff_and_tests(self):
        self.enterContext(patch.dict(arena_scores(), {r["id"]: 1300 for r in self.models}))
        self.app.key = "test"
        with patch.object(OpenRouter, "request", return_value={"data": self.models}):
            estimate = self.app.estimate(self.code)
        response = {"files": [{"path": "main.py", "content": "x=2"}]}
        with patch.object(OpenRouter, "generate", return_value=response):
            run = self.complete(submit(self.code, estimate))
        decision = {k: MOTION[k] for k in ("kind", "topK", "maxTokens")}
        decision["source"] = {"id": run.id, "model": run.rows[0]["model"]}
        decision["paidOnly"] = True
        quote = self.app.estimate(decision)
        self.assertNotEqual(quote["quoteId"], estimate["quoteId"])
        self.assertNotIn("test/free", [item["model"] for item in quote["items"]])
        with patch.object(OpenRouter, "request", return_value={"choices": [
                {"message": {"content": '{"choice":"yes","reason":"ok"}'}}]}) as request:
            result = self.complete(submit(decision, quote))
        self.assertEqual(result.info["state"], "finished")
        self.assertEqual(request.call_count, 2)
        body = request.call_args.args[1]
        context = json.loads(body["messages"][1]["content"])["context"]
        self.assertIn("x=2", context["diff"])
        self.assertTrue(context["tests"][0]["passed"])
        self.assertEqual(body["max_tokens"], 512)
        self.assertEqual((self.root / "main.py").read_text(), "x=1")
