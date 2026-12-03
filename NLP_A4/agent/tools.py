"""将模型的工具调用转交给 SQL 执行器。"""

import json


def execute_call(executor, call: dict) -> tuple[str, bool]:
    """校验工具调用并执行查询，返回 JSON 反馈和成功标记。"""
    function = call.get("function") or {}
    if function.get("name") != executor.schema["name"]:
        return '{"status":"error","error_type":"unknown_tool"}', False
    try:
        args = json.loads(function.get("arguments", ""))
    except (TypeError, ValueError):
        return '{"status":"error","error_type":"invalid_json","hint":"Provide a JSON object with sql."}', False
    result = executor.execute(args)
    feedback = json.dumps(result.to_dict(), ensure_ascii=False)
    return feedback, not result.is_error
