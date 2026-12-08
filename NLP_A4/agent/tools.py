"""将模型的工具调用转交给 SQL 执行器。"""

import json
from copy import deepcopy

from .faults import FaultController


def execute_call(
    executor, call: dict, *, fault_controller: FaultController | None = None,
    trace: dict | None = None,
) -> tuple[str, bool]:
    """校验工具调用并执行查询，返回 JSON 反馈和成功标记。"""
    function = call.get("function") or {}
    if function.get("name") != executor.schema["name"]:
        return '{"status":"error","error_type":"unknown_tool"}', False
    try:
        args = json.loads(function.get("arguments", ""))
    except (TypeError, ValueError):
        return '{"status":"error","error_type":"invalid_json","hint":"Provide a JSON object with sql."}', False
    if trace is not None:
        trace["proposed_args"] = deepcopy(args)
    prior_triggers = fault_controller.trigger_count if fault_controller is not None else 0
    actual = fault_controller.before_execute(call, args) if fault_controller is not None else args
    result = executor.execute(actual)
    if trace is not None:
        trace["actual_args"] = deepcopy(actual)
        trace["fault_kind"] = (
            fault_controller.plan.kind
            if fault_controller is not None and fault_controller.trigger_count > prior_triggers
            else None
        )
    feedback = json.dumps(result.to_dict(), ensure_ascii=False)
    return feedback, not result.is_error
