"""Concurrent generation, independent checks, blind voting and explicit deployment."""

import copy
import re
import secrets
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from .demo import Demo, MOTION, OPTIONS, SEATS, SOLUTIONS, TOPIC
from .constitution import Constitution
from . import agent, evidence, factions, jev, minority
from .pricing import PriceSheet, has_weight, output_limit, require_weights, top_settings
from .limits import RequestGate
from .priority import Election
from .project import Snapshot
from .router import OpenRouter, ReplyError, command_mandate
from .steps import Council
from .step_files import FileProblem
from .step_provider import (AUX_TOKENS, PROPOSAL_TOKENS, RECOVERY_ATTEMPTS, Meter, StepProvider,
                            catalog_for_steps, money, strongest)


def field(value, limit, label, optional=False):
    if (not isinstance(value, str) or "\0" in value or len(value) > limit
            or (not optional and not value.strip())):
        raise ValueError(f"请检查{label}（最多 {limit} 个字符）")
    return value.strip()


ACTIVE = ("running", "voting", "stopping")
PANEL_SIZE = 6


def selection(data, allow_demo, catalog=()):
    demo = data.get("demo") is True
    if demo and not allow_demo:
        raise ValueError("示例模式仅能用于内置示例项目")
    models = data.get("models")
    full = data.get("allModels") is True
    if full:
        if demo or not catalog or models != list(catalog):
            raise ValueError("模型目录已更新或为空，请重新勾选使用所有模型")
        if data.get("confirmedCount") != len(models) or type(data.get("confirmedCount")) is not int:
            raise ValueError("全量模式需要确认模型数量")
    elif not isinstance(models, list) or not 1 <= len(models) <= 6:
        raise ValueError("请选择 1 至 6 个模型")
    for model in models:
        if (not isinstance(model, str) or (not full and
                (len(model) > 150 or not re.fullmatch(r"~?[\w.-]+/[\w./:+~-]+", model, re.ASCII)))
                or (demo and model not in SOLUTIONS) or (not demo and model.startswith("demo/"))):
            raise ValueError("请使用有效的模型 ID，例如 provider/model")
    if len(set(models)) != len(models):
        raise ValueError("请勿重复选择模型")
    chosen = {"demo": demo, "models": list(models), "allModels": full}
    if not demo and "maxTokens" in data:
        chosen["maxTokens"] = output_limit(data["maxTokens"])
    return chosen


def validate(data, allow_demo, catalog=()):
    return code_task(data, selection(data, allow_demo, catalog))


def code_task(data, chosen):
    demo, models = chosen["demo"], chosen["models"]
    if demo:
        data = OPTIONS | {"models": models, "voting": data.get("voting", True)}
    if data.get("new"):
        raise ValueError("模型会自动安排新文件，请刷新工作台后重试")
    checks = data.get("checks")
    if not isinstance(checks, list) or not 1 <= len(checks) <= 8:
        raise ValueError("请设置 1 至 8 项测试")
    if not all(isinstance(c, dict) for c in checks):
        raise ValueError("测试格式错误")
    return {
        **chosen, "voting": data.get("voting") is True and len(models) > 1,
        "prompt": field(data.get("prompt"), 8000, "任务描述"),
        "criteria": field(data.get("criteria", ""), 4000, "完成标准", optional=True),
        "checks": [{"name": field(c.get("name"), 60, "测试名称"),
                    "command": field(c.get("command"), 1000, "测试命令")} for c in checks],
        "files": data.get("files", []), "editable": data.get("editable", []),
        "support": data.get("support", []),
    }


def describe(exc):
    if isinstance(exc, ValueError):
        return str(exc)[:400]
    if isinstance(exc, OSError):
        return f"本地操作失败，请检查文件或 Docker 访问权限（{exc.__class__.__name__}）"
    return f"执行失败（{exc.__class__.__name__}）"


def failure(exc):
    info = {"error": describe(exc)}
    if isinstance(exc, ReplyError):
        info["replyIssue"] = exc.kind
    return info


class Job:
    def __init__(self, task, provider):
        self.lock = threading.RLock()
        self.stopped = threading.Event()
        self.task = task
        self.provider = provider
        self.id = secrets.token_hex(8)
        self.rows = [{"model": m, "state": "waiting"} for m in task["models"]]
        self.info = {
            "id": self.id, "time": datetime.now().astimezone().isoformat(timespec="seconds"),
            "task": task, "state": "running", "rows": self.rows, "recommended": None, "deployed": None,
        }
        self.configure(provider)

    def configure(self, provider):
        if isinstance(provider, OpenRouter):
            provider.constitution = self.task.get("constitution", "")
            provider.command = command_mandate(self.task)
            provider.stopped = self.stopped
            provider.report_limit = self.report_limit

    def report_limit(self, model, delay, retry):
        with self.lock:
            stats = self.info.setdefault("limits", {"hits": 0, "scheduled": 0})
            stats["hits"] += 1
            stats["scheduled"] += int(retry)
            stats.update(model=model, delay=round(delay, 1), retry=retry)

    def view(self, short=False, focus=None):
        with self.lock:
            if short:
                return {k: self.info[k] for k in ("id", "time", "state", "recommended", "deployed")} | {
                    "prompt": self.task["prompt"][:100], "count": len(self.rows), "demo": self.task["demo"],
                    "kind": self.task.get("kind", "code"), "allModels": self.task.get("allModels", False),
                    "topK": self.task.get("topK"), "topKMode": self.task.get("topKMode"),
                    "agentState": self.info.get("execution", {}).get("state"),
                    "userDecision": self.info.get("userDecision"),
                    "presidentMode": self.task.get("presidentMode", False),
                    "commandMode": self.task.get("commandMode", False),
                    "directExecution": self.task.get("directExecution", False),
                }
            if (self.task.get("allModels") or len(self.rows) > PANEL_SIZE) and "ballots" in self.info:
                # Never re-send hundreds of diffs and test logs on every progress poll.
                selected = focus or self.info["recommended"] or self.rows[0]["model"]
                rows = [row if row["model"] == selected else {
                    "model": row["model"], "state": row["state"], "score": row["score"],
                    "votes": row["votes"], "passed": row.get("passed"),
                    "error": row.get("error"),
                    "replyIssue": row.get("replyIssue"),
                    "tests": [{"passed": t["passed"]} for t in row["tests"]]
                } for row in self.rows]
                return copy.deepcopy(self.info | {"rows": rows})
            return copy.deepcopy(self.info)

    def cancel(self):
        with self.lock:
            if self.info["state"] in ACTIVE:
                self.stopped.set()
                self.info["state"] = "stopping"

    def execute(self, resume=None):
        provider = self.provider
        try:
            (resume or self.process)()
        except Exception as exc:
            with self.lock:
                self.info.update(state="failed", error=describe(exc))
        finally:
            with self.lock:
                if self.stopped.is_set():
                    for row in self.rows:
                        if row["state"] in ("waiting", "generating", "testing", "voting") or (
                                row["state"] == "error" and row.get("error") == "已停止等待模型请求"):
                            row.pop("error", None)
                            row["state"] = "cancelled"
                    self.info.update(state="cancelled", recommended=None)
                if self.provider is provider:
                    self.provider = None

    def write_proposal(self, row):
        with self.lock:
            if self.stopped.is_set():
                return
            row["state"] = "generating"
        try:
            answer = self.provider.propose(row["model"], self.task)
            title = field(answer.get("title"), 120, "提案标题")
            content = field(answer.get("content"), 4000, "提案正文")
            with self.lock:
                row.update(state="proposed", title=title, content=content)
        except Exception as exc:
            with self.lock:
                row.update(state="error", **failure(exc))


class StepJob(Job):
    """Separate, read-only task type. Never deploy or inherit old conversations."""
    def __init__(self, task, provider, catalog, root, sandbox):
        super().__init__(task, provider)
        self.meter = Meter(task["budget"])
        self.catalog = catalog
        self.snapshot = None
        rules = evidence.rules_for(task["verification"], task["k"], task["prompt"])
        if rules["mode"] == "sandbox":
            editable, readonly = rules.get("editable"), rules.get("readonly", [])
            if not isinstance(editable, list) or not editable or not isinstance(readonly, list):
                raise ValueError("请指定可修改文件，并检查只读文件列表")
            self.snapshot = Snapshot.take(root, editable + readonly, editable, rules.get("support", []))
            self.verifier = evidence.Verifier(rules, sandbox=sandbox, digest=sandbox.check(),
                                              support=self.snapshot.support)
        else:
            self.verifier = evidence.Verifier(rules)

    def view(self, short=False, focus=None):
        info = super().view(short, focus)
        if not short:
            info["meter"] = self.meter.status()
        return info

    def process(self):
        def publish(info):
            with self.lock:
                self.info["steps"] = info

        task = self.task
        calls = StepProvider(self.provider, self.catalog, self.meter, task["maxTokens"],
                             aux_tokens=task["auxTokens"], recovery_attempts=task["recoveryAttempts"])
        problem = FileProblem(self.snapshot.files, self.snapshot.editable) if self.snapshot else None
        solver = Council(task["planner"], task["models"], task["agentGroups"], calls,
                         k=task["k"], threshold=task["vetoPercent"], stopped=self.stopped, publish=publish,
                         problem=problem, verifier=self.verifier, dynamic=task["dynamicWeights"])
        state = solver.run(task["prompt"])
        with self.lock:
            if not self.stopped.is_set():
                self.info["state"] = "finished"
                for row in self.rows:
                    row["state"] = "finished"
                self.info["answer"] = state["resolution"]["answer"]
                if self.snapshot and solver.selected_problem:
                    self.info["solutionDiff"] = self.snapshot.diff(solver.selected_problem.contents)
                elif self.snapshot and state["resolution"]["state"] == "conflict":
                    self.info["alternatives"] = {
                        source: self.snapshot.diff(solver.artifacts[source].contents)
                        for source in state["resolution"]["choices"]}

    def resolve(self, source):
        with self.lock:
            decision = self.info.get("steps", {}).get("resolution", {})
            if (self.info["state"] != "finished" or decision.get("state") != "conflict"
                    or source not in self.info.get("alternatives", {})):
                raise ValueError("只能裁决尚未处理且核验通过的分支")
            steps = self.info["steps"]
            chosen = steps.get("alternatives", {}).get(source)
            if chosen is None:
                chosen = next(c for c in steps["chambers"] if c["id"] == source)
            decision.update(state="decided", source=source, answer=chosen["result"])
            self.info.update(answer=chosen["result"], solutionDiff=self.info["alternatives"][source])
            return self.view()


class Proposals(Job):
    def process(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(self.write_proposal, self.rows))
        with self.lock:
            if not self.stopped.is_set():
                if any(row["state"] == "proposed" for row in self.rows):
                    self.info["state"] = "collected"
                else:
                    self.info.update(state="failed", error="没有收到完整提案，请查看各模型的返回情况")

    def view(self, short=False, focus=None):
        if short or len(self.rows) <= 6:
            return super().view(short, focus)
        with self.lock:
            # Large panels only need one full text alongside their titles.
            selected = focus or next((r["model"] for r in self.rows if r.get("content")), None)
            rows = [r if r["model"] == selected else {k: v for k, v in r.items() if k != "content"}
                    for r in self.rows]
            return copy.deepcopy(self.info | {"rows": rows})


class Decision(Job):
    def __init__(self, task, context, provider):
        super().__init__(task, provider)
        self.context = context
        self.agent = None
        self.debate = None
        if "jev" in task:
            self.debate = jev.Debate(task, context, self.lock, self.stopped, failure)
            self.info["jev"] = self.debate.info
        if task.get("directExecution"):
            for row in self.rows:
                row["state"] = "assigned"

    def view(self, short=False, focus=None):
        if short or not self.agent:
            return super().view(short, focus)
        with self.lock:
            return copy.deepcopy(self.info | {"execution": self.agent.view(focus)})

    def cast(self, row):
        with self.lock:
            if self.stopped.is_set():
                return
            row["state"] = "voting"
        try:
            result = self.provider.decide(row["model"], self.task["prompt"], self.context)
            choice = result.get("choice")
            if choice not in ("yes", "no", "abstain"):
                raise ReplyError("format", "模型未明确同意、否决或弃权")
            reason = field(result.get("reason", ""), 1200, "表决理由", optional=True)
            with self.lock:
                row.update(state=choice, reason=reason)
        except Exception as exc:
            with self.lock:
                row.update(state="error", **failure(exc))

    def process(self):
        direct = self.task.get("directExecution")
        advisory = self.task.get("presidentMode")
        if direct:
            if self.debate:
                self.debate.phase("execution")
        elif self.debate:
            self.debate.run(self.provider, self.rows)
        else:
            with ThreadPoolExecutor(max_workers=3) as pool:
                list(pool.map(self.cast, self.rows))
        with self.lock:
            if self.stopped.is_set():
                return
            if not direct:
                threshold = self.task.get("jev", jev.DEFAULTS)["vetoPercent"]
                self.info["veto"] = jev.veto(self.rows, threshold)
            if advisory:
                self.info["userDecision"] = "pending"
            if self.agent:
                if direct:
                    self.agent.info.update(outcome="direct", state="approved")
                elif advisory:
                    self.agent.info.update(outcome=agent.outcome(self.rows, self.task["agentGroups"]),
                                           state="advisory")
                elif self.info["veto"]["challenged"]:
                    self.agent.info.update(outcome="challenged", state="challenged" if self.debate else "rejected")
                else:
                    self.agent.decide(self.rows)
            if not (self.agent and self.task.get("autoExecute") and self.agent.info["state"] == "approved"):
                self.info["state"] = "finished"
                return
            self.agent.begin()
            if isinstance(self.provider, OpenRouter):
                self.provider.max_tokens = self.agent.plan["maxTokens"]
        self.execute_agent(self.provider, self.sandbox)

    def execute_agent(self, provider, sandbox):
        try:
            digest = sandbox.check() if self.agent.plan["checks"] else None
            self.agent.execute(provider, sandbox, digest, self.lock, self.stopped, failure, self.debate)
        except Exception as exc:
            with self.lock:
                self.agent.info.update(state="failed", error=describe(exc))
        finally:
            with self.lock:
                if self.stopped.is_set():
                    self.agent.cancel()
                # The original ballot remains complete even if execution failed or stopped.
                self.info["state"] = "finished"


class Command(Decision):
    """Only approved member-authored plans can compete for the execution mandate."""

    def __init__(self, task, context, provider):
        super().__init__(task, context, provider)
        self.command = {"phase": "checking", "checks": {}}
        if "minority" in task["jev"]:
            config = task["jev"]["minority"]
            self.command["minority"] = {**config, "required": minority.threshold(config, len(self.rows)),
                                        "studies": []}
        self.passed = {}
        self.election = None
        self.info["command"] = self.command
        by_model = {row["model"]: row for row in self.rows}
        self.rows[:] = [by_model[m] for m in self.debate.order]
        for i, row in enumerate(self.rows, 1):
            row["planId"] = f"C{i}"

    def check_conflict(self, model):
        if self.stopped.is_set():
            return
        try:
            answer = self.provider.chat(model, (
                '仅核对用户命令与常驻宪法有无直接冲突。这不是投票，不得自行批准例外。'
                '只返回一个 JSON 对象，仅含字符串字段 conflict。无冲突时严格返回 {"conflict":""}。'
                '有冲突时在 conflict 中写明具体条款和冲突点，最多 400 字。禁止数组、布尔值、Markdown 或附加解释。'),
                {"stage": "check", "command": self.task["prompt"], "criteria": self.task["criteria"],
                 "scope": self.context["agent"]})
            conflict = field(answer.get("conflict"), 400, "冲突说明", optional=True)
            check = {"conflict": conflict}
        except Exception as exc:
            check = failure(exc)
        with self.lock:
            self.command["checks"][model] = check

    def process(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            if self.task["constitution"] and not self.task.get("commandException"):
                # A compliance check must not assume an exception has already been granted.
                if isinstance(self.provider, OpenRouter):
                    self.provider.command = None
                checks = self.command["checks"]
                remaining = [m for m in self.task["models"] if m not in checks]
                list(pool.map(self.check_conflict, remaining))
                with self.lock:
                    if self.stopped.is_set():
                        return
                    if any(c.get("conflict") or "error" in c for c in checks.values()):
                        self.command["phase"] = "conflict"
                        self.command["canRecheck"] = not self.task["demo"] and any("error" in c for c in checks.values())
                        self.agent.info["state"] = "conflict"
                        self.info.update(state="finished", userDecision="pending")
                        return
                self.configure(self.provider)
            with self.lock:
                self.command["phase"] = "proposing"
            list(pool.map(self.write_proposal, self.rows))

        # Finish collecting all proposals before the first independent discussion.
        for proposal in self.rows:
            if self.stopped.is_set():
                return
            if proposal["state"] != "proposed":
                continue
            plan = {"id": proposal["planId"], "kind": "commandPlan",
                    "title": proposal["title"], "content": proposal["content"]}
            seats = [{"model": m, "state": "waiting"} for m in self.task["models"]]
            with self.lock:
                self.command.update(phase="voting", current=plan["id"], seats=seats)
            topic = self.debate.run(self.provider, seats, plan)
            with self.lock:
                if self.stopped.is_set():
                    return
                if topic["challenged"]:
                    continue
                if topic["result"]["outcome"] == "yes":
                    self.passed[plan["id"]] = (plan, seats)
                if "minority" not in self.command or not topic["rounds"][-1]["no"]:
                    continue
                study = minority.Study(self.debate, self.command["minority"], topic)
                self.command["minority"]["studies"].append(study.info)
                self.command["phase"] = "minority"
            study.run(self.provider, plan)
        with self.lock:
            if self.stopped.is_set():
                return
            if not self.passed:
                self.command.update(phase="unresolved")
                self.agent.info.update(state="unresolved", error="没有提案满足否决阈值和双多数要求，未启动执行。")
                self.info["state"] = "finished"
                return
            self.election = Election(self.debate, [plan for plan, _ in self.passed.values()], agent.weight)
            self.command["ranking"] = self.election.info
            self.command.pop("current", None)
            self.command.pop("seats", None)
        self.rank_plans()

    def rank_plans(self):
        with self.lock:
            self.command["phase"] = "ranking"
        self.election.collect(self.provider)
        with self.lock:
            if self.stopped.is_set():
                return
            result = self.election.info
            if result["state"] != "selected":
                self.command["phase"] = result["state"]
                self.agent.info["state"] = result["state"]
                self.info["state"] = "finished"
                return
            key = result["winner"]
            plan, seats = self.passed[key]
            self.task["approvedPlan"] = plan
            self.context["approvedPlan"] = plan
            self.command.update(phase="approved", selected=key, current=key, seats=seats)
            self.agent.info.update(state="approved", outcome="yes")
            if not self.task["autoExecute"]:
                self.info.update(state="finished", userDecision="pending")
                return
            if self.constitution.read()["revision"] != self.task["constitutionRevision"]:
                raise ValueError("项目宪法已更新，未启动执行，请重新发出命令")
            self.agent.begin()
            self.command["phase"] = "executing"
            if isinstance(self.provider, OpenRouter):
                self.provider.max_tokens = self.agent.plan["maxTokens"]
        self.execute_agent(self.provider, self.sandbox)


class Run(Job):
    def __init__(self, task, snapshot, sandbox, digest, provider):
        super().__init__(task, provider)
        self.snapshot = snapshot
        self.sandbox = sandbox
        self.digest = digest
        self.changes = {}
        for row in self.rows:
            row.update(tests=[], score=None, votes=0)
        self.info.update(ballots=[], image=sandbox.image, digest=digest)

    def evaluate(self, row):
        model = row["model"]
        try:
            with self.lock:
                if self.stopped.is_set():
                    return
                row["state"] = "generating"
            result = self.provider.generate(model, self.task, self.snapshot)
            changes = self.snapshot.changes(result.get("files"))
            with self.lock:
                self.changes[model] = changes
                row.update(state="testing", summary=str(result.get("summary", ""))[:600],
                           diff=self.snapshot.diff(changes), paths=list(changes))
            inputs = self.snapshot.support | self.snapshot.files | changes
            for check in self.task["checks"]:
                if self.stopped.is_set():
                    return
                outcome = self.sandbox.run(self.digest, inputs, check["command"])
                with self.lock:
                    row["tests"].append(check | outcome)
            with self.lock:
                row.update(state="tested", passed=sum(t["passed"] for t in row["tests"]))
        except Exception as exc:
            with self.lock:
                row.update(state="error", **failure(exc))

    def vote(self, eligible, judge):
        if self.stopped.is_set():
            return
        order = list(eligible)
        secrets.SystemRandom().shuffle(order)
        labels = {chr(65 + index): row for index, row in enumerate(order)}
        choices = [{"id": label, "diff": row["diff"],
                    "tests": [test["passed"] for test in row["tests"]]}
                   for label, row in labels.items()]
        try:
            answer = self.provider.vote(judge, self.task, choices)
            if answer.get("choice") not in labels:
                raise ValueError("未选择有效方案")
            winner = labels[answer["choice"]]
            reason = field(answer.get("reason"), 1200, "投票理由")
            with self.lock:
                winner["votes"] += 1
                self.info["ballots"].append({"judge": judge, "winner": winner["model"], "reason": reason})
        except Exception as exc:
            with self.lock:
                self.info["ballots"].append({"judge": judge, **failure(exc)})

    def process(self):
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(self.evaluate, self.rows))
            tested = [row for row in self.rows if row["state"] == "tested"]
            eligible = [row for row in tested if row["passed"] > 0]
            if self.task["voting"] and len(eligible) >= 2:
                with self.lock:
                    if self.stopped.is_set():
                        return
                    self.info["state"] = "voting"
                # Deal a shuffled cycle. Each candidate's exposure differs by at most one.
                order = list(eligible)
                secrets.SystemRandom().shuffle(order)
                n = len(order)
                size = min(n, PANEL_SIZE)
                panels = ([order[(i * size + j) % n] for j in range(size)] for i in range(len(self.rows)))
                list(pool.map(self.vote, panels, self.task["models"]))
        with self.lock:
            if self.stopped.is_set():
                return
            votes = sum(row["votes"] for row in tested)
            for row in tested:
                share = row["passed"] / len(self.task["checks"])
                score = 80 * share + 20 * row["votes"] / votes if votes else 100 * share
                row.update(score=round(score, 2), state="scored")
            if eligible:
                winner = max(eligible, key=lambda r: (r["score"], r["passed"]))
                self.info.update(state="ready", recommended=winner["model"])
            else:
                self.info.update(state="failed", error="没有候选方案通过至少一项测试，无法部署")

    def deploy(self, model, confirm):
        with self.lock:
            if self.info["state"] != "ready" or confirm is not True:
                raise ValueError("评测尚未就绪、已经部署或缺少确认")
            if not any(row["model"] == model and row.get("passed", 0) for row in self.rows):
                raise ValueError("只能部署本次评测中通过至少一项测试的方案")
            self.snapshot.deploy(self.changes[model])
            self.info.update(state="deployed", deployed=model)


class Workbench:
    def __init__(self, root, sandbox, key="", allow_demo=False, *, constitution_db=None):
        self.root = root
        self.constitution = Constitution(root, constitution_db)
        self.sandbox = sandbox
        self.key = key
        self.allow_demo = allow_demo
        self.runs = {}
        self.catalog = ()
        self.json_models = frozenset()
        self.schema_models = frozenset()
        self.prices = PriceSheet()
        self.classifying = False
        self.gate = RequestGate()
        self.lock = threading.RLock()

    def models(self):
        directory = OpenRouter()
        models = directory.models()
        if not models:
            raise ValueError("模型目录为空，请稍后重试")
        with self.lock:
            self.catalog = tuple(models)
            self.json_models = directory.json_models
            self.schema_models = directory.schema_models
        return models

    def client(self, max_tokens):
        # Reuse the directory already fetched for selection or pricing. Do not
        # make an additional network call for manually entered or unknown IDs.
        supported = self.prices.json_models
        schemas = self.prices.schema_models
        return OpenRouter(self.key, max_tokens=max_tokens, gate=self.gate,
                          json_models=self.json_models if supported is None else supported,
                          schema_models=self.schema_models if schemas is None else schemas)

    def get(self, run_id):
        with self.lock:
            if run_id not in self.runs:
                raise ValueError("评测记录不存在或已过期")
            return self.runs[run_id]

    def history(self):
        with self.lock:
            return [run.view(short=True) for run in reversed(self.runs.values())]

    def save_constitution(self, data):
        if data.get("confirm") is not True:
            raise ValueError("请确认保存项目宪法")
        text = field(data.get("text"), 8000, "项目宪法", optional=data.get("clear") is True)
        if data.get("clear") is True and text:
            raise ValueError("清空宪法时不能同时提交新内容")
        with self.lock:
            return self.constitution.write(text, data.get("revision"))

    def advice_action(self, data):
        """Only the user can enact a proposed requirement or dismiss an advisory vote."""
        with self.lock:
            run = self.get(field(data.get("id"), 64, "咨询编号"))
            with run.lock:
                if (data.get("confirm") is not True or not run.task.get("presidentMode")
                        or run.info["state"] != "finished" or run.info.get("userDecision") != "pending"):
                    raise ValueError("请确认尚未处理的总统模式咨询")
                if data.get("choice") == "dismiss":
                    if run.agent:
                        run.agent.info["state"] = "dismissed"
                elif data.get("choice") == "adopt" and not run.agent and not run.task["demo"]:
                    self.constitution.write(run.task["prompt"], run.task["constitutionRevision"])
                else:
                    raise ValueError("请确认需要采用的需求或放弃本次建议")
                run.info["userDecision"] = data["choice"]
                return run.view()

    def statement_task(self, data, source, chosen):
        """Resolve the actual text locally. Never trust client-supplied quotations."""
        run = self.get(source["id"])
        author, kind = source.get("model"), source.get("type")
        if run.task["demo"] != chosen["demo"] or run.info["state"] in ACTIVE:
            raise ValueError("请在同一模式下选择已结束的任务")
        row = next((r for r in run.rows if r["model"] == author), None)
        if not row:
            raise ValueError("找不到对应的发言模型")
        if kind == "proposal" and isinstance(run, Proposals) and row["state"] == "proposed":
            title, content = row["title"], row["content"]
            question = f"是否采纳提案「{title}」？"
        elif kind == "speech" and isinstance(run, Decision) and row["state"] in ("yes", "no", "abstain"):
            title, content = "议会发言", row.get("reason")
            question = "是否赞同这段议会发言中的观点？"
        elif kind == "summary" and isinstance(run, Run):
            title, content = "方案说明", row.get("summary")
            question = "是否赞同这份方案说明中的建议？"
        elif kind == "ballot" and isinstance(run, Run):
            title = "评审理由"
            content = next((b["reason"] for b in run.info["ballots"]
                            if b["judge"] == author and b.get("winner")), None)
            question = "是否赞同这段评审理由中的观点？"
        else:
            raise ValueError("原任务没有对应的提案或发言")
        if not content or not content.strip():
            raise ValueError("这段发言没有可供表决的内容")
        exclude = data.get("excludeAuthor", True)
        if type(exclude) is not bool or (exclude and author in chosen["models"]):
            raise ValueError("已启用回避，请从表决名单中移除发言模型")
        statement = {"title": title, "content": content, "topic": run.task["prompt"],
                     "background": run.task.get("criteria", "")}
        criteria = field(data.get("criteria", ""), 4000, "表决要求", optional=True)
        task = chosen | {"kind": "decision", "prompt": question, "statement": statement,
                         "criteria": criteria, "excludeAuthor": exclude,
                         "source": {"id": run.id, "model": author, "type": kind}}
        return task, {"statement": statement, "criteria": criteria}

    def decision_task(self, data, chosen):
        source = data.get("source")
        demo = data.get("demo") is True
        if demo and source is None:
            if not self.allow_demo or data.get("allModels"):
                raise ValueError("示例议题不可使用线上模型")
            task = {"demo": True, "allModels": False, "models": SEATS, "prompt": MOTION}
            context = {}
        else:
            task = chosen
            if source is None:
                task["prompt"] = field(data.get("prompt"), 8000, "议题")
                task["criteria"] = field(data.get("criteria", ""), 4000, "议题背景", optional=True)
                context = {"background": task["criteria"]}
            else:
                if not isinstance(source, dict) or not isinstance(source.get("id"), str):
                    raise ValueError("缺少原评测")
                if "type" in source:
                    return self.statement_task(data, source, chosen)
                run = self.get(source["id"])
                if (not isinstance(run, Run) or run.info["state"] not in ("ready", "deployed")
                        or run.task["demo"] != demo):
                    raise ValueError("请选择同一模式下已完成评测的代码方案")
                row = next((r for r in run.rows if r["model"] == source.get("model")), None)
                if not row or row["state"] != "scored":
                    raise ValueError("候选方案不存在或未评分")
                task["source"] = {"id": run.id, "model": row["model"]}
                task["prompt"] = "是否采用该代码方案完成以下任务？\n" + run.task["prompt"]
                context = {"criteria": run.task["criteria"], "diff": row["diff"],
                           "tests": [{"name": t["name"], "passed": t["passed"]} for t in row["tests"]]}
                if data.get("criteria"):
                    task["criteria"] = field(data["criteria"], 4000, "复议补充要求")
                    context["reviewCriteria"] = task["criteria"]
        return task | {"kind": "decision"}, context

    def prepare(self, data):
        task, context = self._prepare(data)
        president = data.get("presidentMode", False)
        if type(president) is not bool:
            raise ValueError("总统模式必须明确开启或关闭")
        is_user = task.get("kind") == "decision" and "source" not in task
        command = data.get("commandMode", False)
        if type(command) is not bool or (command and (not is_user or president or "agent" not in task)):
            raise ValueError("命令模式仅适用于用户直接发出的文件夹任务，不能与总统模式或已有方案混用")
        if president and not is_user:
            raise ValueError("总统模式只能咨询用户需求，不能用于模型方案")
        if is_user:
            if not president and "agent" not in task:
                raise ValueError("用户需求默认保存为项目宪法。只有开启总统模式才可交议会咨询")
            task["presidentMode"] = president
            task["directExecution"] = not (president or command)
            if command:
                task["commandMode"] = True
                context["commandMode"] = True
            if president:
                context["advisory"] = True
        current = self.constitution.read()
        if data.get("constitutionRevision", current["revision"]) != current["revision"]:
            raise ValueError("项目宪法已更新，请重新载入并核对需求")
        task["constitutionRevision"] = current["revision"]
        task["constitution"] = current["text"]
        if "jev" in data or command:
            if task.get("kind") != "decision":
                raise ValueError("Jev 仅用于议会表决")
            task["jev"] = jev.settings(data.get("jev", {}))
            if "minority" in task["jev"] and not command:
                raise ValueError("少数派独立研究仅适用于命令模式的提案讨论")
            if "minority" in task["jev"] and task["demo"]:
                # The original three-seat command example cannot have a two-seat minority.
                task["models"] = SEATS[:5]
        return task, context

    def step_directory(self):
        catalog = catalog_for_steps(self.prices.catalog())
        planner = strongest(catalog)
        return {"planner": planner, "models": sorted((m for m in catalog if m != planner),
                                                     key=agent.weight, reverse=True)}

    def resolve_steps(self, data):
        run = self.get(field(data.get("id"), 64, "任务编号"))
        if not isinstance(run, StepJob) or data.get("confirm") is not True:
            raise ValueError("请确认要采用的多步求解结果")
        return run.resolve(field(data.get("source"), 64, "分支编号"))

    def _prepare_steps(self, data):
        if data.get("confirm") is not True or set(data) - {
            "kind", "confirm", "prompt", "planner", "models", "agentGroups", "constitutionRevision",
            "budget", "k", "maxTokens", "auxTokens", "recoveryAttempts", "vetoPercent", "verification", "dynamicWeights"
        }:
            raise ValueError("请确认多步求解名单与预算，不可混用执行授权或其他模式")
        catalog = catalog_for_steps(self.prices.catalog())
        planner = strongest(catalog)
        if data.get("planner") != planner:
            raise ValueError("拆题模型已变更，请重新打开多步求解")
        models = data.get("models")
        if (not isinstance(models, list) or not 2 <= len(models) <= 100
                or any(not isinstance(m, str) or m not in catalog or m == planner for m in models)
                or len(set(models)) != len(models)):
            raise ValueError("请选择 2 至 100 名不同的有权重议员，拆题模型不参与")
        k, threshold = data.get("k", 3), data.get("vetoPercent", 50)
        if type(k) is not int or not 2 <= k <= 20 or type(threshold) is not int or not 0 <= threshold <= 100:
            raise ValueError("步骤数应为 2 至 20，否决率应为 0 至 100")
        budget = money(data.get("budget"))
        dynamic = data.get("dynamicWeights", True)
        if type(dynamic) is not bool:
            raise ValueError("请明确选择是否启用动态票权")
        if not 0 < budget <= 10000:
            raise ValueError("预算须大于 0 且不超过 10,000 美元")
        tokens = output_limit(data.get("maxTokens", PROPOSAL_TOKENS))
        aux_tokens = output_limit(data.get("auxTokens", min(tokens, AUX_TOKENS)))
        retries = data.get("recoveryAttempts", RECOVERY_ATTEMPTS)
        if type(retries) is not int or not 0 <= retries <= RECOVERY_ATTEMPTS:
            raise ValueError("截断后追加请求次数须为 0 至 2 次")
        task = dict(kind="steps", demo=False, allModels=False, planner=planner, models=models,
                    verification=data.get("verification", {}), dynamicWeights=dynamic,
                    agentGroups=agent.roster(models, data.get("agentGroups"), False),
                    prompt=field(data.get("prompt"), 8000, "问题"), k=k, vetoPercent=threshold,
                    budget=str(budget), maxTokens=tokens, auxTokens=aux_tokens, recoveryAttempts=retries)
        return task, catalog

    def _prepare(self, data):
        kind = data.get("kind", "code")
        if kind == "steps":
            return self._prepare_steps(data)
        if kind not in ("code", "decision", "proposals"):
            raise ValueError("未知任务类型")
        if data.get("extraModels") and "topK" not in data:
            raise ValueError("请先启用 Top K 再追加模型")
        demo = data.get("demo") is True
        source = data.get("source") if kind == "decision" else None
        statement = isinstance(source, dict) and "type" in source
        if "agent" in data:
            if kind != "decision" or (source is not None and not statement):
                raise ValueError("请通过独立议题或提案发起 Agent 任务")
            if demo:
                if not self.allow_demo or source is not None or "topK" in data or data.get("allModels"):
                    raise ValueError("Agent 示例仅可在内置示例项目中使用")
                plan = agent.settings({}, demo=True)
                task = {"kind": "decision", "demo": True, "allModels": False, "models": OPTIONS["models"],
                        "prompt": OPTIONS["prompt"], "criteria": OPTIONS["criteria"], "agent": plan}
                return task, {"background": task["criteria"], "agent": agent.scope(plan)}
        exclude = source.get("model") if statement and data.get("excludeAuthor", True) else None
        council = kind in ("decision", "proposals") and not demo
        if "topK" in data:
            chosen = top_settings(data)
            if council:
                require_weights(chosen["extraModels"])
        elif demo and (kind == "proposals" or statement):
            if not self.allow_demo or data.get("allModels"):
                raise ValueError("只能在示例项目中使用模拟提案与表决")
            models = SEATS if statement else OPTIONS["models"]
            chosen = {"demo": True, "models": [m for m in models if m != exclude], "allModels": False}
        elif kind == "decision" and demo and source is None:
            return self.decision_task(data, None)
        else:
            catalog = self.catalog
            if council and data.get("allModels"):
                catalog = [m for m in catalog if m != exclude and has_weight(m)]
                if not catalog:
                    raise ValueError("当前目录没有符合条件的有权重模型，请刷新模型目录")
            chosen = selection(data, self.allow_demo, catalog)
            if council:
                require_weights(chosen["models"])
        if kind == "proposals":
            prompt = TOPIC if demo else field(data.get("prompt"), 8000, "提案主题")
            criteria = "" if demo else field(data.get("criteria", ""), 4000, "提案要求", optional=True)
            return chosen | {"kind": kind, "prompt": prompt, "criteria": criteria}, None
        if kind == "decision":
            task, context = self.decision_task(data, chosen)
            if "agent" in data:
                plan = agent.settings(data["agent"])
                task["agent"] = plan
                context["agent"] = agent.scope(plan)
            return task, context
        task = code_task(data, chosen)
        return task, Snapshot.take(self.root, task["files"], task["editable"], task["support"])

    def estimate(self, data):
        if "topK" not in data:
            raise ValueError("请填写 Top K 模型数量")
        task, context = self.prepare(data)
        if "agent" in task:
            snapshot = agent.snapshot(self.root, task["agent"])
            if task.get("directExecution"):
                context = snapshot
        return self.prices.estimate(task, context)

    def prepare_retry(self, data):
        previous = self.get(field(data.get("retryOf"), 64, "原任务编号"))
        if isinstance(previous, StepJob):
            raise ValueError("多步求解不能跨分支单独补票")
        if previous.task.get("constitutionRevision") != self.constitution.read()["revision"]:
            raise ValueError("项目宪法已更新，请重新发起任务")
        if previous.task.get("presidentMode") and previous.info.get("userDecision") != "pending":
            raise ValueError("这次咨询已结束，请重新发起总统模式咨询")
        if "jev" in previous.task:
            raise ValueError("Jev 复议须保留完整议题并重新表决，不能单席补票")
        if "agent" in previous.task or "agent" in data:
            raise ValueError("Agent 任务请按完整授权范围重新表决，不能用补试代替原决议")
        if previous.task["demo"] or previous.info["state"] in ACTIVE or data.get("demo"):
            raise ValueError("只能补试已结束的线上任务")
        selected = selection({"models": data.get("models")}, False)["models"]
        if previous.task.get("kind") in ("decision", "proposals"):
            require_weights(selected)
        limited = {r["model"] for r in previous.rows if r.get("state") == "error"
                   and r.get("error", "").startswith("OpenRouter HTTP 429")}
        if not set(selected) <= limited:
            raise ValueError("只能补试原任务中受到限流的模型")
        task = {k: v for k, v in previous.task.items()
                if k not in ("estimate", "topK", "topKMode", "extraModels", "paidOnly")}
        task.update(models=selected, allModels=False, retryOf=previous.id)
        if isinstance(previous, Run):
            task["voting"] = False
            fresh = Snapshot.take(self.root, task["files"], task["editable"], task["support"])
            if fresh.files != previous.snapshot.files or fresh.support != previous.snapshot.support:
                raise ValueError("项目文件已变更，请新建评测")
            return task, fresh
        return task, getattr(previous, "context", None)

    def classify(self, data):
        confirmed = data.get("confirm") is True
        judge = data.get("judge")
        quote, parts = factions.inputs(self.prices.catalog(confirm=confirmed), judge, data.get("models"))
        if not confirmed:
            return quote
        if quote["quote"] != data.get("quote"):
            raise ValueError("判别模型、名单或价格已改变，请重新估价")
        with self.lock:
            if not self.key:
                raise ValueError("请先配置 OpenRouter API 密钥")
            if self.classifying or any(r.view(True)["state"] in ACTIVE for r in self.runs.values()):
                raise ValueError("请等待当前任务完成")
            self.classifying = True
            client = self.client(factions.OUTPUT_LIMIT)
        try:
            return {"assignments": factions.classify(client, judge, parts)}
        finally:
            with self.lock:
                self.classifying = False

    def start(self, data):
        with self.lock:
            if self.classifying or any(r.view(True)["state"] in ACTIVE for r in self.runs.values()):
                raise ValueError("请等待当前任务完成")
            demo = data.get("demo") is True
            if not demo and not self.key:
                raise ValueError("请先配置 OpenRouter API 密钥")
            task, context = self.prepare_retry(data) if "retryOf" in data else self.prepare(data)
            original = agent.snapshot(self.root, task["agent"]) if "agent" in task else None
            if "topK" in task:
                estimate = self.prices.estimate(task, original if task.get("directExecution") else context, confirm=True)
                selected = [row["model"] for row in estimate["items"]]
                if data.get("quoteId") != estimate["quoteId"] or data.get("models") != selected:
                    raise ValueError("任务、排序、模型名单或价格已变化，请重新估价并确认")
                task.update(models=selected, estimate=estimate)
            provider = Demo() if demo else self.client(task.get("maxTokens"))
            if task.get("kind") == "steps":
                run = StepJob(task, provider, context, self.root, self.sandbox)
            elif task.get("kind") == "proposals":
                run = Proposals(task, provider)
            elif task.get("kind") == "decision":
                if "jev" in task:
                    if ("agent" in task and not task.get("presidentMode") and not task.get("commandMode") and not demo
                            and data.get("autoExecute") is not True):
                        raise ValueError("请先确认通过后自动执行的范围、测试与模型调用")
                    task["agentGroups"] = jev.groups_for(task, data.get("agentGroups"))
                if "agent" in task:
                    task["autoExecute"] = not task.get("presidentMode") and (
                        data.get("autoExecute") is True or (demo and "jev" in task))
                run = (Command if task.get("commandMode") else Decision)(task, context, provider)
                if "agent" in task:
                    if "jev" not in task:
                        task["agentGroups"] = agent.roster(task["models"], data.get("agentGroups"), demo)
                    run.sandbox = self.sandbox
                    run.constitution = self.constitution
                    run.agent = agent.Session(self.root, task, original)
                    run.info["execution"] = run.agent.info
            else:
                digest = self.sandbox.check()
                run = Run(task, context, self.sandbox, digest, provider)
            self.runs[run.id] = run
            while len(self.runs) > 20 or sum(len(r.rows) for r in self.runs.values()) > 2000:
                if len(self.runs) == 1:
                    break
                del self.runs[next(iter(self.runs))]
            threading.Thread(target=run.execute, daemon=True).start()
            return run.view()

    def resume_ranking(self, run, data):
        session = run.agent
        stage = data.get("stage")
        if stage == "command" and isinstance(run, Command):
            election = run.election
            status = run.command["phase"]
            limit = run.task.get("maxTokens")
        elif stage == "final":
            election = session.election
            status = session.info["state"]
            limit = session.plan["maxTokens"]
        else:
            raise ValueError("请选择命令提案或代码终选的排名")
        expected = "rankTie" if data["action"] == "chooseRank" else "needsRanks"
        if not election or status != expected or election.info["state"] != expected:
            raise ValueError("当前排名不需要此操作，请刷新核对")
        if self.constitution.read()["revision"] != run.task["constitutionRevision"]:
            raise ValueError("项目宪法已更新，请重新核对任务")
        session.verify()
        if not run.task["demo"] and not self.key and (expected == "needsRanks" or (
                stage == "command" and run.task["autoExecute"])):
            raise ValueError("请先配置 OpenRouter API 密钥")
        if expected == "rankTie":
            election.choose(data.get("choice"))
        run.provider = Demo() if run.task["demo"] else self.client(limit)
        run.configure(run.provider)
        run.info["state"] = "running"
        if stage == "command":
            run.command["phase"] = "ranking"
            resume = run.rank_plans
        else:
            session.info["state"] = "ranking"
            def resume():
                session.rank_options(run.provider, run.lock, run.stopped)
                with run.lock:
                    run.info["state"] = "finished"
        threading.Thread(target=run.execute, args=(resume,), daemon=True).start()

    def agent_action(self, data):
        with self.lock:
            run = self.get(field(data.get("id"), 64, "原决议编号"))
            if not isinstance(run, Decision) or not run.agent or data.get("confirm") is not True:
                raise ValueError("请在已表决的 Agent 任务中确认操作")
            if self.classifying or any(r.view(True)["state"] in ACTIVE for r in self.runs.values()):
                raise ValueError("请等待当前任务完成")
            with run.lock:
                if run.info["state"] != "finished":
                    raise ValueError("原表决尚未完成或已中止")
                session = run.agent
                action = data.get("action")
                if action in ("chooseRank", "retryRank"):
                    self.resume_ranking(run, data)
                elif isinstance(run, Command) and action in ("exception", "dismiss", "recheck"):
                    if run.info.get("userDecision") != "pending" or run.command["phase"] not in ("conflict", "approved"):
                        raise ValueError("该命令当前无需裁决")
                    if action == "dismiss":
                        run.command.pop("canRecheck", None)
                        run.command["phase"] = "dismissed"
                        run.info["userDecision"] = "dismiss"
                        session.info["state"] = "dismissed"
                    else:
                        if run.command["phase"] != "conflict":
                            raise ValueError("没有待确认的宪法例外")
                        if run.task["constitutionRevision"] != self.constitution.read()["revision"]:
                            raise ValueError("项目宪法已更新，请重新发出命令")
                        if not run.task["demo"] and not self.key:
                            raise ValueError("请先配置 OpenRouter API 密钥")
                        if action == "recheck":
                            if not run.command.get("canRecheck"):
                                raise ValueError("没有需要重试的失败核对")
                            # A confirmed conflict must survive retries of other seats.
                            run.command["checks"] = {m: c for m, c in run.command["checks"].items()
                                                     if "error" not in c}
                            run.command["phase"] = "checking"
                        else:
                            run.task["commandException"] = True
                            run.command["phase"] = "proposing"
                        run.command.pop("canRecheck", None)
                        run.info.pop("userDecision")
                        run.info["state"] = "running"
                        session.info["state"] = "pending"
                        run.provider = Demo() if run.task["demo"] else self.client(run.task.get("maxTokens"))
                        if isinstance(run.provider, OpenRouter):
                            run.provider.retry_checks = action == "recheck"
                        run.configure(run.provider)
                        threading.Thread(target=run.execute, daemon=True).start()
                elif action == "rule":
                    session.rule(data.get("choice"), field(data.get("reason"), 1200, "裁决理由"))
                elif action == "resolve":
                    session.resolve(data.get("choice"), field(data.get("reason"), 1200, "终选裁决理由"))
                elif action == "apply":
                    session.apply(data.get("previewId"))
                elif action == "start":
                    if isinstance(run, Command) and (not run.task.get("approvedPlan")
                            or run.command["phase"] not in ("approved", "executing")):
                        raise ValueError("仅可下令执行已获通过的提案")
                    if not run.task["demo"] and not self.key:
                        raise ValueError("请先配置 OpenRouter API 密钥")
                    if run.task["constitutionRevision"] != self.constitution.read()["revision"]:
                        raise ValueError("项目宪法已更新，请重新核对任务和执行范围")
                    session.begin()
                    if isinstance(run, Command):
                        run.command["phase"] = "executing"
                    if isinstance(run, Command) or run.task.get("presidentMode"):
                        run.info["userDecision"] = "continue"
                    run.stopped.clear()
                    provider = Demo() if run.task["demo"] else self.client(session.plan["maxTokens"])
                    run.configure(provider)
                    run.info["state"] = "running"
                    threading.Thread(target=run.execute_agent, args=(provider, self.sandbox), daemon=True).start()
                else:
                    raise ValueError("不支持的 Agent 操作")
                return run.view()

    def deploy(self, run_id, model, confirm):
        with self.lock:
            run = self.get(run_id)
            if not isinstance(run, Run):
                raise ValueError("表决记录不能直接部署")
            run.deploy(model, confirm)
            return run.view(focus=model)
