"""2.1 模拟企业数据库：确定性数据、重建与一致性校验。

本模块只负责数据层，不包含 Agent、Web、故障注入或 SQL 安全工具。
所有数据均为合成数据，不代表任何真实企业或个人信息。
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

ROOT = Path(__file__).resolve().parent
SCHEMA_PATH = ROOT / "schema.sql"
DEFAULT_DB_PATH = ROOT / "enterprise.db"

TABLES = ("departments", "employees", "sales_performance")
PRIMARY_KEYS = {
    "departments": "dept_id",
    "employees": "emp_id",
    "sales_performance": "record_id",
}
EXPECTED_COUNTS = {
    "departments": 5,
    "employees": 20,
    "sales_performance": 40,
}
EXPECTED_QUARTERS = ("2024Q3", "2024Q4")

DEPARTMENTS: Sequence[Tuple[Any, ...]] = (
    (1, "销售部", 101, "上海"),
    (2, "技术部", 105, "北京"),
    (3, "市场部", 109, "上海"),
    (4, "财务部", 113, "深圳"),
    (5, "人力资源部", 117, "杭州"),
)

_NAMES = (
    "陈明", "李雷", "王芳", "赵敏",
    "张伟", "刘洋", "孙洁", "周涛",
    "吴静", "郑宇", "冯雪", "何斌",
    "郭琳", "马超", "朱霞", "胡军",
    "林欣", "罗成", "高悦", "唐磊",
)


def department_rows() -> List[Tuple[Any, ...]]:
    """5 个部门；manager_id 指向本部门 0 号员工。"""
    return [tuple(row) for row in DEPARTMENTS]


def employee_rows() -> List[Tuple[Any, ...]]:
    """20 名员工，每部门 4 人。

    emp_id 为 101–120；dept_id 按 4 人一组分配；
    每个部门第 0 号员工为部门经理，因此 manager_id 与员工所属部门一致。
    """
    rows: List[Tuple[Any, ...]] = []
    for i in range(20):
        dept_id = i // 4 + 1
        emp_id = 101 + i
        title = "部门经理" if i % 4 == 0 else (
            "高级工程师" if dept_id == 2 else "业务专员"
        )
        salary = float(18000 + dept_id * 1300 + (i % 4) * 2400 + i * 170)
        hire_date = (
            f"{2019 + (i % 6):04d}-"
            f"{1 + (i * 3) % 12:02d}-"
            f"{1 + (i * 5) % 27:02d}"
        )
        rows.append((emp_id, _NAMES[i], dept_id, title, salary, hire_date))
    return rows


def sales_rows() -> List[Tuple[Any, ...]]:
    """40 条业绩记录：每名员工 2024Q3/Q4 各一条。

    季度金额随员工序号和部门编号确定性递增，保证季度对比、
    部门汇总和排名类查询都有非空且可解释的结果。
    """
    rows: List[Tuple[Any, ...]] = []
    record_id = 1001
    for i in range(20):
        emp_id = 101 + i
        dept_id = i // 4 + 1
        q3_amount = float(60000 + i * 3700 + dept_id * 1100)
        q4_amount = float(70000 + i * 4300 + dept_id * 900)
        rows.append(
            (record_id, emp_id, "2024Q3", q3_amount, 5 + (i * 2) % 13)
        )
        record_id += 1
        rows.append(
            (record_id, emp_id, "2024Q4", q4_amount, 6 + (i * 3) % 14)
        )
        record_id += 1
    return rows


def initialize_database(path: str | Path = DEFAULT_DB_PATH) -> Path:
    """按 schema.sql 和固定行集重建数据库，返回数据库路径。

    若目标文件已存在会先删除，因此不会残留旧数据或旧 schema。
    """
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    if db_path.exists():
        db_path.unlink()

    connection = sqlite3.connect(str(db_path))
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(schema)
        connection.executemany(
            "INSERT INTO departments VALUES (?, ?, ?, ?)", department_rows()
        )
        connection.executemany(
            "INSERT INTO employees VALUES (?, ?, ?, ?, ?, ?)", employee_rows()
        )
        connection.executemany(
            "INSERT INTO sales_performance VALUES (?, ?, ?, ?, ?)", sales_rows()
        )
        invalid = connection.execute("PRAGMA foreign_key_check").fetchall()
        if invalid:
            raise RuntimeError(f"确定性数据存在外键错误: {invalid!r}")
        connection.commit()
    finally:
        connection.close()
    return db_path


def ensure_database(path: str | Path = DEFAULT_DB_PATH) -> Path:
    """数据库不存在时创建，存在时直接返回路径。"""
    db_path = Path(path)
    if not db_path.is_file():
        return initialize_database(db_path)
    return db_path


def fixture_payload(path: str | Path = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """返回用于一致性校验的 schema 列与数据快照（路径不参与哈希）。"""
    connection = sqlite3.connect(str(path))
    try:
        tables = []
        for table in TABLES:
            columns = [
                row[1]
                for row in connection.execute(f"PRAGMA table_info({table})")
            ]
            order_by = PRIMARY_KEYS[table]
            rows = connection.execute(
                f"SELECT * FROM {table} ORDER BY {order_by}"
            ).fetchall()
            tables.append(
                {"table": table, "columns": columns, "rows": rows}
            )
        return {"tables": tables}
    finally:
        connection.close()


def fixture_hash(path: str | Path = DEFAULT_DB_PATH) -> str:
    """对 schema 列和数据行做规范化 JSON 编码后计算 SHA-256。"""
    canonical = json.dumps(
        fixture_payload(path),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def verify_database(path: str | Path = DEFAULT_DB_PATH) -> Dict[str, Any]:
    """只读校验数据规模、引用完整性和季度覆盖。

    返回可直接打印或写入日志的字典；``ok`` 为 True 表示全部检查通过。
    """
    db_path = Path(path)
    if not db_path.is_file():
        return {
            "ok": False,
            "path": str(db_path),
            "checks": {"database_exists": False},
            "errors": [f"数据库不存在: {db_path}"],
        }

    connection = sqlite3.connect(
        f"{db_path.resolve().as_uri()}?mode=ro", uri=True
    )
    try:
        counts = {
            table: connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            for table in TABLES
        }
        foreign_key_violations = connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()
        orphan_employees = connection.execute(
            "SELECT COUNT(*) FROM employees e "
            "LEFT JOIN departments d ON e.dept_id = d.dept_id "
            "WHERE d.dept_id IS NULL"
        ).fetchone()[0]
        empty_departments = connection.execute(
            "SELECT COUNT(*) FROM departments d "
            "LEFT JOIN employees e ON e.dept_id = d.dept_id "
            "WHERE e.emp_id IS NULL"
        ).fetchone()[0]
        invalid_managers = connection.execute(
            "SELECT COUNT(*) FROM departments d "
            "LEFT JOIN employees e ON d.manager_id = e.emp_id "
            "WHERE e.emp_id IS NULL"
        ).fetchone()[0]
        manager_mismatches = connection.execute(
            "SELECT COUNT(*) FROM departments d "
            "JOIN employees e ON d.manager_id = e.emp_id "
            "WHERE e.dept_id <> d.dept_id"
        ).fetchone()[0]
        bad_quarter_coverage = connection.execute(
            "SELECT COUNT(*) FROM employees e "
            "LEFT JOIN ("
            "  SELECT emp_id, COUNT(*) AS n, COUNT(DISTINCT quarter) AS q "
            "  FROM sales_performance GROUP BY emp_id"
            ") s ON s.emp_id = e.emp_id "
            "WHERE s.emp_id IS NULL OR s.n <> 2 OR s.q <> 2"
        ).fetchone()[0]
        quarters = [
            row[0]
            for row in connection.execute(
                "SELECT DISTINCT quarter FROM sales_performance "
                "ORDER BY quarter"
            )
        ]
        invalid_employee_rows = connection.execute(
            "SELECT COUNT(*) FROM employees "
            "WHERE salary IS NULL OR salary <= 0 "
            "OR hire_date IS NULL OR date(hire_date) IS NULL"
        ).fetchone()[0]
        invalid_sales_rows = connection.execute(
            "SELECT COUNT(*) FROM sales_performance "
            "WHERE sales_amount IS NULL OR sales_amount < 0 "
            "OR client_count IS NULL OR client_count < 0 "
            "OR quarter IS NULL "
            "OR quarter NOT IN ('2024Q3', '2024Q4')"
        ).fetchone()[0]

        checks = {
            "database_exists": True,
            "table_counts": counts == EXPECTED_COUNTS,
            "foreign_keys": not foreign_key_violations,
            "employees_have_departments": orphan_employees == 0,
            "departments_have_employees": empty_departments == 0,
            "managers_in_own_department": (
                invalid_managers == 0 and manager_mismatches == 0
            ),
            "two_quarters_per_employee": bad_quarter_coverage == 0,
            "expected_quarters": quarters == list(EXPECTED_QUARTERS),
            "valid_numeric_and_date_fields": (
                invalid_employee_rows == 0 and invalid_sales_rows == 0
            ),
        }
        errors = [name for name, passed in checks.items() if not passed]
        return {
            "ok": all(checks.values()),
            "path": str(db_path),
            "counts": counts,
            "quarters": quarters,
            "foreign_key_violations": len(foreign_key_violations),
            "orphan_employees": orphan_employees,
            "empty_departments": empty_departments,
            "invalid_managers": invalid_managers,
            "manager_mismatches": manager_mismatches,
            "bad_quarter_coverage": bad_quarter_coverage,
            "invalid_employee_rows": invalid_employee_rows,
            "invalid_sales_rows": invalid_sales_rows,
            "fixture_hash": fixture_hash(db_path),
            "checks": checks,
            "errors": errors,
        }
    except sqlite3.Error as exc:
        return {
            "ok": False,
            "path": str(db_path),
            "checks": {"schema_readable": False},
            "errors": [f"{type(exc).__name__}: {exc}"],
        }
    finally:
        connection.close()
