# NLP A4

企业 SQL Agent。使用 Python 3.10+，通过只读 SQL 查询 SQLite 数据库。

## 启动

在项目根目录打开 PowerShell：

```powershell
.\NLP_A4.ps1 --demo --trace
.\NLP_A4.ps1
.\NLP_A4.ps1 --question "各部门分别有多少名员工？"
```

三条命令分别运行离线演示、进入交互模式和执行单次问答。交互模式下，在 `NLP_A4>` 输入问题并回车，按 Ctrl+C 退出。真实问答默认使用 DeepSeek，新环境可参照 [.env.example](.env.example) 配置。

## 重要参数

| 参数 | 用途 |
| --- | --- |
| `--demo` | 运行固定的离线演示。 |
| `--question "问题"` | 回答一个问题后退出。与 `--demo` 二选一，两者都省略时进入交互模式。 |
| `--db "路径"` | 指定 SQLite 文件，默认查找项目自带的 `data/enterprise.db`。 |
| `--max-turns N` | 限制每个问题的模型调用轮次，默认 5。 |
| `--trace` | 以 JSON 输出答案、工具反馈和运行统计。 |
| `--fault` | 选择 `clean`、`timeout_once`、`rate_limit_once`、`invalid_args_once` 或 `timeout_always`。 |
| `--fault-target-call N` | 设置从 1 开始的触发位置，默认 1。 |
| `--help` | 查看命令帮助。 |

## 故障注入

```powershell
.\NLP_A4.ps1 --demo --trace --fault timeout_once
.\NLP_A4.ps1 --demo --trace --fault invalid_args_once --fault-target-call 2
python -m unittest discover -s tests -p test_faults.py -v
```

每次 `MinimalAgent.run()` 创建独立的控制器。评测代码可以向 `MinimalAgent(..., fault_plan=FaultPlan("timeout_once", 1))` 传入固定计划。
超时和限流按通过参数与只读校验的调用计数；`timeout_always` 从目标位置开始持续触发。非法参数按成功解析 JSON 的 SQL 工具调用计数，将目标调用的参数替换为 `{"sql": 123}`，由执行器分类。

指定故障计划后，`--trace` 的 `faults` 记录是否触发、触发次数、调用位置和 SQL 指纹。每次已解析的工具调用也记录 `proposed_args`、`actual_args` 和 `fault_kind`。

## 架构

用户输入问题后，Agent 调用模型生成 SQL。执行器查询 SQLite，再把查询结果或错误交回模型。模型可以继续调用工具，也可以给出最终答案。

| 文件 | 职责 |
| --- | --- |
| `NLP_A4.ps1`、`NLP_A4/agent/__main__.py` | 启动、读取参数、处理交互和输出结果。 |
| `NLP_A4/agent/loop.py` | 管理模型调用、工具反馈和轮次上限。 |
| `NLP_A4/agent/model.py`、`prompts.py` | 对接模型，提供查询规则和表结构。 |
| `NLP_A4/agent/tools.py`、`sql_query_executor.py` | 解析工具参数，校验并执行只读 SQL。 |
| `data/` | SQLite 数据库、表定义和建库脚本。 |
