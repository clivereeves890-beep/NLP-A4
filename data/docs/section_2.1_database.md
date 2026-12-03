# 2.1 模拟企业数据库（数据层）

## 2.1.1 设计目标

使用本地 SQLite 搭建轻量模拟企业数据库，无需额外服务。数据库包含 3 张典型企业表，覆盖单表查询、联表查询和聚合查询场景；固定生成 5 个部门、20 名员工、40 条 2024Q3/Q4 业绩记录，并通过自动化校验保证数据一致性。

本数据层只负责数据本身，不包含 MCP 工具、SQL 安全校验、Agent 循环、故障注入或 Web 页面。

## 2.1.2 数据库表结构

三张表严格对应实验方案给出的 schema：

| 表 | 字段 | 说明 |
|---|---|---|
| `departments` | `dept_id`（主键）、`dept_name`、`manager_id`、`location` | 部门及部门经理 |
| `employees` | `emp_id`（主键）、`emp_name`、`dept_id`、`job_title`、`salary`、`hire_date` | 员工及所属部门 |
| `sales_performance` | `record_id`（主键）、`emp_id`、`quarter`、`sales_amount`、`client_count` | 员工季度业绩 |

```sql
CREATE TABLE departments (
    dept_id INT PRIMARY KEY,
    dept_name VARCHAR(50) NOT NULL,
    manager_id INT,
    location VARCHAR(50)
);

CREATE TABLE employees (
    emp_id INT PRIMARY KEY,
    emp_name VARCHAR(50) NOT NULL,
    dept_id INT,
    job_title VARCHAR(50),
    salary DECIMAL(10,2),
    hire_date DATE,
    FOREIGN KEY (dept_id) REFERENCES departments(dept_id)
);

CREATE TABLE sales_performance (
    record_id INT PRIMARY KEY,
    emp_id INT,
    quarter VARCHAR(10),
    sales_amount DECIMAL(12,2),
    client_count INT,
    FOREIGN KEY (emp_id) REFERENCES employees(emp_id)
);
```

外键关系：

- `employees.dept_id → departments.dept_id`
- `sales_performance.emp_id → employees.emp_id`

`departments.manager_id` 按方案 schema 不设外键，由数据生成规则保证其指向本部门员工，并在校验阶段检查。

## 2.1.3 数据规模与生成规则

| 表 | 行数 | 规则 |
|---|---:|---|
| `departments` | 5 | 固定 5 个部门；经理分别为员工 101、105、109、113、117 |
| `employees` | 20 | 每部门 4 人，`emp_id = 101..120`，`dept_id = i // 4 + 1` |
| `sales_performance` | 40 | 每名员工 2024Q3、2024Q4 各 1 条，`record_id = 1001..1040` |

所有数据由固定公式生成，不使用随机数。主要规则如下（`i = 0..19`）：

- 员工薪资：`18000 + dept_id * 1300 + (i % 4) * 2400 + i * 170`
- 入职日期：由 `i` 的固定表达式生成，均为合法 ISO 日期
- 2024Q3 业绩：`60000 + i * 3700 + dept_id * 1100`
- 2024Q4 业绩：`70000 + i * 4300 + dept_id * 900`
- 客户数：由 `i` 的固定取模表达式生成

同一套规则重复执行会得到完全相同的 schema 和数据。

## 2.1.4 一致性保证

`init_database.py` 执行 9 项只读检查：

1. 数据库文件存在；
2. 三张表行数分别为 5/20/40；
3. `PRAGMA foreign_key_check` 无违规；
4. 每名员工的 `dept_id` 都能在部门表中找到；
5. 每个部门至少有 1 名员工；
6. 每个部门的 `manager_id` 指向本部门员工；
7. 每名员工恰好有 2 条业绩记录，且覆盖 2 个不同季度；
8. 季度集合恰为 `2024Q3`、`2024Q4`；
9. 薪资、业绩金额、客户数为合法非负值，入职日期可解析。

当前数据库的校验结果为 **9/9 通过**，外键违规数为 0。

## 2.1.5 可复现性与 fixture 哈希

运行：

```bash
python init_database.py --rebuild
```

会删除旧库、按 `schema.sql` 和固定行集重建，然后打印：

```text
表行数: departments=5, employees=20, sales_performance=40
季度: 2024Q3, 2024Q4
外键违规: 0
fixture SHA-256: d2df3f44ca8aecac5fea9e88970048a69ca68769c659659af34c2beeab6ffd1d
一致性检查: 9/9 通过
```

`fixture SHA-256` 对三张表的 schema 列和数据行做规范化 JSON 编码后计算。重复重建后哈希保持不变，可用于检查数据库是否被意外修改。

## 2.1.6 样例查询

**各部门人数与平均月薪**

```sql
SELECT d.dept_name, COUNT(e.emp_id), ROUND(AVG(e.salary), 2)
FROM departments d
JOIN employees e ON d.dept_id = e.dept_id
GROUP BY d.dept_id, d.dept_name
ORDER BY d.dept_id;
```

| 部门 | 人数 | 平均月薪 |
|---|---:|---:|
| 销售部 | 4 | 23155.00 |
| 技术部 | 4 | 25135.00 |
| 市场部 | 4 | 27115.00 |
| 财务部 | 4 | 29095.00 |
| 人力资源部 | 4 | 31075.00 |

**季度汇总**

```sql
SELECT quarter, COUNT(*), SUM(sales_amount), AVG(sales_amount), SUM(client_count)
FROM sales_performance
GROUP BY quarter
ORDER BY quarter;
```

| 季度 | 记录数 | 总业绩 | 平均业绩 | 客户总数 |
|---|---:|---:|---:|---:|
| 2024Q3 | 20 | 1969000.00 | 98450.00 | 220 |
| 2024Q4 | 20 | 2271000.00 | 113550.00 | 242 |

**2024Q4 业绩前 3 名**

```sql
SELECT e.emp_name, d.dept_name, s.sales_amount
FROM sales_performance s
JOIN employees e ON s.emp_id = e.emp_id
JOIN departments d ON e.dept_id = d.dept_id
WHERE s.quarter = '2024Q4'
ORDER BY s.sales_amount DESC
LIMIT 3;
```

| 员工 | 部门 | 2024Q4 业绩 |
|---|---|---:|
| 唐磊 | 人力资源部 | 156200.00 |
| 高悦 | 人力资源部 | 151900.00 |
| 罗成 | 人力资源部 | 147600.00 |

上述排名由确定性合成公式产生，仅用于验证查询能力，不代表真实业务表现。

## 2.1.7 说明与局限

- 数据为合成数据，不含真实企业或个人信息。
- 数据规模较小，适合功能验证、故障注入实验和教学演示，不适合统计推断。
- 本数据层不实现 2.2 的 MCP 工具定义、SQL 只读校验，也不实现 3.x 的恢复策略；这些由后续模块负责。
- 仓库中的 `data/enterprise.db` 是生成产物，可从仓库根目录通过 `python data/init_database.py --rebuild` 重建。
