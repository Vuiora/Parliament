"""Local, single-request estimates using the public OpenRouter price sheet."""

import hashlib
import json
import math
import threading
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from functools import cache
from pathlib import Path

from .router import (JEV_MODEL, OpenRouter, binary_prompt, chat_messages, command_mandate, decision_prompt,
                     generation_prompt, json_capable, proposal_prompt, with_constitution)


PRICE_TTL = 300
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


@cache
def _council_data(section):
    """Read shared council configuration without executing the browser module."""
    source = (Path(__file__).parent / "web" / "council.js").read_text(encoding="utf-8")
    data = source.partition(f"/* BEGIN {section} JSON */")[2].partition(f"/* END {section} JSON */")[0]
    return json.loads(data)


def arena_scores():
    return _council_data("ARENA")


def valid_score(score):
    return type(score) in (float, int) and math.isfinite(score) and score > 0


def score_source(model):
    """Resolve an explicitly assigned weight without changing the model used for calls or pricing."""
    prefix = _council_data("WEIGHT FAMILIES").get(model)
    if not prefix:
        return model
    scores = arena_scores()
    members = (name for name, score in scores.items() if name.startswith(prefix) and valid_score(score))
    return max(members, key=scores.get, default=model)


def has_weight(model):
    return valid_score(arena_scores().get(score_source(model)))


def require_weights(models):
    for model in models:
        if not has_weight(model):
            raise ValueError(f"{model} 未设议会权重，请选择有 Arena 评分或指定权重的模型")


def output_limit(value):
    if type(value) is not int or not 1 <= value <= 1_000_000:
        raise ValueError("每个模型的输出上限须为 1 至 1,000,000 个 token")
    return value


def top_settings(data):
    k = data.get("topK")
    mode = data.get("topKMode", "price")
    if mode not in ("price", "performance"):
        raise ValueError("请选择最低价或正向 Top K")
    if data.get("demo") or data.get("allModels") or data.get("voting"):
        raise ValueError("Top K 为单轮模式，不能与示例、全量或互评同时启用")
    if type(k) is not int or k < 1:
        raise ValueError("K 必须是正整数")
    limit = output_limit(data.get("maxTokens"))
    if type(data.get("paidOnly", False)) is not bool:
        raise ValueError("仅付费模型设置无效")
    extras = data.get("extraModels", [])
    if not isinstance(extras, list) or any(
            not isinstance(name, str) or not name.strip() or name.startswith("demo/") for name in extras):
        raise ValueError("请提供有效的追加模型 ID 列表")
    return {"topK": k, "topKMode": mode, "extraModels": list(dict.fromkeys(extras)),
            "maxTokens": limit, "paidOnly": data.get("paidOnly", False),
            "demo": False, "allModels": False, "models": []}


def token_estimate(messages):
    # Deterministic cross-tokenizer approximation including chat framing.
    text = "".join(m["content"] for m in messages)
    ascii_count = sum(c.isascii() for c in text)
    return 3 + 4 * len(messages) + math.ceil(ascii_count / 3.5 + (len(text) - ascii_count) * 1.2)


def matches(rule, tokens, now):
    if rule.keys() - {"min_prompt_tokens", "utc_start", "utc_end", "utc_days",
                      "prompt", "completion", "request", "internal_reasoning", "image", "audio",
                      "input_cache_read", "input_cache_write", "input_cache_write_1h", "web_search"}:
        return False
    if "min_prompt_tokens" in rule and tokens <= rule["min_prompt_tokens"]:
        return False
    if "utc_days" in rule and WEEKDAYS[now.weekday()] not in rule["utc_days"]:
        return False
    if "utc_start" in rule or "utc_end" in rule:
        begin, end = rule["utc_start"], rule["utc_end"]
        clock = now.hour * 100 + now.minute
        return begin <= clock < end if begin < end else clock >= begin or clock < end
    return True


def amount(value):
    rate = Decimal(str(value))
    if not rate.is_finite() or rate < 0:
        raise ValueError("无有效单价")
    return rate


def model_estimate(model, tokens, limit, now):
    architecture = model.get("architecture") or {}
    if ("text" not in architecture.get("input_modalities", ["text"])
            or architecture.get("output_modalities", ["text"]) != ["text"]
            or architecture.get("tokenizer") == "Router"):
        return None
    if "endpoints" in model and "/api/v1/chat/completions" not in model["endpoints"]:
        return None
    # These specialized endpoints only extract fields, call tools or summarize.
    if model["id"].partition(":")[0] in {"scaledown/extract", "scaledown/summarize", "scaledown/toolcall"}:
        return None
    supported = model.get("supported_parameters")
    if supported is not None and "max_tokens" not in supported:
        return None
    provider = model.get("top_provider") or {}
    windows = [v for v in (provider.get("context_length"), model.get("context_length")) if v]
    context = min(windows) if windows else None
    max_output = provider.get("max_completion_tokens")
    if (context and tokens + limit > context) or (max_output and limit > max_output):
        return None
    pricing = dict(model["pricing"])
    for rule in pricing.get("overrides") or []:
        if matches(rule, tokens, now):
            pricing.update(rule)
    prompt = amount(pricing["prompt"])
    completion = amount(pricing["completion"])
    fixed = amount(pricing.get("request", 0))
    input_cost, output_cost = prompt * tokens, completion * limit
    total = input_cost + output_cost + fixed
    return total, {"model": model["id"], "input": str(input_cost), "output": str(output_cost),
                   "request": str(fixed), "total": str(total),
                   "extraReasoning": amount(pricing.get("internal_reasoning", 0)) > 0}


def quote(models, task, context, now):
    options = task.get("jev")
    direct = task.get("directExecution")
    command = command_mandate(task)
    if command:
        args = proposal_prompt(task)
    elif direct:
        from .agent import opening_prompt
        args = opening_prompt(task, context)
    elif options:
        from .jev import ADVICE, QUESTION
        args = binary_prompt({"question": task["prompt"], "context": context, "topic": "motion",
                              "candidate": None, "history": [], "branch": 0, "broadcasts": [],
                              "goal": "按本席决策目标、任务背景及验收要求独立评估。"},
                             ADVICE if task.get("presidentMode") else QUESTION)
    elif task.get("kind") == "decision":
        args = decision_prompt(task["prompt"], context)
    elif task.get("kind") == "proposals":
        args = proposal_prompt(task)
    else:
        args = generation_prompt(task, context)
    messages = chat_messages(with_constitution(args[0], task.get("constitution"), command), args[1])
    tokens = token_estimate(messages)
    limit, k = (task["agent"]["maxTokens"] if direct else task["maxTokens"]), task["topK"]
    mode = task.get("topKMode", "price")
    council = task.get("kind") in ("decision", "proposals")
    scores = arena_scores() if mode == "performance" or council else None
    extras = dict.fromkeys(task.get("extraModels", []))
    if council:
        require_weights(extras)
    excluded = task["source"]["model"] if task.get("excludeAuthor") else None
    if excluded in extras:
        raise ValueError("发言模型已回避，请从追加名单中移除或取消回避")
    available = {}
    free = set()
    for model in models:
        try:
            name = model["id"]
            if not isinstance(name, str) or not name or name in available or name == excluded or name.startswith("demo/"):
                continue
            if scores is not None and not has_weight(name) and (council or name not in extras):
                continue
            item = model_estimate(model, tokens, limit, now)
            if not item:
                continue
            if task["paidOnly"] and item[0] == 0:
                free.add(name)
                continue
            if scores is not None and has_weight(name):
                reference = score_source(name)
                item[1]["arenaScore"] = scores[reference]
                if reference != name:
                    item[1]["scoreReference"] = reference
            available[name] = item
        except (KeyError, ValueError, TypeError, InvalidOperation):
            continue  # unknown, variable or invalid prices must never sort as free
    for name in extras:
        if name not in available:
            if name in free:
                raise ValueError(f"追加模型 {name} 本轮免费，请移除该模型或关闭「仅付费模型」")
            raise ValueError(f"追加模型 {name} 无法用于本轮，请检查模型 ID、报价、上下文和输出上限，或移除该模型")
    # Manual additions cannot replace an automatic pick or fill an unranked seat.
    ranked = [item for name, item in available.items() if scores is None or has_weight(name)]
    if len(ranked) < k:
        if scores is not None:
            raise ValueError(f"本轮符合条件且有 Arena 评分或指定权重的模型只有 {len(ranked)} 个，请调低 K 或调整筛选条件")
        raise ValueError(f"当前条件下可估价的模型只有 {len(ranked)} 个，请调低 K 或输出上限")

    def order(item):
        cost, row = item
        return (-row["arenaScore"] if mode == "performance" else 0), cost, row["model"]

    rows = [row for _, row in sorted(ranked, key=order)[:k]]
    selected = {row["model"] for row in rows}
    added = [available[name][1] for name in extras if name not in selected]
    rows.extend(added)
    totals = {key: str(sum(Decimal(row[key]) for row in rows))
              for key in ("input", "output", "request", "total")}
    scope = {}
    if command:
        scope["commandMode"] = True
    elif direct:
        scope["directExecution"] = True
    elif options:
        scope["jev"] = options["mode"]
        if options["mode"] == "native":
            native = next((m for m in models if m.get("id") == JEV_MODEL), None)
            if native:
                try:
                    price = native["pricing"]
                    scope["nativeEstimate"] = str(len(rows) * (tokens * amount(price["prompt"])
                                                              + amount(price.get("request", 0))))
                except (KeyError, ValueError, TypeError, InvalidOperation):
                    pass
    fingerprint = json.dumps([messages, mode, k, list(extras), limit, task["paidOnly"], rows, scope,
                              task.get("presidentMode"), task["maxTokens"],
                              {key: value for key, value in (options or {}).items() if key != "goals"}],
                             sort_keys=True).encode()
    return {"quoteId": hashlib.sha256(fingerprint).hexdigest(), "currency": "USD",
            "topK": k, "extraCount": len(added), "extraTotal": str(sum(Decimal(row["total"]) for row in added)),
            "topKMode": mode, "eligible": len(ranked), "inputTokens": tokens, "maxTokens": limit,
            "items": rows, **totals, **scope}


class PriceSheet:
    def __init__(self):
        self._lock = threading.Lock()
        self._rows = ()
        self.json_models = None
        self.schema_models = None
        self._expires = 0

    def catalog(self, *, confirm=False):
        with self._lock:
            if time.monotonic() >= self._expires:
                if confirm:
                    raise ValueError("价格目录已过期，请重新估价并确认")
                rows = OpenRouter().request("models").get("data")
                if not isinstance(rows, list) or not rows:
                    raise ValueError("无法获取模型价格，请稍后重试")
                self._rows = rows
                self.json_models = json_capable(rows)
                self.schema_models = json_capable(rows, "structured_outputs")
                self._expires = time.monotonic() + PRICE_TTL
            return self._rows

    def estimate(self, task, context, *, confirm=False):
        models = self.catalog(confirm=confirm)
        result = quote(models, task, context, datetime.now(timezone.utc))
        result["validSeconds"] = max(0, int(self._expires - time.monotonic()))
        return result
