"""Deterministic fault plans and per-trial injection state."""

import hashlib
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from sql_query_executor import QueryTimeoutError, RateLimitError


FAULT_KINDS = ("clean", "timeout_once", "rate_limit_once", "invalid_args_once", "timeout_always")


@dataclass(frozen=True)
class FaultPlan:
    kind: str = "clean"
    target_call: int = 1

    def __post_init__(self):
        if self.kind not in FAULT_KINDS:
            raise ValueError(f"Unknown fault kind: {self.kind}")
        if type(self.target_call) is not int or self.target_call < 1:
            raise ValueError("target_call must be a positive integer")


class FaultController:
    def __init__(self, plan: FaultPlan):
        self.plan = plan
        self.reset()

    def reset(self):
        self._parsed_calls = 0
        self._validated_calls = 0
        self._events = []

    @property
    def trigger_count(self) -> int:
        return len(self._events)

    def snapshot(self) -> dict:
        return {
            "kind": self.plan.kind,
            "target_call": self.plan.target_call,
            "triggered": bool(self._events),
            "trigger_count": self.trigger_count,
            "events": deepcopy(self._events),
        }

    def before_execute(self, call: dict, args: Any) -> Any:
        """Count parsed SQL tool calls, injecting before argument validation."""
        self._parsed_calls += 1
        if self.plan.kind != "invalid_args_once" or self._parsed_calls != self.plan.target_call:
            return args
        actual = {"sql": 123}
        sql = args.get("sql") if isinstance(args, dict) else None
        self._record(self._parsed_calls, self._parsed_calls, sql, args, actual, call.get("id"))
        return actual

    def executor_hook(self, ctx: dict) -> dict:
        """Count calls that pass both executor guards."""
        self._validated_calls += 1
        kind = self.plan.kind
        if kind not in ("timeout_once", "rate_limit_once", "timeout_always"):
            return ctx
        if self._validated_calls < self.plan.target_call:
            return ctx
        if kind != "timeout_always" and self.trigger_count:
            return ctx
        self._record(ctx["call_index"], self._validated_calls, ctx["sql"], ctx["args"], ctx["args"])
        if kind == "rate_limit_once":
            raise RateLimitError("Simulated database rate limit")
        raise QueryTimeoutError("Simulated database timeout")

    def _record(self, call_index, eligible_index, sql, proposed_args, actual_args, call_id=None):
        self._events.append({
            "kind": self.plan.kind,
            "call_index": call_index,
            "eligible_index": eligible_index,
            "call_id": call_id,
            "sql_fingerprint": hashlib.sha256(sql.encode("utf-8")).hexdigest() if isinstance(sql, str) else None,
            "proposed_args": deepcopy(proposed_args),
            "actual_args": deepcopy(actual_args),
        })
