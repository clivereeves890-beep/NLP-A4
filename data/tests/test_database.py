from __future__ import annotations

import sqlite3
import unittest
from uuid import uuid4

from data.database import (
    DEFAULT_DB_PATH,
    EXPECTED_COUNTS,
    ROOT,
    fixture_hash,
    initialize_database,
    verify_database,
)

class DatabaseLayerTests(unittest.TestCase):
    def setUp(self) -> None:
        """创建独立的可写测试数据库，并注册测试结束后的清理操作。"""
        directory = ROOT / f"test_2_1_{uuid4().hex}"
        directory.mkdir()
        self.addCleanup(directory.rmdir)
        self.db = directory / "enterprise.db"
        self.addCleanup(self.db.unlink, missing_ok=True)
        initialize_database(self.db)

    def test_expected_counts_quarters_and_foreign_keys(self) -> None:
        report = verify_database(self.db)
        self.assertTrue(report["ok"], report)
        self.assertEqual(report["counts"], EXPECTED_COUNTS)
        self.assertEqual(report["quarters"], ["2024Q3", "2024Q4"])
        self.assertEqual(report["foreign_key_violations"], 0)

        connection = sqlite3.connect(self.db)
        try:
            self.assertEqual(
                connection.execute("PRAGMA foreign_key_check").fetchall(), []
            )
            per_department = connection.execute(
                "SELECT dept_id, COUNT(*) FROM employees "
                "GROUP BY dept_id ORDER BY dept_id"
            ).fetchall()
            self.assertEqual(
                per_department,
                [(1, 4), (2, 4), (3, 4), (4, 4), (5, 4)],
            )
        finally:
            connection.close()

    def test_managers_exist_and_belong_to_their_department(self) -> None:
        connection = sqlite3.connect(self.db)
        try:
            managers = connection.execute(
                "SELECT d.dept_id, d.manager_id, e.dept_id "
                "FROM departments d "
                "JOIN employees e ON d.manager_id = e.emp_id "
                "ORDER BY d.dept_id"
            ).fetchall()
            self.assertEqual(len(managers), 5)
            for dept_id, _manager_id, employee_dept_id in managers:
                self.assertEqual(dept_id, employee_dept_id)
        finally:
            connection.close()

    def test_each_employee_has_two_quarter_records(self) -> None:
        connection = sqlite3.connect(self.db)
        try:
            coverage = connection.execute(
                "SELECT COUNT(*), COUNT(DISTINCT quarter), "
                "COUNT(DISTINCT emp_id) FROM sales_performance"
            ).fetchone()
            self.assertEqual(coverage, (40, 2, 20))
            bad = connection.execute(
                "SELECT emp_id, COUNT(*), COUNT(DISTINCT quarter) "
                "FROM sales_performance GROUP BY emp_id "
                "HAVING COUNT(*) <> 2 OR COUNT(DISTINCT quarter) <> 2"
            ).fetchall()
            self.assertEqual(bad, [])
        finally:
            connection.close()

    def test_rebuild_is_deterministic(self) -> None:
        first_hash = fixture_hash(self.db)
        connection = sqlite3.connect(self.db)
        try:
            first_rows = connection.execute(
                "SELECT * FROM sales_performance ORDER BY record_id"
            ).fetchall()
        finally:
            connection.close()

        initialize_database(self.db)

        self.assertEqual(first_hash, fixture_hash(self.db))
        connection = sqlite3.connect(self.db)
        try:
            second_rows = connection.execute(
                "SELECT * FROM sales_performance ORDER BY record_id"
            ).fetchall()
        finally:
            connection.close()
        self.assertEqual(first_rows, second_rows)

    def test_missing_database_is_reported(self) -> None:
        missing = self.db.with_name("missing.db")
        report = verify_database(missing)
        self.assertFalse(report["ok"])
        self.assertFalse(report["checks"]["database_exists"])
        self.assertTrue(report["errors"])

    def test_foreign_key_is_enforced(self) -> None:
        connection = sqlite3.connect(self.db)
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT INTO employees VALUES "
                    "(999, '测试员工', 99, '测试', 10000, '2024-01-01')"
                )
        finally:
            connection.close()

    def test_verify_detects_missing_sales_record(self) -> None:
        connection = sqlite3.connect(self.db)
        try:
            connection.execute(
                "DELETE FROM sales_performance WHERE record_id = 1001"
            )
            connection.commit()
        finally:
            connection.close()
        report = verify_database(self.db)
        self.assertFalse(report["ok"])
        self.assertFalse(report["checks"]["table_counts"])
        self.assertFalse(report["checks"]["two_quarters_per_employee"])

    def test_default_path_is_project_data_directory(self) -> None:
        self.assertEqual(
            DEFAULT_DB_PATH, ROOT / "enterprise.db"
        )


if __name__ == "__main__":
    unittest.main()
