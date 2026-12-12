"""OpenRouter back pressure, scoped to one local workbench. No key storage."""

import math
import random
import threading
import time
from email.utils import parsedate_to_datetime


MAX_RETRIES = 2
MAX_WAIT = 60


def delay_hint(headers, now):
    fields = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    hints = [0.]
    value = fields.get("retry-after", "")
    try:
        delay = float(value)
        if math.isfinite(delay):
            hints.append(delay)
    except ValueError:
        try:
            hints.append(parsedate_to_datetime(value).timestamp() - now)
        except (TypeError, ValueError, OverflowError, OSError):
            pass
    try:
        reset = float(fields.get("x-ratelimit-reset", ""))
        if math.isfinite(reset):
            hints.append((reset / 1000 if reset > 1e11 else reset) - now)
    except ValueError:
        pass
    return max(hints)


class RateLimit(ValueError):
    def __init__(self, headers=None, error=None):
        meta = error.get("metadata") if isinstance(error, dict) else None
        meta = meta if isinstance(meta, dict) else {}
        nested = meta.get("headers")
        nested = nested if isinstance(nested, dict) else {}
        now = time.time()
        self.delay = max(delay_hint(headers, now), delay_hint(nested, now))
        self.shared = any(k.lower().startswith("x-ratelimit-") for h in (headers or {}, nested) for k in h)
        source = "上游服务限流" if meta.get("provider_code") else "请求受限"
        hint = f"至少等待 {math.ceil(self.delay)} 秒后再试" if self.delay else "请稍后补试"
        super().__init__(f"OpenRouter HTTP 429 · {source}，{hint}")


class RequestGate:
    def __init__(self):
        self._lock = threading.Lock()
        self._until = {}
        self._pace = 0.
        self._free = 0.

    def before(self, model, stopped):
        free = model.endswith(":free")
        while not stopped.is_set():
            with self._lock:
                now = time.monotonic()
                blocked = max(self._until.get(model, 0), self._until.get("*", 0),
                              self._until.get(":free", 0) if free else 0)
                delay = max(self._pace, self._free if free else 0, blocked) - now
                if delay > MAX_WAIT:
                    raise RateLimit({"retry-after": str(delay)})
                if delay <= 0:
                    self._pace = now + .25
                    if free:
                        self._free = now + 3.1
                    return
            stopped.wait(delay)
        raise ValueError("已停止等待模型请求")

    def backoff(self, model, exc, attempt):
        # A single busy provider should not stall unrelated models for minutes.
        delay = max(exc.delay, 2 ** (attempt + 1) + random.uniform(0, .75))
        scope = (":free" if model.endswith(":free") else "*") if exc.shared else model
        with self._lock:
            now = time.monotonic()
            self._until[scope] = max(self._until.get(scope, 0), now + delay)
            self._pace = max(self._pace, now + min(delay, 1.5))
        return delay
