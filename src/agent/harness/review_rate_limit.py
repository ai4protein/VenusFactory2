"""A single host-authorized replay of a typed Scientist role request after throttling."""
import asyncio
import hashlib
import json
import re
from email.utils import parsedate_to_datetime
import secrets
import time


async def classify_throttle(response, call):
    from agent.rsi.engine.model_gateway import classify_upstream_error
    raw = bytearray()
    truncated = False
    async for chunk in response.aiter_bytes():
        remaining = 65536 - len(raw)
        raw.extend(chunk[:remaining])
        if len(chunk) > remaining:
            truncated = True
            break
    evidence = classify_upstream_error(bytes(raw), truncated=truncated)
    if evidence["format"] == "json":
        data = json.loads(raw)
        error = data.get("error", data) if isinstance(data, dict) else None
        if isinstance(error, dict):
            message = str(error.get("message", "")).lower()
            if any(s in message for s in ("free-models-per-day", "daily quota", "daily limit")):
                if "quota" not in evidence["reported_signals"]:
                    evidence["reported_signals"].append("quota")
    return {"event": "upstream_rejection", "call": call, "status": 429, **evidence}


def retry_delay(value):
    """Bound waits without shortening a provider's requested cooldown."""
    if value is None:
        return 5.0
    value = value.strip()
    if value.isascii() and value.isdecimal() and len(value) <= 9:
        return float(value)
    try:
        deadline = parsedate_to_datetime(value)
        if deadline.tzinfo is not None:
            return max(0, deadline.timestamp() - time.time())
    except (ValueError, TypeError, OverflowError, OSError):
        pass
    return None


RETRY_ROLES = frozenset({"PI", "CB", "SC"})


class RoleRateLimitRetry:
    header = "X-Venus-Role-Retry"

    def __init__(self, role, deadline):
        if role not in RETRY_ROLES:
            raise ValueError("Only typed planning and review roles can retry a throttle")
        self.role = role
        self.deadline = deadline
        self.rejected_call = None
        self.delay = None
        self.used = False
        self.ticket = None
        self.replay_call = None

    def observe(self, call, headers, signals):
        self.rejected_call = call
        self.delay = None if "quota" in signals else retry_delay(headers.get("retry-after"))

    async def authorize(self, relay, calls_before):
        if (self.used or self.rejected_call != calls_before + 1 or self.rejected_call != relay.calls
                or self.delay is None or self.delay > 30 or time.monotonic() + self.delay >= self.deadline):
            return None
        self.used = True
        relay.record({"event": "role_rate_limit_backoff", "role": self.role, "call": self.rejected_call, "delay_seconds": self.delay})
        await asyncio.sleep(self.delay)
        if time.monotonic() >= self.deadline or self.rejected_call != relay.calls:
            return None
        self.ticket = secrets.token_hex(16)
        return self.ticket

    def consume(self, request, call):
        # Native SDK traffic and other host calls cannot reopen a throttled relay.
        if (not self.ticket or call != self.rejected_call or time.monotonic() >= self.deadline
                or request.headers.get(self.header) != self.ticket):
            return False
        self.ticket = None
        self.replay_call = call + 1
        return True

    def request_evidence(self, relay, call):
        evidence = {"role_route_sha256": hashlib.sha256(relay.upstream_url.encode()).hexdigest(),
                    "role_model_call_limit": relay.policy.max_calls}
        if self.replay_call == call:
            evidence["role_retry_of"] = call - 1
        return evidence

    def completed(self, row):
        return (self.replay_call is not None and row.get("event") == "response"
                and row.get("call") == self.replay_call and row.get("status") == 200
                and row.get("completed") is True)


def audit_retry(records, requests, responses):
    """Audit at most one typed recovery per role, including earlier SC-only receipts."""
    backoffs = [row for row in records if row.get("event") in {"sc_rate_limit_backoff", "role_rate_limit_backoff"}]
    retries = [row for row in requests if "sc_retry_of" in row or "role_retry_of" in row]
    if not backoffs and not retries:
        return None
    failed = {"valid": False}
    if not backoffs or len(backoffs) != len(retries) or len(backoffs) > len(RETRY_ROLES):
        return failed
    pairs = []
    for backoff, second in zip(backoffs, retries):
        legacy = backoff["event"] == "sc_rate_limit_backoff"
        role = "SC" if legacy else backoff.get("role")
        if not isinstance(role, str) or role not in RETRY_ROLES or any(row["role"] == role for row in pairs):
            return failed
        prefix = "sc" if legacy else "role"
        other = "role" if legacy else "sc"
        if other + "_retry_of" in second or not valid_pair(records, requests, responses, backoff, second, role, prefix):
            return failed
        pairs.append({"role": role, "failed_call": backoff["call"], "successful_call": second["call"]})
    return {"valid": True, "recovered_calls": pairs}


def valid_pair(records, requests, responses, backoff, second, role, prefix):
    from .research_request_budget import request_ceiling
    call = backoff.get("call")
    if (type(call) is not int or call < 1 or type(second.get(prefix + "_retry_of")) is not int
            or second[prefix + "_retry_of"] != call or second.get("call") != call + 1):
        return False
    rejections = [r for r in records if r.get("event") == "upstream_rejection" and r.get("call") == call]
    first = next((r for r in requests if r.get("call") == call), {})
    error = next((r for r in responses if r.get("call") == call), {})
    success = next((r for r in responses if r.get("call") == call + 1), {})
    delay = backoff.get("delay_seconds")
    limit = first.get(prefix + "_model_call_limit")
    if (len(rejections) != 1 or rejections[0].get("status") != 429
            or not isinstance(rejections[0].get("reported_signals"), list)
            or "quota" in rejections[0]["reported_signals"]
            or type(delay) not in (int, float) or not 0 <= delay <= 30
            or type(limit) is not int or limit < len(requests) or call + 1 > request_ceiling(role, limit)
            or {r.get("call") for r in requests} != set(range(1, len(requests) + 1))
            or error.get("status") != 429 or error.get("completed") is not False or error.get("error_type")
            or success.get("status") != 200 or success.get("completed") is not True or success.get("error_type")):
        return False
    if (first.get("role_output") != role or first.get("role_output_policy") != "typed_scientist_output.v1"
            or not isinstance(first.get("model"), str) or not first["model"]
            or any(first.get(key) != second.get(key) for key in ("role_output", "role_output_policy",
                   "model", "transport", prefix + "_route_sha256", prefix + "_model_call_limit", "request_sha256"))
            or not all(isinstance(first.get(k), str) and re.fullmatch(r"[0-9a-f]{64}", first[k])
                       for k in (prefix + "_route_sha256", "request_sha256"))
            or any("recovery_policy" in row for row in (first, second))):
        return False
    order = [records.index(row) for row in (first, rejections[0], error, backoff, second, success)]
    if order != sorted(order):
        return False
    return True
