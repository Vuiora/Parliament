import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from seirei import agent, evidence
from seirei.engine import ACTIVE, Workbench
from seirei.sandbox import Docker
from seirei.steps import Council, elect
from seirei.step_files import FileProblem


P = "google/gemini-4-carbon"
A, B, C = MEMBERS = ["openai/gpt-5-mini", "openai/gpt-5.4-nano", "openai/gpt-4.1-mini"]
GROUPS = dict.fromkeys(MEMBERS, "build")
NAMES = {m: f"seat_{i:03}" for i, m in enumerate(MEMBERS, 1)}


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.outputs = {}
        self.files = False
        self.second = False

    def call(self, m, stage, messages, tag):
        self.sent.append((m, stage, messages, tag))
        if stage == "plan":
            steps = [dict(task="first", needs=[]), dict(task="second", needs=[1])]
            if self.files:
                for step in steps:
                    step["files"] = ["calc.txt"]
            return {"steps": steps}
        if stage == "proposal":
            result = self.outputs.get((tag, m), str(MEMBERS.index(m)+1))
            data = dict(result=result, reason="because")
            if self.files:
                before = json.loads(messages[1]["content"])["files"]["calc.txt"]["content"]
                data["edits"] = [{"file": "calc.txt", "before": before, "after": result}]
            return data
        if stage == "vote":
            ids = [json.loads(x["content"])["id"] for x in messages if x["role"] == "assistant"]
            join = ""
            if tag == "main/1":
                if m == C:
                    join = NAMES[B]
                elif self.second and m == B:
                    join = NAMES[C]
            return dict(votes={key: "yes" if key in (ids[0],join) else "no" for key in ids},
                        best=ids[0], join=join, reason="vote")
        return dict(stand=False,reason="retract")

    def solve(self, rules, *, dynamic=True, verifier=None):
        council = Council(P, MEMBERS, GROUPS, self.call, k=2, dynamic=dynamic, branch_workers=3,
                          problem=FileProblem({"calc.txt":"start"}, ["calc.txt"]) if self.files else None,
                          verifier=verifier or evidence.Verifier(dict(mode="integer",rules=rules)))
        self.council = council
        return council.run("question")

    def test_majority_cannot_defeat_integer_check_and_weights_are_prospective(self):
        state = self.solve({"1":"1+1"})
        main = state["chambers"][0]
        r, next_round = main["rounds"]
        self.assertEqual(r["voteWinner"], NAMES[A])
        self.assertEqual(r["winner"], NAMES[B])
        self.assertEqual(r["weights"][B], agent.weight(B))
        self.assertGreater(next_round["weights"][B], agent.weight(B))
        self.assertLess(next_round["weights"][A], agent.weight(A))
        self.assertEqual(next_round["weights"], r["nextWeights"])
        self.assertEqual(next_round["counts"][NAMES[A]]["first"], sum(r["nextWeights"].values()))
        self.assertEqual(next_round["counts"][NAMES[A]]["veto"]["yes"], 3)
        self.assertTrue(all(json.loads(msg[1]["content"])["inputs"] == {"1":"2"}
                            for _,stage,msg,tag in self.sent if tag=="main/2" and stage=="proposal"))
        self.assertNotIn("1+1",json.dumps(self.sent))

    def test_branch_correction_with_frozen_parent_and_no_extra_vote(self):
        self.outputs["fork_1/2", B] = "6*7"
        state = self.solve({"2":"40+2"})
        main, fork = state["chambers"]
        self.assertEqual(main["state"], "unresolved")
        self.assertEqual(main["rounds"][-1]["voteWinner"], NAMES[A])
        self.assertEqual(fork["leader"],B)
        self.assertEqual(fork["check"], {"status":"pass","value":"42"})
        self.assertEqual(state["resolution"],dict(state="returned", source="fork_1", answer="6*7",
                                                  returned=["fork_1"]))
        self.assertIs(self.council.selected_problem, self.council.artifacts["fork_1"])
        self.assertNotIn("40+2", json.dumps(self.sent))
        self.assertEqual(sum(stage=="vote" for _, stage, *_ in self.sent),8)

    def test_verified_main_stays_and_unverified_paths_cannot_overwrite(self):
        self.outputs["main/2", A]="42"
        self.outputs["fork_1/2",B]="2*21"
        state=self.solve({"2":"42"},dynamic=False)
        self.assertEqual(state["resolution"]["source"],"main")
        self.assertEqual(state["resolution"]["returned"],["fork_1"])
        self.assertEqual(state["chambers"][0]["factors"],dict.fromkeys(MEMBERS,100))
        self.outputs.clear()
        state=self.solve({"2":"42"})
        self.assertEqual(state["resolution"]["state"],"unverified")
        self.assertIsNone(state["resolution"]["answer"])

    def test_unknown_results_cannot_claim_credit(self):
        for m in MEMBERS:
            self.outputs["main/1",m]="Not sure"
        state=self.solve({"1":"42"})
        r=state["chambers"][0]["rounds"][0]
        self.assertEqual(r["nextWeights"],r["weights"])
        self.assertIsNone(r["winner"])
        self.assertTrue(all(c["status"]=="unknown" for c in r["checks"].values()))

    def test_all_no_no_sponsor_can_return_from_child(self):
        # Only C gets the last step right. The branch unanimously vetoes C, including C.
        self.outputs["fork_1/2", C] = "6*7"
        verifier = evidence.Verifier(dict(mode="integer", rules={"2":"42"}))
        with patch.object(verifier, "check", wraps=verifier.check) as checked:
            result = self.solve({}, verifier=verifier)
        self.assertEqual(checked.call_count, 5)
        main, child = result["chambers"]
        last = child["rounds"][-1]
        self.assertEqual(last["counts"][NAMES[C]]["veto"]["no"], 2)
        self.assertEqual(last["review"]["unanimous"], [NAMES[C]])
        self.assertEqual(last["review"]["recovered"], [NAMES[C]])
        self.assertEqual(last["voteWinner"], NAMES[B])
        self.assertEqual(last["winner"], NAMES[C])
        self.assertEqual(result["resolution"]["state"], "returned")
        self.assertEqual(result["resolution"]["answer"], "6*7")
        self.assertIsNone(last["splits"][C]["branch"])
        self.assertEqual(main["state"], "unresolved")

    def test_frozen_review_includes_unresolved_and_does_not_edit_votes(self):
        self.outputs["fork_1/2", C] = (
            "Proof. Answer: 2^7-1-85 (equivalently −85 mod p). Answer: 42 Confidence: 90%")
        call = self.call
        def reject(m, stage, messages, tag):
            reply = call(m, stage, messages, tag)
            if stage == "vote" and tag.endswith("/2"):
                reply.update(votes=dict.fromkeys(reply["votes"], "no"), best="")
            return reply
        self.call = reject
        result = self.solve({})
        self.assertTrue(all(c["state"] == "unresolved" for c in result["chambers"]))
        original = json.dumps(result)
        check = evidence.Verifier(dict(mode="integer",rules={"2":"42"}))
        review = evidence.review_final(result, check)
        self.assertEqual(original, json.dumps(result))
        self.assertEqual(review["resolution"]["source"], "fork_1")
        self.assertEqual(review["reviews"]["fork_1"]["review"]["recovered"], [NAMES[C]])
        self.assertEqual(sum(len(r["checks"]) for r in review["reviews"].values()), 5)
        self.assertIsNone(review["reviews"]["fork_1"]["voteWinner"])
        self.assertRaises(ValueError, evidence.review_final, dict(result, phase="vote"), check)

    def test_verified_loser_advances_when_winner_fails_and_checker_errors_are_local(self):
        v = evidence.Verifier(dict(mode="integer", rules={"1":"3"}))
        check = v.check
        def partial(step, problem, proposal):
            if proposal["result"] == "1":
                raise TimeoutError()
            return check(step, problem, proposal)
        with patch.object(v, "check", side_effect=partial):
            state = self.solve({}, verifier=v)
        r = state["chambers"][0]["rounds"][0]
        self.assertEqual(r["checks"][NAMES[A]]["status"], "unknown")
        self.assertEqual(r["checks"][NAMES[B]]["status"], "fail")
        self.assertEqual(r["winner"], NAMES[C])
        self.assertEqual(r["review"]["unanimous"], [NAMES[C]])
        self.assertEqual(r["review"]["recovered"], [NAMES[C]])
        self.assertTrue(all(json.loads(msg[1]["content"])["inputs"] == {"1":"3"}
                            for _, stage, msg, tag in self.sent if tag == "main/2" and stage == "proposal"))

    def test_unanimous_alternative_can_be_previewed_without_fork(self):
        self.files = True
        sandbox = Mock()
        self.outputs["main/2", C] = "also-valid"
        sandbox.run.side_effect = lambda digest, files, command: {
            "exit": int(files["calc.txt"] not in ("1","also-valid"))}
        v = evidence.Verifier(dict(mode="sandbox",rules={"2":"test"}), sandbox=sandbox)
        state = self.solve({},verifier=v)
        self.assertEqual(state["resolution"]["state"],"conflict")
        self.assertEqual(state["resolution"]["choices"],["main","main_seat_003"])
        self.assertEqual(self.council.artifacts["main_seat_003"].contents["calc.txt"],"also-valid")
        self.assertEqual(self.council.artifacts["main"].contents["calc.txt"],"1")
        self.assertEqual(state["alternatives"]["main_seat_003"]["model"],C)
        self.assertEqual(len(state["chambers"]),2)
        self.assertIsNone(self.council.selected_problem)

    def test_repeated_answers_must_be_independently_consistent(self):
        self.assertEqual(evidence.answer_integer("Answer: 21*2\nAnswer: 42"),42)
        for s in ("Answer: 1. Answer: 2 Confidence: 99%", "Answer: 44-2 (equivalently -3 mod p). Answer: 42",
                  "Answer: nonsense\nAnswer: 42", "Answer: 42 (or 12). Answer: 42"):
            with self.subTest(answer=s), self.assertRaises(ValueError):
                evidence.answer_integer(s)

    def test_weight_bounds_and_party_majority(self):
        checks={NAMES[A]:{"status":"pass"},NAMES[B]:{"status":"fail"}}
        factors=dict.fromkeys(MEMBERS,100)
        for _ in range(12):
            factors=evidence.adjusted(MEMBERS,factors,NAMES,checks,{})
        self.assertEqual(factors,{A:150,B:50,C:100})
        ballot=lambda flag:dict(votes={"k":flag},best="k" if flag=="yes" else "")
        ballots={A:ballot("yes"),B:ballot("no"),C:ballot("yes")}
        self.assertEqual(elect(["k"],ballots,MEMBERS,GROUPS,50,{A:30,B:90,C:30})[0],None)
        self.assertEqual(elect(["k"],ballots,MEMBERS,GROUPS,50,{A:80,B:90,C:30})[0],"k")

    def test_integer_parser(self):
        self.assertEqual(evidence.integer(r"2^{139}-1-5\cdot3210^{3}"), 2**139-1-5*3210**3)
        expected=pow(21234567, 2**108+7, 2**137-1)
        for raw in (r"f(α,β) ≡ 21234567^{2^108+7} (mod 2^137−1)",
                    r"21,234,567^{2^{108}+7} \bmod (2^{137}-1)", str(expected)):
            self.assertEqual(evidence.answer_integer("Explanation: stuff\nAnswer: "+raw+"\nConfidence: 50%"),expected)
        self.assertEqual(evidence.integer("2+2 mod 3"),1)
        self.assertEqual(evidence.answer_integer('{"Answer":"17"}'),17)
        self.assertEqual(evidence.answer_integer('Explanation: stuff Answer: 0 Confidence: 50%'),0)
        self.assertEqual(evidence.answer_integer(r'Intro\nAnswer: 1.\nConfidence: 99%'),1)
        self.assertEqual(evidence.answer_integer('Proof. Answer: 1. Confidence: 90%'),1)
        for raw in ("1/0","5/2","1e3","2**(2**100)","2^(-1)","2^7 mod 0","__import__('os')",
                    "Answer: 1\nAnswer: 2", "6,99","(2+1)*2 # ok","1 + "*500+"1"):
            with self.subTest(raw=raw[:12]), self.assertRaises(ValueError):
                evidence.answer_integer(raw)

    def test_auto_detect_and_neutral_rules(self):
        self.assertEqual(evidence.rules_for({},3,"27^3 mod 11")["rules"],{"3":"27^3 mod 11"})
        self.assertEqual(evidence.rules_for({},3,"Write a report")["mode"],"none")
        self.assertRaises(ValueError,evidence.rules_for,{"mode":"integer","rules":{"4":"2"}},3,"text")
        self.assertRaises(ValueError,evidence.rules_for,{"mode":"integer","rules":{"2":"1/0"}},3,"text")
        self.assertRaises(ValueError,evidence.rules_for,{"mode":"sandbox","rules":{"2":"check"}},3,"text")
        result=Council(P,MEMBERS,GROUPS,self.call,k=2).run("13 mod 12")
        self.assertEqual(result["resolution"]["state"],"verified")
        self.assertEqual(result["resolution"]["answer"],"1")

    def test_sandbox_conflicts_preserve_separate_artifacts(self):
        self.files=self.second=True
        self.outputs["fork_1/2",B]="first-valid"
        self.outputs["fork_2/2",C]="second-valid"
        sandbox=Mock()
        def check(digest,files,command):
            self.assertEqual(command,"run-check")
            self.assertEqual(files["test"],"private")
            return {"exit":0 if "valid" in files["calc.txt"] else 1}
        sandbox.run.side_effect=check
        v=evidence.Verifier({"mode":"sandbox","rules":{"2":"run-check"}},sandbox=sandbox,support={"test":"private"})
        state=self.solve({},verifier=v)
        self.assertEqual(state["resolution"]["state"],"conflict")
        self.assertIsNone(self.council.selected_problem)
        self.assertEqual(len(self.council.artifacts),2)
        self.assertNotIn("private",json.dumps(self.sent))
        self.assertNotIn("run-check",json.dumps(self.sent))
        sandbox.run.side_effect=ValueError("docker error")
        self.assertEqual(v.check(2,self.council.problem,{"edits":[]})["status"],"unknown")

    def test_workbench_verified_diff(self):
        self.files=True
        self.outputs["fork_1/2",B]="42"
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"calc.txt").write_text("start")
            (root/"test.py").write_text("private")
            app=Workbench(root,Mock(),"fixture",constitution_db=root/"db")
            app.sandbox.check.return_value="digest"
            app.sandbox.run.side_effect=lambda digest,files,command:{"exit":int(files["calc.txt"]!="42")}
            app.prices.catalog=Mock(return_value=[dict(id=m,pricing={"prompt":"0","completion":"0"})
                                                  for m in [P,*MEMBERS]])
            payload=dict(kind="steps",prompt="question",confirm=True,k=2,planner=P,models=MEMBERS,
                         agentGroups=GROUPS,budget=1)
            rules=dict(mode="sandbox",rules={"2":"python test.py"},editable=["calc.txt"],support=["test.py"])
            with self.assertRaises(ValueError):
                app.start(payload | {"verification":rules})
            with patch("seirei.engine.StepProvider",return_value=self.call):
                result=app.start(payload|{"verification":rules|{"confirmSandbox":True}})
                job=app.get(result["id"])
                deadline=time.monotonic()+4
                while job.view(True)["state"] in ACTIVE:
                    self.assertLess(time.monotonic(), deadline)
                    time.sleep(.01)
            info=job.view()
            self.assertEqual(info["state"],"finished",info.get("error"))
            self.assertEqual(info["answer"],"42")
            self.assertIn("+42",info["solutionDiff"])
            self.assertEqual((root/"calc.txt").read_text(),"start")
            self.assertNotIn("private",json.dumps(self.sent))
            self.assertRaises(ValueError,app.resolve_steps,dict(id=job.id,source="fork_1",confirm=True))
            self.second=True
            self.outputs["fork_2/2",C]="forty-two"
            app.sandbox.run.side_effect=lambda digest,files,command:{"exit":int(files["calc.txt"] not in ("42","forty-two"))}
            with patch("seirei.engine.StepProvider",return_value=self.call):
                view=app.start(payload|{"verification":rules|{"confirmSandbox":True}})
                job=app.get(view["id"])
                while job.view(True)["state"] in ACTIVE:
                    self.assertLess(time.monotonic(),deadline)
                    time.sleep(.01)
            self.assertEqual(job.view()["steps"]["resolution"]["state"],"conflict")
            self.assertIsNone(job.view()["answer"])
            for source in ("main","unknown"):
                self.assertRaises(ValueError,app.resolve_steps,dict(id=job.id,source=source,confirm=True))
            self.assertRaises(ValueError,app.resolve_steps,dict(id=job.id,source="fork_2"))
            resolved=app.resolve_steps(dict(id=job.id,source="fork_2",confirm=True))
            self.assertEqual(resolved["answer"],"forty-two")
            self.assertIn("+forty-two",resolved["solutionDiff"])
            self.assertRaises(ValueError,app.resolve_steps,dict(id=job.id,source="fork_1",confirm=True))
            self.assertEqual((root/"calc.txt").read_text(),"start")
            # A different passing proposal with zero yes votes needs no new branch.
            self.second = False
            self.outputs = {("main/2", A): "42", ("main/2", C): "forty-two"}
            with patch("seirei.engine.StepProvider", return_value=self.call):
                view = app.start(payload | {"verification": rules | {"confirmSandbox":True}})
                job = app.get(view["id"])
                while job.view(True)["state"] in ACTIVE:
                    self.assertLess(time.monotonic(), deadline)
                    time.sleep(.01)
            self.assertEqual(set(job.view()["alternatives"]), {"main","main_seat_003"})
            resolved = app.resolve_steps(dict(id=job.id,source="main_seat_003",confirm=True))
            self.assertEqual(resolved["answer"],"forty-two")
            self.assertIn("+forty-two",resolved["solutionDiff"])
            self.assertEqual((root/"calc.txt").read_text(),"start")

    @unittest.skipUnless(os.environ.get("SEIREI_DOCKER_TESTS")=="1","Docker disabled")
    def test_real_docker_verification(self):
        sandbox=Docker()
        v=evidence.Verifier({"mode":"sandbox","rules":{"1":"python check.py"}}, sandbox=sandbox,
                            digest=sandbox.check(), support={"check.py":"assert open('calc.txt').read()=='42'"})
        problem=FileProblem({"calc.txt":"wrong"},["calc.txt"])
        self.assertEqual(v.check(1,problem,dict(edits=[]))["status"],"fail")
        change=dict(file="calc.txt",before="wrong",after="42")
        self.assertEqual(v.check(1,problem,dict(edits=[change]))["status"],"pass")
        self.assertEqual(problem.contents,{"calc.txt":"wrong"})
