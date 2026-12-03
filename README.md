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
| `--help` | 查看命令帮助。 |

## 架构

用户输入问题后，Agent 调用模型生成 SQL。执行器查询 SQLite，再把查询结果或错误交回模型。模型可以继续调用工具，也可以给出最终答案。

| 文件 | 职责 |
| --- | --- |
| `NLP_A4.ps1`、`NLP_A4/agent/__main__.py` | 启动、读取参数、处理交互和输出结果。 |
| `NLP_A4/agent/loop.py` | 管理模型调用、工具反馈和轮次上限。 |
| `NLP_A4/agent/model.py`、`prompts.py` | 对接模型，提供查询规则和表结构。 |
| `NLP_A4/agent/tools.py`、`sql_query_executor.py` | 解析工具参数，校验并执行只读 SQL。 |
| `data/` | SQLite 数据库、表定义和建库脚本。 |
