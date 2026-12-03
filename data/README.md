# 2.1 模拟企业数据库（数据层）

本目录只实现实验方案 **2.1 模拟企业数据库（数据层）**：用本地 SQLite 搭建三张典型企业表，生成固定规模的合成数据，并提供可复现的重建与一致性校验。

**范围说明：本目录不包含 Agent、Web 页面、Harness、故障注入、恢复策略或 SQL 安全工具。** 这些属于方案后续章节，不在本次 2.1 交付范围内。

- Python 3.10+，仅使用标准库，无第三方依赖。
- 所有数据均为确定性合成数据，不包含真实企业或个人信息。
- 数据规模固定为：5 个部门、20 名员工、40 条 2024Q3/Q4 业绩记录。

## 快速开始

在项目根目录运行：

```bash
python init_database.py
```

数据库不存在时会自动创建，随后执行一致性校验并打印报告。

```bash
# 强制删除旧库并按固定规则重建
python init_database.py --rebuild

# 只校验现有数据库，不创建也不重建
python init_database.py --verify

# 以 JSON 输出完整校验报告
python init_database.py --json

# 运行数据层单元测试
cd ..
python -m unittest discover -s data/tests -v
```

Windows PowerShell 如遇中文输出编码问题，可先设置：

```powershell
$env:PYTHONIOENCODING="utf-8"
```

## 数据规模

| 表 | 行数 | 说明 |
|---|---:|---|
| `departments` | 5 | 销售部、技术部、市场部、财务部、人力资源部 |
| `employees` | 20 | 每部门 4 人，员工编号 101–120 |
| `sales_performance` | 40 | 每名员工 2024Q3、2024Q4 各 1 条 |

## 表结构

三张表严格对应方案 2.1 给出的 schema：

- `departments(dept_id, dept_name, manager_id, location)`
- `employees(emp_id, emp_name, dept_id, job_title, salary, hire_date)`
- `sales_performance(record_id, emp_id, quarter, sales_amount, client_count)`

`employees.dept_id` 外键引用 `departments.dept_id`；`sales_performance.emp_id` 外键引用 `employees.emp_id`。`departments.manager_id` 按方案 schema 不设外键，由数据生成规则和校验脚本保证其指向本部门员工。

## 确定性生成规则

所有行由 `database.py` 中的固定公式生成，不使用随机数：

- **部门**：5 行固定数据；部门经理分别为员工 101、105、109、113、117。
- **员工**：第 `i` 名员工（`i = 0..19`）
  - `emp_id = 101 + i`
  - `dept_id = i // 4 + 1`
  - 每部门第 0 号员工为部门经理
  - `salary = 18000 + dept_id * 1300 + (i % 4) * 2400 + i * 170`
  - `hire_date` 由 `i` 的固定表达式生成，均为合法日期
- **业绩**：每名员工两条记录
  - `2024Q3: 60000 + i * 3700 + dept_id * 1100`
  - `2024Q4: 70000 + i * 4300 + dept_id * 900`
  - `record_id` 从 1001 连续递增到 1040
  - `client_count` 由 `i` 的固定取模表达式生成

因此重复执行 `--rebuild` 会得到完全相同的 schema 和数据，`fixture SHA-256` 保持不变。

## 一致性校验

`python init_database.py` 会执行 9 项检查：

1. 数据库文件存在；
2. 三张表行数分别为 5/20/40；
3. `PRAGMA foreign_key_check` 无违规；
4. 每名员工的 `dept_id` 都能在部门表中找到；
5. 每个部门至少有 1 名员工；
6. 每个部门的 `manager_id` 指向本部门员工；
7. 每名员工恰好有 2 条业绩记录，且覆盖 2 个不同季度；
8. 季度集合恰为 `2024Q3`、`2024Q4`；
9. 薪资、业绩金额、客户数为合法非负值，入职日期可解析。

## 输出示例

```text
数据库: ...\data\enterprise.db
表行数: departments=5, employees=20, sales_performance=40
季度: 2024Q3, 2024Q4
外键违规: 0
fixture SHA-256: d2df3f44ca8aecac5fea9e88970048a69ca68769c659659af34c2beeab6ffd1d
一致性检查: 9/9 通过
  [OK] database_exists
  [OK] table_counts
  [OK] foreign_keys
  [OK] employees_have_departments
  [OK] departments_have_employees
  [OK] managers_in_own_department
  [OK] two_quarters_per_employee
  [OK] expected_quarters
  [OK] valid_numeric_and_date_fields
```

## 文件说明

| 文件 | 用途 |
|---|---|
| `schema.sql` | 三张表的 DDL，严格对应方案 2.1 |
| `database.py` | 确定性数据、数据库重建、fixture 哈希、一致性校验 |
| `init_database.py` | 创建/重建/校验命令行 |
| `tests/test_database.py` | 数据层单元测试 |
| `enterprise.db` | 生成后的 SQLite 数据库（仓库路径为 `data/enterprise.db`） |
| `docs/section_2.1_database.md` | 可直接用于报告的 2.1 节说明 |

## 说明

- `enterprise.db` 是生成产物，可在本目录用 `python init_database.py --rebuild` 重建。
- `fixture SHA-256` 对 schema 列和数据行做规范化 JSON 编码后计算，用于检查重建结果是否一致。
- 本数据层只负责“数据”，不实现 2.2 的 MCP 工具定义、SQL 只读校验或 3.x 的恢复策略。
