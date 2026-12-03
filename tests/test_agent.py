import unittest
from pathlib import Path

from NLP_A4.agent.loop import MinimalAgent
from NLP_A4.agent.model import DEMO_QUESTION, DemoModel
from sql_query_executor import SQLQueryExecutor


DB = Path(__file__).resolve().parents[1] / "data" / "enterprise.db"


class AgentTests(unittest.TestCase):
    def test_demo_recovers_without_changing_database(self):
        """验证演示能修正查询，且测试数据库文件没有变化。"""
        tool = SQLQueryExecutor(DB)
        before = tool.db_sha256()
        result = MinimalAgent(DemoModel(), tool).run(DEMO_QUESTION)
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.answer, "公司共有 20 名员工。")
        self.assertEqual(result.model_turns, 3)
        self.assertEqual(result.stats["total_calls"], 2)
        self.assertEqual(result.stats["invalid_queries"], 1)
        self.assertEqual(result.stats["db_sha256"], before)

    def test_stops_at_turn_limit(self):
        """验证模型调用轮次耗尽后，Agent 会停止。"""
        result = MinimalAgent(DemoModel(), SQLQueryExecutor(DB), max_turns=1).run(DEMO_QUESTION)
        self.assertEqual(result.status, "turn_limit")
        self.assertEqual(result.model_turns, 1)
        self.assertEqual(result.stats["ok_calls"], 0)
