import json
import time
import unittest
from unittest.mock import Mock, patch

from seirei.demo import EXAMPLE, OPTIONS, SEATS
from seirei.engine import ACTIVE, Workbench
from seirei.pricing import arena_scores
from seirei.router import OpenRouter


DRAFT = {"kind": "proposals", "prompt": "怎样减少发布事故？", "criteria": "避免停机",
         "models": ["test/author", "test/peer"]}
ANSWER = {"title": "分阶段验证", "content": "先进行小范围测试。\n再逐步开放。"}
VOTE = {"choice": "yes", "reason": "有助于控制影响范围。"}


def ballot(job, kind="proposal", model="test/author"):
    return {"kind": "decision", "models": ["test/peer"],
            "source": {"type": kind, "id": job.id, "model": model}}


def confirm(data, price):
    return data | {"models": [r["model"] for r in price["items"]], "quoteId": price["quoteId"]}


class ProposalTest(unittest.TestCase):
    def setUp(self):
        fixtures = ["test/" + name for name in ("author", "peer", "third", "other", "a", "b", "c", "d")]
        fixtures.extend(f"test/model{i}" for i in range(12))
        self.enterContext(patch.dict(arena_scores(), dict.fromkeys(fixtures, 1300)))
        self.docker = Mock(image="test")
        self.docker.check.return_value = "image"
        self.docker.run.return_value = {"passed": True, "log": "PRIVATE_TEST_OUTPUT"}
        self.app = Workbench(EXAMPLE, self.docker, key="stub", allow_demo=True)

    def complete(self, data):
        job = self.app.get(self.app.start(data)["id"])
        end = time.monotonic() + 5
        while job.view(short=True)["state"] in ACTIVE:
            self.assertLess(time.monotonic(), end)
            time.sleep(.005)
        return job

    def test_generation_and_decision_are_separate_and_use_the_original(self):
        def propose(model, _task):
            return ANSWER if model == "test/author" else {"title": "missing body"}
        with patch.object(OpenRouter, "propose", side_effect=propose) as write, \
             patch.object(OpenRouter, "decide", return_value=VOTE) as decide:
            generated = self.complete(DRAFT)
            self.assertEqual(write.call_count, 2)
            decide.assert_not_called()
            self.assertEqual(generated.info["state"], "collected")
            self.assertEqual([r["state"] for r in generated.rows], ["proposed", "error"])
            vote = ballot(generated) | {"prompt": "fake", "statement": {"content": "fake"}, "criteria": "可实施"}
            result = self.complete(vote)
            self.assertEqual(result.rows[0]["state"], "yes")
            _, question, context = decide.call_args.args
            self.assertIn(ANSWER["title"], question)
            self.assertEqual(context["statement"], ANSWER | {"topic": DRAFT["prompt"], "background": DRAFT["criteria"]})
            self.assertEqual(context["criteria"], "可实施")
            self.assertNotIn("test/author", str(context))
            self.assertNotIn("fake", str(context))
            self.assertEqual(result.task["statement"], context["statement"])
            self.assertEqual(result.task["source"], vote["source"])
            self.assertEqual(self.app.history()[-1]["kind"], "proposals")
        self.docker.check.assert_not_called()
        for job in [generated, result]:
            with self.assertRaises(ValueError):
                self.app.deploy(job.id, job.rows[0]["model"], True)

    def test_missing_wrong_and_unfinished_source(self):
        with patch.object(OpenRouter, "propose", return_value=ANSWER):
            original = self.complete(DRAFT)
        vote = ballot(original)
        for data in (ballot(original, "speech"), ballot(original, model="test/missing"),
                     vote | {"demo": True}, vote | {"models": ["test/author"]},
                     vote | {"excludeAuthor": 1}, vote | {"source": {"type": "proposal"}}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.app.start(data)
        with patch.object(OpenRouter, "decide", return_value=VOTE):
            self.assertEqual(self.complete(vote | {"excludeAuthor": False, "models": ["test/author"]}).rows[0]["state"], "yes")
        with patch.dict(original.info, {"state": "running"}), self.assertRaises(ValueError):
            self.app.prepare(vote)

    def test_speech_and_empty_abstention(self):
        with patch.object(OpenRouter, "decide", return_value=VOTE):
            first = self.complete(DRAFT | {"kind": "decision", "presidentMode": True})
        with patch.object(OpenRouter, "decide", return_value={"choice": "abstain"}):
            second = self.complete(ballot(first, "speech"))
        self.assertEqual(second.task["statement"]["content"], VOTE["reason"])
        self.assertEqual(second.rows[0]["state"], "abstain")
        with self.assertRaisesRegex(ValueError, "没有可供表决"):
            self.app.start(ballot(second, "speech", "test/peer") | {"models": ["test/other"]})

    def test_summary_and_review_omit_code_and_logs(self):
        code = {"summary": "合并连续的分隔符", "files": [{"path": "slug.py", "content": "# PRIVATE_CODE"}]}
        with patch.object(OpenRouter, "generate", return_value=code), \
             patch.object(OpenRouter, "vote", return_value={"choice": "A", "reason": "逻辑简单"}):
            original = self.complete(OPTIONS | {"demo": False, "models": DRAFT["models"]})
        before = original.view()
        for kind, content in [("summary", code["summary"]), ("ballot", "逻辑简单")]:
            with patch.object(OpenRouter, "decide", return_value=VOTE) as judge:
                result = self.complete(ballot(original, kind))
                self.assertEqual(result.task["statement"]["content"], content)
                self.assertNotIn("PRIVATE_", str(judge.call_args))
                self.assertNotIn("diff", judge.call_args.args[2])
        self.assertEqual(before, original.view())

    def test_full_catalog_removes_only_the_author_and_limits_view(self):
        models = [f"test/model{i}" for i in range(12)]
        self.app.catalog = tuple(models)
        with patch.object(OpenRouter, "propose", return_value=ANSWER):
            run = self.complete(DRAFT | {"allModels": True, "models": models, "confirmedCount": len(models)})
        view = run.view(focus=models[2])
        self.assertEqual([r["model"] for r in view["rows"] if "content" in r], models[2:3])
        self.assertTrue(all(r["title"] == ANSWER["title"] for r in view["rows"]))
        data = ballot(run, model=models[0]) | {"allModels": True, "models": models[1:], "confirmedCount": 11}
        with patch.object(OpenRouter, "decide", return_value=VOTE) as judge:
            self.complete(data)
            self.assertEqual({c.args[0] for c in judge.call_args_list}, set(models[1:]))

    def test_independent_quotes_and_top_k_recusal(self):
        models = [{"id": "test/" + x, "pricing": {"prompt": "0.000001", "completion": "0.000001"}}
                  for x in ("author", "peer", "third")]
        data = DRAFT | {"topK": 2, "maxTokens": 1024}
        with patch.object(OpenRouter, "request", return_value={"data": models}):
            estimate = self.app.estimate(data)
        with patch.object(OpenRouter, "request", return_value={"choices": [
                {"message": {"content": json.dumps(ANSWER)}}]}) as call:
            run = self.complete(confirm(data, estimate))
            self.assertEqual(call.call_count, 2)
            body = call.call_args.args[1]
            self.assertEqual(body["max_tokens"], 1024)
            self.assertEqual(json.loads(body["messages"][1]["content"])["topic"], DRAFT["prompt"])
        choice = ballot(run) | {"topK": 2, "maxTokens": 512}
        price = self.app.estimate(choice)
        self.assertNotEqual(estimate["quoteId"], price["quoteId"])
        self.assertEqual([r["model"] for r in price["items"]], ["test/peer", "test/third"])
        with self.assertRaisesRegex(ValueError, "重新估价"):
            self.app.start(confirm(choice, estimate))
        with patch.object(OpenRouter, "decide", return_value=VOTE) as judge:
            self.complete(confirm(choice, price))
            self.assertEqual(judge.call_count, 2)

    def test_top_k_extra_author_can_propose_and_recuse_from_the_next_vote(self):
        models = [{"id": "test/" + x, "pricing": {"prompt": "0", "completion": "0"}}
                  for x in ("a", "b", "c", "d")]
        data = DRAFT | {"topK": 2, "maxTokens": 1024, "extraModels": ["test/d", "test/c"]}
        with patch.object(OpenRouter, "request", return_value={"data": models}):
            estimate = self.app.estimate(data)
        with patch.object(OpenRouter, "propose", return_value=ANSWER) as propose:
            run = self.complete(confirm(data, estimate))
        self.assertEqual(propose.call_count, 4)
        choice = ballot(run, model="test/d") | {"topK": 2, "maxTokens": 512, "extraModels": ["test/c"]}
        with self.assertRaisesRegex(ValueError, "回避"):
            self.app.estimate(choice | {"extraModels": ["test/d"]})
        vote = self.app.estimate(choice)
        self.assertEqual([r["model"] for r in vote["items"]], ["test/a", "test/b", "test/c"])
        all_four = self.app.estimate(choice | {"extraModels": data["extraModels"], "excludeAuthor": False})
        self.assertEqual(len(all_four["items"]), 4)

    def test_offline_proposal_and_followup_speech(self):
        self.app.key = ""
        with patch.object(OpenRouter, "request", side_effect=AssertionError("unexpected request")) as request:
            proposals = self.complete({"kind": "proposals", "demo": True})
            self.assertEqual(len(proposals.rows), 3)
            vote = self.complete(ballot(proposals, model="demo/opal") | {"demo": True})
            self.assertEqual(len(vote.rows), len(SEATS))
            followup = self.complete(ballot(vote, "speech", SEATS[0]) | {"demo": True})
            self.assertEqual(len(followup.rows), len(SEATS)-1)
            self.assertNotIn(SEATS[0], followup.task["models"])
            request.assert_not_called()

    def test_performance_proposals_one_request_per_seat_and_recusal_refills_k(self):
        names = list(arena_scores())[:9]
        models = [{"id": m, "pricing": {"prompt": "0", "completion": "0"}} for m in reversed(names)]
        data = DRAFT | {"topK": 8, "topKMode": "performance", "maxTokens": 1024}
        with patch.object(OpenRouter, "request", return_value={"data": models}):
            price = self.app.estimate(data)
        def write(model, task):
            return ANSWER if model != names[2] else {"title": "缺少正文"}
        with patch.object(OpenRouter, "propose", side_effect=write) as submit:
            run = self.complete(confirm(data, price))
        self.assertCountEqual([c.args[0] for c in submit.call_args_list], names[:8])
        self.assertEqual(run.task["topK"], len(run.rows))
        self.assertEqual(sum(r["state"] == "proposed" for r in run.rows), 7)
        self.assertTrue(run.view(focus=names[7])["rows"][7]["content"])
        settings = {"topKMode": "performance", "topK": 8, "maxTokens": 512}
        with self.assertRaisesRegex(ValueError, "没有对应"):
            self.app.estimate(ballot(run, model=names[2]) | settings)
        vote = ballot(run, model=names[0]) | settings
        quote = self.app.estimate(vote)
        self.assertEqual([i["model"] for i in quote["items"]], names[1:])
        with patch.object(OpenRouter, "decide", return_value=VOTE) as decide:
            result = self.complete(confirm(vote, quote))
        self.assertEqual(decide.call_count, 8)
        self.assertEqual(result.task["models"], names[1:])
        self.docker.check.assert_not_called()

    def test_no_valid_proposal_is_not_success(self):
        with patch.object(OpenRouter, "propose", return_value=ANSWER | {"content": " "}):
            run = self.complete(DRAFT)
        self.assertEqual(run.info["state"], "failed")
        self.assertTrue(all(row["state"] == "error" for row in run.rows))
        with self.assertRaises(ValueError):
            self.app.start(ballot(run))
