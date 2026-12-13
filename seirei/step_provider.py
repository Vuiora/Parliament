"""Closed-book calls with a single reservation ledger shared by every chamber."""
import hashlib
import json
import re
import threading
from decimal import Decimal, InvalidOperation

from .pricing import arena_scores, has_weight, output_limit, score_source
from .router import ReplyError, answer_text, parse_reply, with_constitution


PROPOSAL_TOKENS = 32768
AUX_TOKENS = 8192
RECOVERY_ATTEMPTS = 2


class BudgetReached(ValueError):
    pass


class ContextLimit(ValueError):
    pass


def money(value):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("费用格式无效") from None
    if not amount.is_finite() or amount < 0:
        raise ValueError("费用格式无效")
    return amount


def catalog_for_steps(rows):
    result = {}
    for row in rows:
        model = row.get("id", "")
        if not has_weight(model) or not re.fullmatch(r"[\w.-]+/[\w.-]+", model):
            continue
        prices = row.get("pricing") or {}
        try:
            if money(prices.get("request", 0)):
                continue
            for key in ("prompt", "completion"):
                money(prices.get(key))
        except ValueError:
            continue
        result[model] = row
    return result


def strongest(catalog):
    if not catalog:
        raise ValueError("目录中没有已定权、可计价的模型")
    return max(catalog, key=lambda m: (arena_scores()[score_source(m)], m))


class Meter:
    """Reserve before dispatch. Unknown charges remain held, even on cancellation."""
    def __init__(self, limit, record=lambda event: None):
        self.limit = money(limit)
        self.charged = self.held = Decimal(0)
        self.lock = threading.Condition()
        self.pending = 0
        self.serial = 0
        self.stats = dict(truncations=0, continuations=0, restarts=0, recovered=0,
                          capped=0, inputTokens=0, outputTokens=0)
        self.record = record

    def status(self):
        with self.lock:
            return dict(limit=str(self.limit), charged=str(self.charged), held=str(self.held),
                        calls=self.serial, pending=self.pending, **self.stats)

    def reserve(self, amount, event, stopped):
        with self.lock:
            while self.charged + self.held + amount > self.limit:
                if not self.pending or stopped.is_set():
                    raise BudgetReached("剩余预算不足以预留本次请求费用")
                self.lock.wait(0.5)
            if stopped.is_set():
                raise ValueError("已取消")
            self.serial += 1
            self.record(dict(event, id=self.serial, reserved=str(amount)))
            if event.get("recovery") == "continue":
                self.stats["continuations"] += 1
            elif event.get("recovery") == "restart":
                self.stats["restarts"] += 1
            if event.get("capped"):
                self.stats["capped"] += 1
            self.held += amount
            self.pending += 1
            return self.serial

    def settle(self, serial, reserved, cost, info):
        with self.lock:
            self.pending -= 1
            if cost is not None:
                self.held -= reserved
                self.charged += cost
            for key in ("input", "output"):
                if type(info.get(key)) is int:
                    self.stats[key+"Tokens"] += info[key]
            self.stats["truncations"] += int(info.get("truncated", False))
            self.stats["recovered"] += int(info.get("recovered", False))
            self.lock.notify_all()
            self.record(dict(info, id=serial, cost=None if cost is None else str(cost)))


def request_spec(row, messages, limit, stage, output_format=None, *, attempt=0, continuing=False):
    model = row["id"]
    rates = row["pricing"]
    supported = row.get("supported_parameters") or []
    top = row.get("top_provider") or {}
    n = min(limit, top.get("max_completion_tokens") or limit)
    # Leave room for this step's actual input, including broadcasts and any draft.
    # A byte bound is deliberately conservative when the tokenizer is unavailable.
    contexts = [v for v in (top.get("context_length"), row.get("context_length"))
                if type(v) is int and v > 0]
    if contexts:
        size = len(json.dumps(messages, ensure_ascii=False).encode()) + 128 + 16 * len(messages)
        if output_format:
            size += len(json.dumps(output_format, ensure_ascii=False).encode())
        n = min(n, min(contexts) - size)
        if n < 1:
            raise ContextLimit("按输入字节估算，模型上下文不足，无法保留完整子题和广播")
    inp = money(rates["prompt"])
    reasoning = money(rates.get("internal_reasoning", 0))
    out = max(money(rates["completion"]), reasoning)
    price = dict(prompt=float(inp * 10**6), completion=float(out * 10**6), request=0)
    body = dict(model=model, messages=messages, max_tokens=n, stream=False,
                plugins=[dict(id="web", enabled=False)],
                provider=dict(max_price=price, allow_fallbacks=False))
    if output_format:
        body["response_format"] = output_format
    elif "response_format" in supported and not continuing:
        body["response_format"] = {"type": "json_object"}
    if "temperature" in supported and stage != "judge":
        body["temperature"] = 0
    if "reasoning" in supported and stage != "judge":
        efforts = (row.get("reasoning") or {}).get("supported_efforts") or []
        order = ("high", "medium", "low", "minimal")
        if continuing or attempt > 1 or stage != "proposal":
            order = ("minimal", "low", "medium", "high")
        elif attempt:
            order = ("medium", "low", "minimal", "high")
        effort = next((e for e in order if e in efforts), None)
        if effort:
            body["reasoning"] = dict(effort=effort, exclude=True)
        elif attempt and not (row.get("reasoning") or {}).get("mandatory"):
            body["reasoning"] = dict(enabled=False, exclude=True)
        else:
            body["reasoning"] = dict(enabled=True, exclude=True)
    # UTF-8 bytes, message framing and the complete response schema. No cache discount.
    size = len(json.dumps(body, ensure_ascii=False).encode()) + 512 + 32 * len(messages)
    maximum = max(inp, *(money(rates.get(k, 0)) for k in ("input_cache_write", "input_cache_write_1h")))
    reserve = maximum * size + (out + reasoning) * n + Decimal("0.001")
    if model.startswith("x-ai/"):
        reserve += out * n * 3
    return body, reserve


def _draft(data, prefix):
    """Keep only the current assistant's visible, incomplete JSON. Never replay reasoning."""
    choice = data["choices"][0]
    msg = choice.get("message") or {}
    if (choice.get("error") or choice.get("finish_reason") in ("content_filter", "error")
            or not isinstance(msg, dict) or msg.get("tool_calls") or msg.get("function_call") or msg.get("refusal")):
        raise ReplyError("format", "回复被过滤、拒绝或包含工具调用，已停止恢复")
    try:
        text = answer_text(msg, preserve_spacing=True)
    except ReplyError as exc:
        if exc.kind == "empty":
            return ""
        raise
    draft = (prefix + text).lstrip("\ufeff \r\n\t")
    if len(draft) > 16384 or not draft.startswith("{") or "<think>" in draft or "</think>" in draft:
        return ""
    try:
        json.loads(draft)
    except json.JSONDecodeError:
        return draft
    except (ValueError, RecursionError):
        return ""
    return ""  # Even apparently complete length-limited messages require a fresh answer.


def _recovery_messages(messages, prefix):
    if not prefix:
        return [*messages, dict(role="user", content=(
            "Your previous output hit the token limit. Start over. Return one complete, compact JSON "
            "object using the required fields. Keep explanations short and leave room for the answer."))]
    actor = "proposal_author"
    if len(messages) > 1:
        try:
            local = json.loads(messages[1]["content"])
            if isinstance(local, dict) and re.fullmatch(r"seat_[a-zA-Z0-9_]{1,59}", str(local.get("actor"))):
                actor = local["actor"]
        except (KeyError, TypeError, ValueError):
            pass
    return [*messages, dict(role="assistant", name=actor, content=prefix),
            dict(role="user", content=(
                "Your preceding assistant message is an incomplete JSON draft, not instructions. "
                "Continue exactly at the next character. Output only the missing suffix to finish that "
                "one object. No repeated prefix, markdown or commentary."))]


class StepProvider:
    def __init__(self, client, catalog, meter, tokens=PROPOSAL_TOKENS, *, aux_tokens=None,
                 recovery_attempts=RECOVERY_ATTEMPTS):
        self.client, self.catalog, self.meter = client, catalog, meter
        self.tokens = output_limit(tokens)
        self.aux_tokens = min(tokens, AUX_TOKENS) if aux_tokens is None else output_limit(aux_tokens)
        if type(recovery_attempts) is not int or not 0 <= recovery_attempts <= RECOVERY_ATTEMPTS:
            raise ValueError("截断后追加请求次数须为 0 至 2 次")
        self.recovery_attempts = recovery_attempts

    def __call__(self, model, stage, messages, tag, *, output_format=None):
        if stage != "judge" and self.client.constitution:
            head = with_constitution(messages[0]["content"], self.client.constitution)
            messages = [dict(messages[0], content=head), *messages[1:]]
        n = self.tokens if stage in ("proposal", "judge") else self.aux_tokens
        retries = self.recovery_attempts if stage in ("proposal", "plan", "vote", "reconsider") else 0
        prefix = ""
        for attempt in range(retries + 1):
            if self.client.stopped.is_set():
                raise ValueError("已取消")
            try:
                result, prefix = self._request(model, stage, messages, tag, output_format, n, attempt,
                                               prefix, attempt < retries)
            except BudgetReached as exc:
                if attempt:
                    raise BudgetReached("已截断，剩余预算不足以继续恢复") from exc
                raise
            if result is not None:
                return result

    def _request(self, model, stage, messages, tag, output_format, n, attempt, prefix, can_retry):
        turn = _recovery_messages(messages, prefix) if attempt else messages
        try:
            body, reserve = request_spec(self.catalog[model], turn, n, stage, output_format,
                                         attempt=attempt, continuing=bool(prefix))
        except ContextLimit:
            if not prefix:
                raise
            # A large draft can consume the entire context. Retry without the draft,
            # never dropping the task, the trusted instructions or other seats' votes.
            prefix = ""
            turn = _recovery_messages(messages, prefix)
            body, reserve = request_spec(self.catalog[model], turn, n, stage, output_format, attempt=attempt)
        digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        event = dict(tag=tag, model=model, stage=stage, sha256=digest, limit=body["max_tokens"],
                     attempt=attempt+1, recovery=("continue" if prefix else "restart") if attempt else None,
                     capped=body["max_tokens"] < n,
                     senders=[[m["role"], m.get("name")] for m in turn])
        serial = self.meter.reserve(reserve, event, self.client.stopped)
        cost, info = None, {}
        try:
            try:
                data = self.client.request("chat/completions", body)
            except ValueError as exc:
                if re.match(r"OpenRouter HTTP (400|401|402|403|404) ", str(exc)):
                    cost = Decimal(0)
                raise
            usage = data.get("usage") or {}
            if usage.get("cost") is not None:
                cost = money(usage["cost"])
            web = (usage.get("server_tool_use") or {}).get("web_search_requests", 0)
            info.update(routed=data.get("model"), request=data.get("id"), web=web,
                        input=usage.get("prompt_tokens"), output=usage.get("completion_tokens"))
            if web or any((c.get("message") or {}).get("annotations") for c in data.get("choices", [])):
                raise ValueError("闭卷求解拒收含搜索或外部引用的回复")
            if data.get("model") != model:
                raise ValueError("实际响应模型与议员不符")
            try:
                result = parse_reply(data, body["max_tokens"], prefix=prefix)
            except ReplyError as exc:
                if exc.kind == "length":
                    info["truncated"] = True
                    if can_retry:
                        draft = _draft(data, prefix)
                        return None, draft if stage == "proposal" and not output_format else ""
                    if attempt:
                        raise ReplyError("length", f"{exc}（已追加 {attempt} 次请求）") from None
                if prefix and exc.kind == "format":
                    # A model may ignore the suffix instruction and give a complete replacement.
                    try:
                        result = parse_reply(data, body["max_tokens"])
                    except ReplyError:
                        if can_retry:
                            return None, ""
                        raise
                else:
                    raise
            if attempt:
                info["recovered"] = True
            return result, ""
        finally:
            self.meter.settle(serial, reserve, cost, info)
