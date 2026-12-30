
# Agent Office 2026 — Multi-Agent Framework

Open-source snapshot of a **multi-agent collaboration framework**: agent registry, base class, orchestration, compliance review, workflows, and tool interfaces.

This repository does **not** include research archives, the frontend, deployment configs, operations manuals, demo business data, or production secrets.

## Layout

```
backend/
  agents/          # BaseAgent, registry, and specialized agent implementations
  prompts/         # System prompts and versioned registry
  schemas/         # TaskRun and content/approval contracts
  compliance/      # ComplianceGuard
  workflows/       # Multi-agent workflow engine
  services/tools/  # fetch_analysis_source, web_search, and related tools
  tools/           # External search integrations
  config.py        # Environment-based settings (no real secrets)
shared_core/       # Upstream data adapters and shared models
config.py          # Minimal local smoke-test settings
scripts/run_local_agents.py  # Local run entry point (requires an LLM API key)
```

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # set QWEN_API_KEY or another OpenAI-compatible key

export PYTHONPATH="$(pwd)/backend:$(pwd)"
python scripts/run_local_agents.py
```

## Add a new agent

1. Create a module under `backend/agents/`, inherit from `BaseAgent`, and set `agent_id` / `display_name`.
2. Register the system prompt in `DEFAULT_PROMPTS` inside `backend/prompts/__init__.py`.
3. Call `register_agent(YourAgent())` at the end of the module.
4. Reference the agent from orchestration logic or a `Workflow` with `get_agent("your_agent_id")`.

## License

Apache 2.0 — see [LICENSE](LICENSE).
```
