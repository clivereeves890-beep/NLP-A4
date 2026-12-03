"""2.1 数据层命令行：创建、重建并校验模拟企业数据库。

用法::

    python init_database.py              # 不存在则创建，然后校验
    python init_database.py --rebuild    # 强制删除并重建，然后校验
    python init_database.py --verify     # 只校验现有数据库，不创建
    python init_database.py --json       # 以 JSON 输出校验报告
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

from database import (
    DEFAULT_DB_PATH,
    ensure_database,
    initialize_database,
    verify_database,
)


def print_report(report: Dict[str, Any]) -> None:
    print(f"数据库: {report['path']}")
    if not report.get("checks", {}).get("database_exists", False):
        for error in report.get("errors", []):
            print(f"错误: {error}")
        return

    counts = report["counts"]
    print(
        "表行数: "
        f"departments={counts['departments']}, "
        f"employees={counts['employees']}, "
        f"sales_performance={counts['sales_performance']}"
    )
    print(f"季度: {', '.join(report['quarters'])}")
    print(f"外键违规: {report['foreign_key_violations']}")
    print(f"fixture SHA-256: {report['fixture_hash']}")

    checks = report["checks"]
    passed = sum(1 for value in checks.values() if value)
    print(f"一致性检查: {passed}/{len(checks)} 通过")
    for name, value in checks.items():
        mark = "OK" if value else "FAIL"
        print(f"  [{mark}] {name}")
    if report.get("errors"):
        print(f"失败项: {', '.join(report['errors'])}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="创建、重建并校验 2.1 模拟企业 SQLite 数据库"
    )
    parser.add_argument(
        "--db",
        default=str(DEFAULT_DB_PATH),
        help=f"数据库路径（默认: {DEFAULT_DB_PATH}）",
    )
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--rebuild",
        action="store_true",
        help="删除现有数据库并按固定规则重建",
    )
    action.add_argument(
        "--verify",
        action="store_true",
        help="只校验现有数据库，不创建也不重建",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="以 JSON 输出完整校验报告",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    db_path = Path(args.db)

    if args.verify:
        report = verify_database(db_path)
    elif args.rebuild:
        initialize_database(db_path)
        report = verify_database(db_path)
    else:
        ensure_database(db_path)
        report = verify_database(db_path)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    else:
        print_report(report)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
