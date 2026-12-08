"""管理模型与 SQL 工具之间的交互，并限制模型调用轮次。"""

from dataclasses import dataclass
from typing import Callable

from sql_query_executor import SQLQueryExecutor, openai_tool_schema

from .faults import FaultController, FaultPlan
from .prompts import system_prompt
from .tools import execute_call


@dataclass
class AgentResult:
    status: str
    answer: str
    model_turns: int
    steps: list
    stats: dict
    faults: dict | None = None


class MinimalAgent:
    def __init__(
        self, model: Callable, tool: SQLQueryExecutor, max_turns: int = 5,
        *, fault_plan: FaultPlan | None = None,
    ):
        """保存模型、SQL 执行器和模型调用轮次上限。"""
        if max_turns < 1:
            raise ValueError("max_turns must be positive")
        self.model = model
        self.tool = tool
        self.max_turns = max_turns
        self.fault_plan = fault_plan

    def run(self, question: str) -> AgentResult:
        """处理一个问题，直至得到答案或耗尽模型调用轮次。"""
        if self.fault_plan is None:
            return self._run(question, None)

        controller = FaultController(self.fault_plan)
        previous_hook = self.tool.fault_hook

        def hook(ctx):
            ctx = controller.executor_hook(ctx)
            return previous_hook(ctx) if previous_hook is not None else ctx

        self.tool.fault_hook = hook
        try:
            return self._run(question, controller)
        finally:
            self.tool.fault_hook = previous_hook

    def _run(self, question: str, controller: FaultController | None) -> AgentResult:
        if not question.strip():
            raise ValueError("Question is empty")
        self.tool.reset_stats()
        messages = [
            {"role": "system", "content": system_prompt(self.tool.schema_context())},
            {"role": "user", "content": question},
        ]
        steps = []

        def finish(status, answer, turns):
            """汇总答案、执行轨迹和本次运行的工具统计。"""
            faults = controller.snapshot() if controller is not None else None
            return AgentResult(status, answer, turns, steps, self.tool.stats_snapshot(), faults)

        has_result = False
        for turn in range(1, self.max_turns + 1):
            reply = self.model(messages, [openai_tool_schema()])
            calls = reply.get("tool_calls") or []
            content = reply.get("content")
            if not calls:
                if has_result and isinstance(content, str) and content.strip():
                    return finish("ok", content, turn)
                messages.append({"role": "assistant", "content": content or ""})
                messages.append({"role": "user", "content": "请先成功执行查询，再用结果回答。"})
                continue

            messages.append({"role": "assistant", "content": content, "tool_calls": calls})
            for call in calls:
                step = {"turn": turn, "call_id": call["id"]}
                feedback, ok = execute_call(self.tool, call, fault_controller=controller, trace=step)
                has_result = has_result or ok
                steps.append({**step, "feedback": feedback})
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": feedback})

        return finish("turn_limit", "达到模型轮次上限，未取得最终答案。", self.max_turns)
