import json
import tempfile
import time
import unittest
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

from seirei.engine import Workbench, ACTIVE
from seirei.steps import Council, validate_plan, ballot, elect
from seirei.step_files import FileProblem
from seirei.step_provider import Meter, BudgetReached, StepProvider, catalog_for_steps, strongest
from seirei.router import OpenRouter

P = 'google/gemini-4-carbon'
A, B, C = MEMBERS = ['openai/gpt-5-mini', 'openai/gpt-5.4-nano', 'openai/gpt-4.1-mini']
GROUPS = {m: 'group' for m in MEMBERS}
PLAN = {'steps': [dict(task="local_one", needs=[]), dict(task="local_two", needs=[1]),
                  dict(task="local_three", needs=[2])]}


class StepTest(unittest.TestCase):
    def fake(self, model, stage, messages, tag):
        self.calls.append((model, stage, messages, tag))
        if stage == 'plan':
            return PLAN
        current = json.loads(messages[1]['content'])
        if stage == 'proposal':
            return dict(result=model + tag, reason="private-" + tag)
        if stage == 'vote':
            options = [json.loads(m['content'])['id'] for m in messages if m['role'] == 'assistant']
            return dict(votes={s: 'yes' for s in options}, best=options[0],
                        join=options[1] if tag == 'main/1' and model == C else '', reason='talk-' + tag)
        if stage == 'reconsider':
            return dict(stand=self.stand, reason='checked')
        self.fail(stage)

    def setUp(self):
        self.calls, self.stand = [], True
        self.council = Council(P, MEMBERS, GROUPS, self.fake)

    def test_projections_and_fork(self):
        result = self.council.run('whole_secret')
        main, fork = result['chambers']
        self.assertEqual(main['members'], MEMBERS)
        self.assertEqual(fork['members'], [B, C])
        self.assertEqual(fork['result'], B + 'fork_1/3')
        self.assertEqual(main['result'], A + 'main/3')
        self.assertEqual([m for m, s, *_ in self.calls if s == 'plan'], [P])
        self.assertEqual(len([m for m, s, *_ in self.calls if s == 'proposal']), 13)
        for m, stage, messages, tag in self.calls[1:]:
            self.assertNotEqual(m, P)
            wire = json.dumps(messages)
            self.assertNotIn('whole_secret', wire)
            local = json.loads(messages[1]['content'])
            for step in PLAN['steps']:
                if step['task'] != local['task']:
                    self.assertNotIn(step['task'], wire)
            if tag.endswith('/2'):
                self.assertEqual(local['inputs'], {'1': (A if tag == 'main/2' else B) + 'main/1'})
                self.assertNotIn('private-main/1', wire)
                self.assertNotIn('talk-main/1', wire)
            if tag.endswith('/3'):
                self.assertNotIn('main/1', wire)
            if stage == "proposal":
                self.assertEqual(len(messages), 3)
            else:
                self.assertGreater(len(messages), 3)
                self.assertEqual(len({x["name"] for x in messages[2:-1]}), len(messages) - 3)
                for speech in messages[2:-1]:
                    speaker = json.loads(speech['content'])
                    self.assertEqual(speech['role'], 'assistant')
                    self.assertEqual(speech['name'], result['seats'][speaker['model']])
                    self.assertEqual(speaker['identity'], 'member')
                if stage == 'reconsider':
                    self.assertIn('talk-main/1', wire)

    def test_withdraw(self):
        self.stand = False
        result = self.council.run('whole_secret')
        main, branch = result["chambers"]
        event = main["rounds"][0]["splits"][B]
        self.assertEqual(event["trigger"], "reconsider")
        self.assertEqual(event["branch"], branch["id"])
        self.assertEqual(main["actors"][B], event["after"])
        self.assertEqual(branch["actors"][B], event["before"])
        self.assertEqual(branch["startingResult"], B+"main/1")
        self.assertEqual(main["rounds"][0]["counts"]["seat_002"]["veto"]["valid"], 3)
        self.assertEqual(branch["members"], [B, C])
        for m, stage, messages, tag in self.calls:
            if not tag.endswith("/2"):
                continue
            actor = event["before" if tag.startswith("fork") else "after"]
            local = json.loads(messages[1]["content"])
            if m == B:
                self.assertEqual(local["actor"],actor)
                self.assertEqual(local["seat"],"seat_002")
            if stage=="vote":
                self.assertEqual([x["name"] for x in messages if x["role"]=="assistant"
                                  and json.loads(x["content"])["model"]==B],[actor])
            self.assertNotIn("checked",json.dumps(messages))

    def test_parallel_splits_and_last_step(self):
        def cast(m, stage, messages, tag):
            response = self.fake(m, stage, messages, tag)
            if stage == "vote" and tag in ("main/1","main/3"):
                response["join"] = {A:"seat_003",B:"",C:"seat_002"}[m]
            return response
        self.stand=False
        council=Council(P,MEMBERS,GROUPS,cast,branch_workers=4)
        main,b,c,final_b,final_c=council.run("whole_secret")["chambers"]
        self.assertEqual([b["result"],c["result"]],[B+"fork_1/3",C+"fork_2/3"])
        self.assertEqual(final_b["rounds"],[])
        self.assertEqual(final_c["result"],C+"main/3")
        self.assertEqual(main["rounds"][2]["splits"][B]["origin"],main["rounds"][0]["splits"][B]["after"])

    def test_no_endorsement_and_no_duplicate_fork(self):
        def reject(m, stage, messages, tag):
            response=self.fake(m,stage,messages,tag)
            if stage=="vote" and tag=="main/1" and m in (B,C):
                response["votes"][self.council.names[m]]="no"
            return response
        self.council.call=reject
        self.stand=False
        main,child=self.council.run("whole_secret")["chambers"]
        splits=main["rounds"][0]["splits"]
        self.assertIsNone(splits[C]["branch"])
        self.assertEqual(splits[B]["branch"],child["id"])
        self.assertEqual(splits[C]["trigger"],"vote")

    def test_malformed(self):
        for invalid in ([1], [0], [True], ['1'], [2, 2]):
            with self.assertRaises(ValueError):
                validate_plan({'steps': [dict(task='a', needs=invalid)]}, 1, 'b', None)
        with self.assertRaises(ValueError):
            validate_plan(PLAN, 3, 'local_one', None)
        with self.assertRaises(ValueError):
            Council(A, MEMBERS, GROUPS, self.fake)
        with self.assertRaises(ValueError):
            ballot(dict(votes={'x': 'yes'}, best='x', join='x', reason='ok'), ['x'], 'x')

    def test_budget(self):
        stop = Event()
        meter = Meter('.1')
        serial = meter.reserve(Decimal('.08'), {}, stop)
        meter.settle(serial, Decimal('.08'), None, {})
        self.assertRaises(BudgetReached, meter.reserve, Decimal('.03'), {}, stop)
        self.assertEqual(meter.status()['held'], '0.08')

    def test_quorum_and_veto(self):
        vote = dict(votes={'x': 'yes', 'y': 'no'}, best='x')
        oppose = dict(votes={'x': 'no', 'y': 'yes'}, best='y')
        self.assertIsNone(elect(['x','y'], {A:vote}, MEMBERS, GROUPS, 50)[0])
        ballots = {A:vote, B:vote, C:oppose}
        self.assertEqual(elect(['x','y'], ballots, MEMBERS, GROUPS, 50)[0], 'x')
        self.assertIsNone(elect(['x','y'], ballots, MEMBERS, GROUPS, 30)[0])

    def test_file_isolation(self):
        files = FileProblem({'a':'hello','b':'unseen','c':'readonly'}, {'a','b'})
        step = dict(files=['a','c'])
        self.assertNotIn('b', files.materials(step)['files'])
        edit = dict(file='a', before='hello', after='changed')
        proposal = dict(result='done', reason='why', edits=[edit])
        fork = deepcopy(files)
        fork.apply(fork.validate(proposal, step, False))
        self.assertEqual(fork.contents['a'], 'changed')
        self.assertEqual(files.contents['a'], 'hello')
        for f in ('b','c','../a'):
            with self.assertRaises(ValueError):
                files.validate(dict(proposal, edits=[dict(edit, file=f, before=files.contents.get(f,'x'))]),step,False)
        with self.assertRaises(ValueError):
            files.validate(dict(proposal, edits=[edit,edit]),step,False)
        self.assertEqual(files.contents['a'], 'hello')

    def test_branch_survives_failed_parent(self):
        def fail_main(m, stage, messages, tag):
            if tag=='main/2' and stage=='vote':
                return {}
            return self.fake(m, stage, messages, tag)
        self.council.call=fail_main
        main, fork = self.council.run("whole_secret")['chambers']
        self.assertEqual(main['state'], 'unresolved')
        self.assertEqual(fork['result'], B+'fork_1/3')

    def test_workbench(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        app = Workbench(root, Mock(), 'fixture', constitution_db=root/'db')
        app.prices.catalog = Mock(return_value=[dict(id=m,pricing={'prompt':'0','completion':'0'})
                                                for m in [P,*MEMBERS]])
        payload = dict(kind='steps', prompt='whole_secret', confirm=True, planner=P, models=MEMBERS,
                       agentGroups=dict.fromkeys(MEMBERS, 'build'), budget='1')
        self.assertEqual(app.step_directory()['planner'], P)
        task, _ = app._prepare_steps(payload)
        self.assertEqual((task["maxTokens"], task["auxTokens"], task["recoveryAttempts"]), (32768,8192,2))
        task, _ = app._prepare_steps(payload | dict(maxTokens=1024))
        self.assertEqual(task["auxTokens"],1024)
        task, _ = app._prepare_steps(payload | dict(maxTokens=24000,auxTokens=6000,recoveryAttempts=0))
        self.assertEqual((task["maxTokens"], task["auxTokens"], task["recoveryAttempts"]), (24000,6000,0))
        for bad in (dict(auxTokens=0),dict(auxTokens=True),dict(auxTokens=1000001),
                    dict(recoveryAttempts=True),dict(recoveryAttempts=-1),dict(recoveryAttempts=3)):
            self.assertRaises(ValueError, app.start,payload | bad)
        for bad in (dict(agent={}),dict(planner=B),dict(models=[P,A]),dict(models=[A,A]),dict(k=0),
                    dict(budget='NaN'),dict(budget='0'),dict(demo=True),dict(confirm=False)):
            self.assertRaises(ValueError,app.start,payload | bad)
        with patch('seirei.engine.StepProvider', return_value=self.fake):
            view = app.start(payload)
            job = app.get(view['id'])
            end = time.monotonic()+4
            while job.view(True)['state'] in ACTIVE:
                self.assertLess(time.monotonic(), end)
                time.sleep(.01)
        self.assertEqual(job.view()['answer'], A+'main/3')
        self.assertEqual(app.history()[0]['kind'], 'steps')
        self.assertRaises(ValueError,app.deploy,job.id,A,True)
        self.assertRaises(ValueError,app.prepare_retry,dict(retryOf=job.id))

    def test_provider(self):
        client = OpenRouter()
        catalog = catalog_for_steps([dict(id=m, pricing=dict(prompt='0.00001', completion='0.00001'))
                                     for m in [P, A, B, C]])
        self.assertEqual(strongest(catalog), P)
        def request(path, body):
            self.assertNotIn("tools", body)
            self.assertFalse(body['plugins'][0]['enabled'])
            self.assertEqual(body['messages'][1]['name'], 'seat_001')
            return dict(model=A, usage={'cost': 0.01, 'server_tool_use': {'web_search_requests': 1}})
        client.request = request
        provider = StepProvider(client, catalog, Meter('1'))
        with self.assertRaisesRegex(ValueError, '闭卷'):
            provider(A, 'vote', [{'role':'system','content':'x'},self.council.broadcast(A, statement='y')], 'main/1')
        self.assertEqual(provider.meter.charged, Decimal('0.01'))
