# Agent Office 2026 — Multi-Agent Framework

开源快照：**多 Agent 协作框架**（注册表、基类、编排、合规审查、工作流与工具接口）。

本仓库**不包含**：研究档案、前端、部署配置、运维手册、演示业务数据或生产密钥。

## 目录结构

```
backend/
  agents/          # BaseAgent、注册表、各专职 Agent 实现
  prompts/         # 系统提示与版本化注册
  schemas/         # TaskRun、内容/审批等契约
  compliance/      # ComplianceGuard
  workflows/       # 多 Agent 工作流引擎
  services/tools/  # fetch_analysis_source、web_search 等
  tools/           # 外部搜索等集成
  config.py        # 环境变量配置（无真实密钥）
shared_core/       # 上游数据适配层与共享模型
config.py          # 本地 smoke 用最小配置
scripts/run_local_agents.py  # 本地试跑（需 LLM API Key）
```

## 快速开始

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # 填入 QWEN_API_KEY 或兼容 OpenAI API

export PYTHONPATH="$(pwd)/backend:$(pwd)"
python scripts/run_local_agents.py
```

## 扩展新 Agent

1. 在 `backend/agents/` 新建模块，继承 `BaseAgent`，设置 `agent_id` / `display_name`
2. 在 `backend/prompts/__init__.py` 的 `DEFAULT_PROMPTS` 注册 system 提示
3. 模块末尾 `register_agent(YourAgent())`
4. 在编排逻辑或 `Workflow` 中引用 `get_agent("your_agent_id")`

## License

MIT — 见 [LICENSE](LICENSE)。