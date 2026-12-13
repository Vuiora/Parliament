"""Objective checks for multi-step councils. No verifier instructions go to the models."""
import ast
import hashlib
import json
import re
from copy import deepcopy
from subprocess import TimeoutExpired
from threading import BoundedSemaphore

from . import agent
from .router import unique_fields


def _bounded(value):
    if value.bit_length() > 4096:
        raise ValueError("整数超出核验范围")
    return value


def _integer(node):
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return _bounded(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        n = _integer(node.operand)
        return -n if isinstance(node.op, ast.USub) else n
    if not isinstance(node, ast.BinOp):
        raise ValueError("不支持的整数表达式")
    op, left, right = node.op, node.left, _integer(node.right)
    if isinstance(op, ast.Mod):
        if right <= 0:
            raise ValueError("模数须为正数")
        if isinstance(left, ast.BinOp) and isinstance(left.op, ast.Pow):
            power = _integer(left.right)
            if power < 0 or power.bit_length() > 512 or right.bit_length() > 1024:
                raise ValueError("模幂超出核验范围")
            return pow(_integer(left.left), power, right)
        return _integer(left) % right
    a = _integer(left)
    if isinstance(op, ast.Pow) and 0 <= right <= 4096 and max(0, a.bit_length()-1) * right <= 4096:
        return _bounded(a**right)
    if isinstance(op, ast.Mult):
        return _bounded(a * right)
    if isinstance(op, ast.Add):
        return _bounded(a + right)
    if isinstance(op, ast.Sub):
        return _bounded(a - right)
    if isinstance(op, ast.Div) and right and a % right == 0:
        return a // right
    raise ValueError("不支持的运算或除法结果不是整数")


def integer(expr):
    """Parse a bounded integer expression without evaluating arbitrary Python."""
    if not isinstance(expr, str) or len(expr) > 1200:
        raise ValueError("整数表达式过长")
    value = expr.strip().strip("$").strip().replace("−", "-").replace("×", "*").replace("·", "*")
    value = value.replace(r"\cdot", "*").replace(r"\times", "*").replace(r"\bmod", "mod")
    value = re.sub(r"(?<![\d,])\d{1,3}(?:,\d{3})+(?![\d,])", lambda m: m[0].replace(",", ""), value)
    value = re.sub(r"\(\s*mod\s+([^()]+)\)\s*$", r" mod (\1)", value)
    if "mod" in value:
        parts = value.split("mod")
        if len(parts) != 2 or any(not part.strip() for part in parts):
            raise ValueError("取模表达式无效")
        value = f"({parts[0]}) % ({parts[1]})"
    value = value.replace("^", "**").replace("{", "(").replace("}", ")")
    if (not re.fullmatch(r"[\d +*/%()-]+", value, re.ASCII) or value.count("(") > 48
            or len(re.findall(r"\d+|\S", value)) > 160):
        raise ValueError("请使用整数、括号、加减乘除、幂或取模")
    try:
        tree = ast.parse(value, mode="eval")
        return _integer(tree.body)
    except (SyntaxError, RecursionError, ArithmeticError, ValueError):
        raise ValueError("整数表达式无效或超出核验范围") from None


def _answer_value(value):
    value = value.strip().removesuffix(".").strip()
    value = re.sub(r"^[A-Za-z]\([^()=≡]+\)\s*≡\s*", "", value)
    # Validate a signed residue annotation too. Never discard a conflicting second value.
    residue = re.fullmatch(r"(.+?)\s*\(equivalently\s+([−+-]?\d+)\s+mod\s+([a-z])\)", value, re.I)
    if residue:
        expression, offset, _ = residue.groups()
        parts = re.fullmatch(r"(.+?)\s*[-−]\s*(\d+)", expression)
        if not parts or integer(offset) != -integer(parts[2]):
            raise ValueError("余数表示不一致")
        modulus = integer(parts[1])
        if modulus <= 0 or integer(expression) != integer(offset) % modulus:
            raise ValueError("余数表示不一致")
        value = expression
    return integer(value)


def answer_integer(result):
    # Use the explicit final answer, never a coincidental number in the reasoning.
    if result.lstrip().startswith('{"'):
        try:
            obj = json.loads(result, object_pairs_hook=unique_fields)
        except RecursionError:
            raise ValueError("答案格式无效") from None
        if isinstance(obj, dict) and set(obj) <= {"Explanation", "Answer", "Confidence"} and "Answer" in obj:
            return integer(str(obj["Answer"]))
    result = result.replace(r"\n", "\n")
    marked = re.split(r"(?i)(?<!\w)(?:answer|最终答案|答案)\s*[:：]", result)[1:]
    if not marked:
        return _answer_value(result)
    values = set()
    for field in marked:
        line = field.strip().partition("\n")[0]
        line = re.sub(r"\s+Confidence:\s*\d{1,3}%\s*$", "", line, flags=re.I)
        values.add(_answer_value(line))
    if len(values) != 1:
        raise ValueError("答案不唯一")
    return values.pop()


def rules_for(raw, k, question):
    """Only the user or trusted host defines a target. Never infer one from a proposal."""
    if not isinstance(raw, dict) or set(raw) - {"mode", "rules", "editable", "readonly", "support", "confirmSandbox"}:
        raise ValueError("请检查核验设置")
    mode = raw.get("mode", "auto")
    if mode == "auto" and set(raw) <= {"mode"}:
        try:
            integer(question)
        except ValueError:
            return {"mode": "none", "rules": {}}
        return {"mode": "integer", "rules": {str(k): question}}
    if mode not in ("integer", "sandbox") or (mode == "integer" and set(raw) - {"mode", "rules"}):
        raise ValueError("请选择整数核验或沙箱核验")
    if mode == "sandbox" and raw.get("confirmSandbox") is not True:
        raise ValueError("请确认沙箱检查范围")
    rules = raw.get("rules")
    if not isinstance(rules, dict) or not rules or not rules.keys() <= {str(i) for i in range(1, k+1)}:
        raise ValueError("请为需要核验的步骤指定检查，步骤编号不能超过 K")
    for step, rule in rules.items():
        if not isinstance(rule, str) or not rule.strip() or "\0" in rule or len(rule) > 1000:
            raise ValueError("每步核验规则须为 1 至 1000 个字符")
        if mode == "integer":
            integer(rule)
    return dict(raw)


class Verifier:
    """Checks are local. Only pass, fail or unknown and non-sensitive metrics are published."""
    def __init__(self, settings, *, sandbox=None, digest=None, support=None):
        self.mode, self.rules = settings["mode"], settings["rules"]
        self.sandbox, self.digest, self.support = sandbox, digest, support or {}
        self.capacity = BoundedSemaphore(2)
        self.targets = {key: integer(expr) for key, expr in self.rules.items()} if self.mode == "integer" else {}

    def check(self, step, problem, proposal):
        key = str(step)
        if self.mode == "integer":
            try:
                actual = answer_integer(proposal["result"])
            except ValueError:
                return dict(status="unknown", reason="无法提取唯一的整数表达式")
            return dict(status="pass" if actual == self.targets[key] else "fail", value=str(actual))
        # Preview applies only to the in-memory copy. Never run a model-supplied command.
        files = problem.preview(proposal["edits"])
        with self.capacity:
            try:
                check = self.sandbox.run(self.digest, {**files, **self.support}, self.rules[key])
            except (ValueError, OSError, TimeoutExpired):
                return dict(status="unknown", reason="核验环境不可用")
        code = check.get("exit")
        if type(code) is not int or code not in (0, 1):
            return dict(status="unknown", reason="检查超时或未正常完成")
        return dict(status="pass" if code == 0 else "fail", exit=code)


def adjusted(members, factors, names, checks, votes):
    """Percent of baseline, capped per round and per task. Evidence precedes reputation."""
    next_factors = dict(factors)
    known = {key: c["status"] == "pass" for key, c in checks.items() if c["status"] in ("pass", "fail")}
    for model in members:
        seat = names[model]
        change = (10 if known[seat] else -10) if seat in known else 0
        if model in votes:
            score = sum(1 if (votes[model]["votes"][key] == "yes") == ok else -1
                        for key, ok in known.items() if key != seat)
            change += 5 if score > 0 else -5 if score < 0 else 0
        next_factors[model] = min(150, max(50, factors[model] + change))
    return next_factors


def weights(factors):
    return {model: (agent.weight(model) * factor + 50) // 100 for model, factor in factors.items()}


def verified_winner(winner, counts, checks):
    if not checks:
        return winner
    passed = [key for key, check in checks.items() if check["status"] == "pass"]
    if winner in passed:
        return winner
    # All remaining choices have passed the same check. Prefer stronger support.
    def rank(key):
        return counts[key]["first"], counts[key]["tally"]["scores"]["yes"]["units"]
    return max(passed, key=rank, default=None)


def review_round(record, seats, verifier, problem, stopped=None):
    """Use the complete proposal register, independent of votes, sponsors and retractions."""
    step = record["step"]
    enabled = str(step) in verifier.rules
    checks = {}
    original = record["voteWinner"]
    lost, unanimous = [], []
    for model, proposal in record["proposals"].items():
        if stopped is not None and stopped.is_set():
            return None
        key = seats[model]
        if key != original:
            lost.append(key)
            veto = record["counts"][key]["veto"]
            if veto["no"] and not veto["yes"]:
                unanimous.append(key)
        if enabled:
            try:
                checks[key] = verifier.check(step, problem, proposal)
            except (ValueError, ArithmeticError, OSError, TimeoutExpired):
                checks[key] = dict(status="unknown", reason="本项核验未完成")
        else:
            checks[key] = dict(status="unknown", reason="本步未配置客观规则")
    selected = verified_winner(original, record["counts"], checks) if enabled else original
    recovered = [k for k in lost if checks[k]["status"] == "pass"]
    record.update(checks=checks, winner=selected,
                  review=dict(enabled=enabled, lost=lost, unanimous=unanimous, recovered=recovered))
    return selected


def review_final(state, verifier):
    """Apply a trusted integer check to a frozen text run, including unresolved chambers.

    Return a separate decision. No edits to the transcript, re-votes, model calls or
    invented branches. Already-forked last-step proposals inherit their own check.
    """
    k = state["k"]
    if state["phase"] != "finished" or verifier.mode != "integer" or str(k) not in verifier.rules:
        raise ValueError("需要已结束的任务和末步整数核验规则")
    seats = state["seats"]
    authors = {key: m for m, key in seats.items()}
    chambers = deepcopy(state["chambers"])
    parents = {c["id"]: c for c in chambers}
    reviews = {}
    for c in chambers:
        if c["forkAt"] == k:
            parent = reviews[c["parent"]]
            key = seats[c["leader"]]
            if c["result"] != parents[c["parent"]]["rounds"][-1]["proposals"][c["leader"]]["result"]:
                raise ValueError("末步分支与原始提案不一致")
            c["check"] = parent["checks"][key]
            continue
        if not c["rounds"] or c["rounds"][-1]["step"] != k:
            continue
        last = c["rounds"][-1]
        if not last.get("proposals"):
            continue
        if any("edits" in prop for prop in last["proposals"].values()):
            raise ValueError("代码提案需要使用原始文件副本核验")
        winner = review_round(last, seats, verifier, None)
        reviews[c["id"]] = {name: last[name] for name in ("checks", "voteWinner", "winner", "review")}
        if winner:
            c.update(state="complete", result=last["proposals"][authors[winner]]["result"],
                     check=last["checks"][winner])
        else:
            c.update(state="unresolved", check=None)
            c.pop("result", None)
    return dict(reviews=reviews, resolution=resolution(chambers, {}, True))


def resolution(chambers, artifacts, required):
    """Compare completed paths against the same final rule, independent of scheduling."""
    main = chambers[0]
    valid = [c for c in chambers if c["state"] == "complete" and (c.get("check") or {}).get("status") == "pass"]
    if main in valid:
        source, state = main, "verified"
    elif not required:
        source = main if main["state"] == "complete" else None
        state = "vote" if source else "unresolved"
    elif not valid:
        source, state = None, "unverified"
    else:
        def fingerprint(c):
            if "value" in c["check"]:
                return c["check"]["value"]
            contents = artifacts[c["id"]].contents
            return hashlib.sha256(json.dumps(contents, sort_keys=True).encode()).hexdigest()
        if len({fingerprint(c) for c in valid}) > 1:
            source, state = None, "conflict"
        else:
            source, state = valid[0], "returned"
    return dict(state=state, source=source["id"] if source else None,
                answer=source.get("result") if source else None,
                returned=[c["id"] for c in valid if c["parent"]])
