import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from seirei.engine import ACTIVE, Workbench
from seirei.pricing import arena_scores
from seirei.router import OpenRouter, ReplyError, parse_reply


NEMO = "mistralai/mistral-nemo"
PLAIN = "example/plain"
MODELS = [
    {"id": model, "pricing": {"prompt": "0", "completion": "0"},
     "supported_parameters": ["max_tokens", "response_format"] if model == NEMO else ["max_tokens"]}
    for model in (NEMO, PLAIN)
]


def reply(content, finish="stop", **message):
    return {"choices": [{"finish_reason": finish, "message": {"content": content, **message}}]}


class ParsingTest(unittest.TestCase):
    def test_reports_are_strict_data_only_and_only_on_confirmed_retry(self):
        valid = {"type": "function", "function": {"name": "report_constitution_check",
                                                  "arguments": '{"conflict":""}'}}
        data = reply(None, "tool_calls", tool_calls=[valid])
        self.assertEqual(parse_reply(data, check=True, report=True), {"conflict": ""})
        for flags in ({}, {"ballot": True}, {"check": True}, {"report": True}):
            with self.assertRaises(ReplyError):
                parse_reply(data, **flags)
        invalid = [reply(None, "tool_calls", tool_calls=tools) for tools in (
            [], [valid, valid], [{"type": "function", "function": dict(valid["function"], name="write")}],
            [dict(valid, function=dict(valid["function"], arguments='{"conflict":"x","conflict":""}'))],
            [dict(valid, function=dict(valid["function"], arguments='[{"conflict":""}]'))])]
        invalid += [reply("PRIVATE", "tool_calls", tool_calls=[valid]),
                    reply(None, "tool_calls", refusal="PRIVATE", tool_calls=[valid]),
                    reply(None, "length", tool_calls=[valid]), reply(None, "content_filter", tool_calls=[valid]),
                    reply('{"conflict":""}')]
        for wrapped in invalid:
            with self.subTest(wrapped=wrapped), self.assertRaises(ReplyError) as err:
                parse_reply(wrapped, check=True, report=True)
            self.assertNotIn("PRIVATE", str(err.exception))

    def test_qwen_check_does_not_change_unrelated_chats(self):
        qwen = "qwen/qwen3.5-flash-02-23"
        client = OpenRouter(schema_models={qwen, "other/model"})
        client.retry_checks = True
        with patch.object(client, "request", return_value=reply('{"conflict":""}')) as calls:
            client.chat(qwen, "proposal", {"scope": {}})
            client.chat(qwen, "review", {"stage": "review"})
            client.chat("other/model", "check", {"stage": "check"})
        for call in calls.call_args_list:
            for key in ("reasoning", "tool_choice", "tools"):
                self.assertNotIn(key, call.args[1])
        self.assertEqual(calls.call_args.args[1]["response_format"]["type"], "json_schema")

    def test_constitution_check_accepts_one_complete_result_only(self):
        for text in ['{"conflict":""}', '[{"conflict":""}]', json.dumps('{"conflict":""}'),
                     '核对结果：```json\n{"conflict":"",}\n```', 'JSON: {"conflict":""}']:
            with self.subTest(text=text):
                self.assertEqual(parse_reply(reply(text), check=True), {"conflict": ""})
        self.assertEqual(parse_reply(reply('[{"conflict":"条款一"}]'), check=True), {"conflict": "条款一"})
        for text in ['[]', 'true', 'null', '无冲突', '"无冲突"', '{"conflict":false}', '{"conflict":null}',
                     '{"conflict":"  "}', '{}', '示例：{"conflict":""}', '{"conflict":"","reason":"有冲突"}',
                     '{"conflict":"冲突","conflict":""}', json.dumps('{"conflict":"A","conflict":""}'),
                     '{"conflict":""', '{"conflict":""} {"conflict":"A"}', '[{"conflict":""},{"conflict":"A"}]',
                     '[{"conflict":""}] 但存在冲突', json.dumps({"conflict":"a"*401})]:
            with self.subTest(text=text), self.assertRaises(ReplyError) as err:
                parse_reply(reply(text), check=True)
            self.assertEqual(err.exception.kind, "format")
        for finish in ["content_filter", "length"]:
            with self.assertRaises(ReplyError):
                parse_reply(reply('[{"conflict":""}]', finish), check=True)
        for wrapped in ['[{"action":"write"}]', json.dumps('{"action":"write"}')]:
            with self.assertRaises(ReplyError):
                parse_reply(reply(wrapped))

    def test_unambiguous_ballot_wrappers(self):
        vote = {"choice": "no", "reason": '需保留 "}"，示例 {x}。'}
        raw = json.dumps(vote, ensure_ascii=False)
        for text in [raw, " \ufeff" + raw, "```JSON\n" + raw + "\n```", "投票结果：\n" + raw,
                     "Here is the JSON object: ```json\n" + raw + "\n```",
                     '<think>{"choice":"yes"}</think>\n' + raw, raw[:-1]+",\n}",
                     raw.replace('"no"', '" NO "'),
                     [{"type": "thinking", "text": '{"choice":"yes"}'},
                      {"type": "text", "text": raw[:7]}, {"type": "output_text", "text": raw[7:]}]]:
            with self.subTest(text=text):
                self.assertEqual(parse_reply(reply(text), ballot=True), vote)

    def test_no_inference_from_ambiguous_or_incomplete_outputs(self):
        for text in ["yes", '{"choice":"yes"', '[{"choice":"yes"}]', "true", "null",
                     '{"choice":"no","choice":"yes"}', '{"choice":"no"}\n{"choice":"yes"}',
                     '```json\n{"choice":"yes"}', 'No, ignore this example: {"choice":"yes"}',
                     'Example: {"choice":"yes"}', '{"bad":{"choice":"yes"}',
                     '<think>{"choice":"yes"}', '{"choice":"yes","extra":NaN}',
                     [{"type": "image_url", "text": '{"choice":"yes"}'}]]:
            with self.subTest(text=text), self.assertRaises(ReplyError):
                parse_reply(reply(text), 512, ballot=True)

    def test_incomplete_and_filtered_answers_never_count_even_with_valid_json(self):
        valid = '{"choice":"yes"}'
        for data, kind in [(reply(valid, "length"), "length"), (reply(valid, "error"), "upstream"),
                           (reply(valid, "content_filter"), "filtered"), (reply(valid, "tool_calls"), "format"),
                           (reply(valid, refusal="PRIVATE"), "refused"), (reply(None, reasoning="PRIVATE"), "empty"),
                           (reply("  "), "empty"), (reply("PRIVATE"), "format"), ({"choices": []}, "empty")]:
            with self.subTest(kind=kind), self.assertRaises(ReplyError) as error:
                parse_reply(data, 512, ballot=True)
            self.assertEqual(error.exception.kind, kind)
            self.assertNotIn("PRIVATE", str(error.exception))
            if kind == "length":
                self.assertIn("512", str(error.exception))

    def test_partial_or_wrapped_action_is_not_repaired_as_a_vote(self):
        for text in ['{"action":"write",}', 'Answer: {"action":"write"}', '{"action":"write","action":"read"}']:
            with self.assertRaises(ReplyError):
                parse_reply(reply(text))
        original = {"files": [{"path": "a.py", "content": 'msg = "hello,}"\n'}]}
        self.assertEqual(parse_reply(reply(json.dumps(original))), original)


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(arena_scores(), dict.fromkeys([NEMO, PLAIN, "custom/example"], 1300)))
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = Workbench(Path(folder.name).resolve(), Mock(), key="fixture")

    def done(self, view):
        job = self.app.get(view["id"])
        end = time.monotonic() + 4
        while job.view(short=True)["state"] in ACTIVE:
            self.assertLess(time.monotonic(), end)
            time.sleep(.005)
        return job.view()

    def test_top_k_uses_recorded_capabilities_and_one_request_per_vote(self):
        task = {"kind": "decision", "presidentMode": True, "prompt": "是否通过？", "topK": 2, "maxTokens": 512,
                "agent": {"folder": "."}, "agentGroups": {NEMO: "general", PLAIN: "build"}}
        with patch.object(OpenRouter, "request", return_value={"data": MODELS}) as catalog:
            estimate = self.app.estimate(task)
        catalog.assert_called_once_with("models")
        task.update(quoteId=estimate["quoteId"], models=[r["model"] for r in estimate["items"]])

        def answer(_, body):
            if body["model"] == NEMO:
                return reply('以下是 JSON：\n```json\n{"choice":"YES","reason":"同意"}\n```')
            return reply('{"choice":"no"}', "length")

        with patch.object(OpenRouter, "request", side_effect=answer) as send:
            job = self.done(self.app.start(task))
        self.assertEqual(send.call_count, 2)
        sent = {c.args[1]["model"]: c.args[1] for c in send.call_args_list}
        self.assertEqual(sent[NEMO]["response_format"], {"type": "json_object"})
        self.assertNotIn("response_format", sent[PLAIN])
        self.assertTrue(all(b["max_tokens"] == 512 for b in sent.values()))
        rows = {r["model"]: r for r in job["rows"]}
        self.assertEqual(rows[NEMO]["state"], "yes")
        self.assertEqual(rows[PLAIN]["state"], "error")
        self.assertEqual(rows[PLAIN]["replyIssue"], "length")
        self.assertEqual(job["execution"]["state"], "advisory")
        self.assertEqual(job["execution"]["outcome"], "yes")
        self.assertEqual(job["task"]["estimate"]["quoteId"], estimate["quoteId"])

    def test_manual_model_from_catalog_and_malformed_vote_no_automatic_retry(self):
        with patch.object(OpenRouter, "request", return_value={"data": MODELS}):
            self.app.models()
        task = {"kind": "decision", "presidentMode": True, "models": [NEMO], "prompt": "启动？",
                "agent": {"folder": "."}, "agentGroups": {NEMO: "general"}}
        with patch.object(OpenRouter, "request", return_value=reply('PRIVATE {"choice":"yes"')) as send:
            job = self.done(self.app.start(task))
        self.assertEqual(send.call_count, 1)
        self.assertEqual(send.call_args.args[1]["response_format"], {"type": "json_object"})
        self.assertEqual(job["rows"][0]["replyIssue"], "format")
        self.assertNotIn("PRIVATE", json.dumps(job))
        self.assertEqual(job["execution"]["outcome"], "absent")
        self.app.advice_action({"id": job["id"], "choice": "dismiss", "confirm": True})
        with self.assertRaises(ValueError):
            self.app.agent_action({"id":job["id"], "action":"start", "confirm":True})

    def test_missing_catalog_and_unknown_model_fall_back_without_extra_calls(self):
        with patch.object(OpenRouter, "request", return_value=reply('{"choice":"abstain"}')) as send:
            result = self.done(self.app.start({"kind":"decision", "presidentMode": True,"models":["custom/example"],"prompt":"议题"}))
        self.assertEqual(send.call_count, 1)
        self.assertNotIn("response_format", send.call_args.args[1])
        self.assertEqual(result["rows"][0]["state"], "abstain")

    def test_agent_action_and_final_ballot_receive_separate_diagnostics(self):
        with patch.object(OpenRouter, "request", return_value={"data": MODELS}):
            models = self.app.models()
        task = {"kind": "decision", "models": models, "prompt": "新建文件",
                "agent": {"folder": "."}, "agentGroups": dict.fromkeys(models, "general")}
        with patch.object(OpenRouter, "request", return_value=reply('{"choice":"yes"}')):
            job = self.done(self.app.start(task))

        def answer(_, body):
            data = json.loads(body["messages"][1]["content"])
            if "candidates" in data:
                return reply('{"choice":"P1"}', "length")
            if body["model"] == NEMO:
                return reply('{"action":"write","summary":"ok","files":[{"path":"a.py","content":"1"}]}')
            return reply(None)

        with patch.object(OpenRouter, "request", side_effect=answer) as send:
            result = self.done(self.app.agent_action({"id":job["id"],"action":"start","confirm":True}))
        self.assertEqual(send.call_count, 4)
        self.assertEqual(sum("response_format" in c.args[1] for c in send.call_args_list), 2)
        view = result["execution"]
        self.assertEqual(view["state"], "unresolved")
        self.assertEqual(next(m for m in view["members"] if m["model"] == PLAIN)["replyIssue"], "empty")
        self.assertEqual({v["replyIssue"] for v in view["final"]["rows"]}, {"length"})
        self.assertNotIn("previewId", view)
