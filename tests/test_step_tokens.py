import json
import unittest
from copy import deepcopy
from decimal import Decimal
from unittest.mock import Mock

from seirei.router import OpenRouter, ReplyError
from seirei.step_provider import BudgetReached, ContextLimit, Meter, StepProvider, request_spec
from seirei.steps import Council, Problem


MODEL = "openai/gpt-5-mini"
ROW = dict(id=MODEL, pricing=dict(prompt="0.0000001", completion="0.000001"),
           supported_parameters=["reasoning", "response_format"],
           reasoning=dict(mandatory=True, supported_efforts=["low", "medium", "high"]))
MESSAGES = [dict(role="system", content="Closed book."),
            dict(role="user", content=json.dumps(dict(task="solve locally", actor="seat_001_main_1_post"))),
            dict(role="user", content="Return JSON only.")]


def reply(content=None, finish="stop", *, cost="0.001", model=MODEL, **extra):
    message = dict(content=content, **extra)
    return dict(model=model, choices=[dict(finish_reason=finish, message=message)],
                usage=dict(cost=cost, prompt_tokens=21, completion_tokens=77))


class StepTokenTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.client = OpenRouter()
        self.client.constitution = "keep this rule"
        self.client.request = Mock()
        self.meter = Meter("1", self.events.append)
        self.catalog = {MODEL: deepcopy(ROW)}
        self.provider = StepProvider(self.client, self.catalog, self.meter)

    def run_call(self, *responses, stage="proposal"):
        self.client.request.side_effect = responses
        return self.provider(MODEL, stage, MESSAGES, "fork_2/3")

    def bodies(self):
        return [call.args[1] for call in self.client.request.call_args_list]

    def test_stage_caps_context_and_model(self):
        for stage in ("plan","proposal","vote","reconsider"):
            self.run_call(reply("{}"), stage=stage)
        self.assertEqual([b["max_tokens"] for b in self.bodies()], [8192,32768,8192,8192])
        item = self.catalog[MODEL]
        item["top_provider"] = dict(max_completion_tokens=16384, context_length=65536)
        self.run_call(reply("{}"))
        self.assertEqual(self.bodies()[-1]["max_tokens"], 16384)
        item["context_length"] = 4096
        self.run_call(reply("{}"))
        self.assertTrue(0 < self.bodies()[-1]["max_tokens"] < 4096)
        self.assertEqual(self.meter.status()["capped"], 2)
        item["context_length"] = 10
        with self.assertRaises(ContextLimit):
            self.run_call(reply("{}"))
        self.assertEqual(self.meter.status()["calls"],6)

    def test_exact_suffix_including_spaces_and_identity(self):
        original = deepcopy(MESSAGES)
        result = self.run_call(reply('{"result":"hello ', "length", reasoning="private"),
                               reply(" there", "length"), reply('!","reason":"ok"}'))
        self.assertEqual(result, dict(result="hello  there!",reason="ok"))
        self.assertEqual(MESSAGES,original)
        a,b,c = self.bodies()
        self.assertEqual(b["messages"][-2],dict(role="assistant",name="seat_001_main_1_post",
                                                 content='{"result":"hello '))
        self.assertEqual(c["messages"][:-2],a["messages"])
        self.assertNotIn("response_format",c)
        self.assertNotIn("private",json.dumps(self.bodies()))
        self.assertNotIn("hello",json.dumps(self.events))
        self.assertEqual([e["attempt"] for e in self.events if "stage" in e],[1,2,3])
        for body in self.bodies():
            self.assertEqual(body["model"],MODEL)
            self.assertFalse(body["plugins"][0]["enabled"])
            self.assertFalse(body["provider"]["allow_fallbacks"])
            self.assertEqual(body["messages"][0]["content"].count("keep this rule"),1)
        stats = self.meter.status()
        self.assertEqual((stats["calls"],stats["truncations"],stats["continuations"],stats["recovered"]),(3,2,2,1))
        self.assertEqual((stats["inputTokens"],stats["outputTokens"]),(63,231))
        self.assertEqual(self.meter.charged,Decimal(".003"))
        self.assertEqual(self.meter.held,0)

    def test_hidden_reasoning_restarts_and_reduces_effort(self):
        first=reply(None, reasoning="hidden")
        first["choices"][0]["native_finish_reason"]="MAX_TOKENS"
        r=self.run_call(first,reply("<think>private notes","length"),reply('{"result":"42"}'))
        self.assertEqual(r["result"],"42")
        self.assertEqual([b["reasoning"]["effort"] for b in self.bodies()],["high","medium","low"])
        self.assertEqual(self.meter.status()["restarts"],2)
        self.assertNotIn("hidden",json.dumps(self.bodies()))
        self.assertNotIn("private notes",json.dumps(self.bodies()))

    def test_no_draft_in_ballot_and_no_partial_counts(self):
        r=self.run_call(reply('{"votes":{"seat_003":"yes"', "length"),
                        reply('{"votes":{"seat_003":"no"}}'),stage="vote")
        self.assertEqual(r["votes"]["seat_003"],"no")
        self.assertNotIn("seat_003",json.dumps(self.bodies()[-1]))
        self.assertEqual(self.meter.status()["restarts"],1)

    def test_safety_checks_on_recovery_and_no_retry_other_errors(self):
        for bad in (reply("x","content_filter"),reply("x","length",refusal="blocked"),
                    reply("x","length",tool_calls=[{}]),reply("x","length",model="other"),
                    reply("x","length",annotations=[{}]),reply('{"x":1,"x":2}')):
            with self.subTest(bad=bad):
                self.client.request.reset_mock()
                with self.assertRaises(ValueError):
                    self.run_call(bad)
                self.assertEqual(self.client.request.call_count,1)
        with self.assertRaisesRegex(ValueError,"闭卷"):
            self.run_call(reply('{"result":',"length"),reply('"42"}', annotations=[{}]))
        self.assertEqual(self.meter.status()["recovered"],0)

    def test_incomplete_continuation_restarts_or_takes_whole_replacement(self):
        for second in ('{"result":"complete"}',"broken"):
            with self.subTest(second=second):
                self.client.request.reset_mock()
                r=self.run_call(reply('{"result":"cut',"length"),reply(second),reply('{"result":"complete"}'))
                self.assertEqual(r,dict(result="complete"))
                self.assertEqual(self.client.request.call_count,2 if second.startswith("{") else 3)

    def test_context_too_small_for_prefix_restarts_without_it(self):
        self.catalog[MODEL]["context_length"] = 1600
        self.run_call(reply('{"reason":"'+"x"*1400,"length"),reply("{}"))
        self.assertEqual(self.meter.status()["restarts"],1)
        self.assertNotIn("xxxx",json.dumps(self.bodies()[-1]))

    def test_bounded_attempts_and_cancellation(self):
        for limit in (0,1,2):
            self.client.request.reset_mock()
            self.provider = StepProvider(self.client,self.catalog,self.meter,1024,recovery_attempts=limit)
            with self.assertRaises(ReplyError) as raised:
                self.run_call(*[reply(None,"length") for _ in range(3)])
            self.assertEqual(raised.exception.kind,"length")
            self.assertEqual(self.client.request.call_count,limit+1)
            self.assertTrue(all(b["max_tokens"]==1024 for b in self.bodies()))
        self.client.request.reset_mock()
        with self.assertRaises(ReplyError):
            self.run_call(reply(None,"length"),stage="judge")
        self.assertEqual(self.client.request.call_count,1)
        def stop(*_):
            self.client.stopped.set()
            return reply(None,"length")
        self.client.request.reset_mock()
        self.client.request.side_effect = stop
        with self.assertRaisesRegex(ValueError,"取消"):
            self.provider(MODEL,"proposal", MESSAGES,"main/3")
        self.assertEqual(self.client.request.call_count,1)

    def test_over_budget_retry_never_sent_unknown_cost_held(self):
        self.client.constitution=""
        _,price = request_spec(ROW,MESSAGES,32768,"proposal")
        self.meter = Meter(price, self.events.append)
        self.provider = StepProvider(self.client,self.catalog,self.meter)
        with self.assertRaisesRegex(BudgetReached,"预算不足"):
            self.run_call(reply(None,"length",cost=None),reply("{}"))
        self.assertEqual(self.client.request.call_count,1)
        self.assertEqual(self.meter.held,price)
        self.assertEqual(self.meter.pending,0)
        self.assertEqual(self.meter.status()["restarts"],0)

    def test_final_visible_answer_has_room_without_expanding_dependency_limits(self):
        data=dict(result="x"*3000,reason="why")
        for problem in (Problem(),Problem("HLE answer")):
            self.assertEqual(problem.validate(data,{},True)["result"],data["result"])
            with self.assertRaises(ValueError):
                problem.validate(data,{},False)

    def test_council_counts_only_one_recovered_proposal_and_ballot_per_seat(self):
        planner = "google/gemini-4-carbon"
        other = "openai/gpt-5.4-nano"
        self.catalog.update({m:dict(ROW, id=m) for m in (other, planner)})
        plan = dict(steps=[dict(task="compute",needs=[]),dict(task="finish",needs=[1])])
        valid = dict(votes={"seat_001":"yes","seat_002":"yes"},best="seat_001",join="",reason="checked")
        def round_replies():
            return [reply('{"result":"4', "length"),reply('2","reason":"ok"}'),
                    reply('{"result":"43","reason":"ok"}', model=other),
                    reply('{"votes":', "length"),reply(json.dumps(valid)),
                    reply(json.dumps(valid), model=other)]
        self.client.request.side_effect = [reply(json.dumps(plan),model=planner),
                                           *round_replies(), *round_replies()]
        council = Council(planner,[MODEL,other],{MODEL:"build",other:"build"},self.provider,k=2,workers=1)
        state = council.run("6*7")
        self.assertEqual(state["resolution"]["answer"],"42")
        self.assertEqual(state["resolution"]["state"],"verified")
        self.assertEqual(self.meter.status()["recovered"],4)
        self.assertEqual(self.meter.status()["calls"],13)
        for r in state["chambers"][0]["rounds"]:
            self.assertEqual(len(r["proposals"]),2)
            self.assertEqual(r["counts"]["seat_001"]["veto"]["yes"],2)
            self.assertEqual(r["splits"],{})
        for body in self.bodies():
            if "Independently verify" in json.dumps(body):
                sent = [v for v in body["messages"] if v["role"]=="assistant"]
                self.assertEqual([v["name"] for v in sent],["seat_001","seat_002"])
                self.assertEqual(json.loads(sent[0]["content"])["proposal"]["result"],"42")
