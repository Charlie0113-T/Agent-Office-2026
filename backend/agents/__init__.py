"""Base agent class and agent registry for Agent Office agents."""

import structlog
from datetime import datetime, timezone
from uuid import uuid4
from typing import Any, Optional

from openai import AsyncOpenAI

from config import settings
from prompts import prompt_registry
from schemas import TaskRun, TaskStatus

# ── OFFICE_HANDBOOK operating rules injected into every agent call ──────────
# Key rules distilled from OFFICE_HANDBOOK v1.1 (2026-04-06)
HANDBOOK_RULES_BRIEF = (
    "\n\n【Agent Office OFFICE_HANDBOOK 工作守则 v1.1 — 强制遵守】\n"
    "▸ 数据诚信（最高优先级，硬性约束）：\n"
    "  · 严禁捏造、推测或编造任何数据、价格、指标或事实\n"
    "  · 无实时数据时必须明说：'当前无实时数据，以下为分析框架'\n"
    "  · 不确定时说'不确定'，不包装为事实\n"
    "▸ 数据来源优先级（严格遵循）：\n"
    "  1. 公司官方渠道：example.invalid（官网）、X @example_crypto（公司 X 账号）\n"
    "  2. Tavily API 实时搜索结果（含时间戳）\n"
    "  3. X API v2 实时推文\n"
    "  4. 通用知识（必须注明'基于通用知识，非实时数据'）\n"
    "▸ 合规边界：不直接建议买卖；涉及交易观点必须附【免责声明】（本内容仅供参考，不构成投资建议）。\n"
    "▸ 审批触发（必须明确提示需要 @approval_gateway 审批）：\n"
    "  · 影响 >500 用户的新策略/产品上线决策\n"
    "  · 置信度 <60% 的重大市场判断\n"
    "  · 任何预算超支或资源变更请求\n"
    "  · 存在合规争议或法律灰色地带的决策\n"
    "▸ 内容发布流程：草稿 → @compliance_guard 审查 → @approval_gateway 批准 → 发布。\n"
    "▸ 语言规则：跟随用户语言回答（中文提问→中文回答，English→English）。\n"
    "▸ 时区：所有时间以UTC 为基准。每日站会 08:00 UTC。\n"
    "▸ 回答标准：引用实时数据时标注来源和时间戳；简短直接；结论明确。"
)

logger = structlog.get_logger()


def get_model_client() -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=settings.dashscope_api_key,
        base_url=settings.dashscope_base_url,
    )


class BaseAgent:
    """Base class for all Agent Office agents."""

    agent_id: str = ""
    display_name: str = ""
    version: str = "1.0.0"

    def __init__(self):
        self.client = get_model_client()
        self.model = settings.dashscope_model

    def get_system_prompt(self) -> str:
        return prompt_registry.get(self.agent_id, "system") or ""

    async def run(self, input_data: dict) -> dict:
        """Execute the agent's main task. Override in subclasses."""
        # Default: if called with user_message (chat mode), respond conversationally
        user_message = input_data.get("user_message")
        if user_message is not None:
            reply = await self._chat(user_message)
            return {"reply": reply}
        raise NotImplementedError

    async def execute(self, input_data: dict) -> TaskRun:
        """Wrapped execution with logging, error handling, and status tracking."""
        task_run = TaskRun(
            agent_id=self.agent_id,
            model_name=self.model,
            prompt_version=self.version,
            input_data=input_data,
            status=TaskStatus.running,
        )

        logger.info("agent_run_start", agent=self.agent_id, run_id=task_run.run_id)
        start = datetime.now(timezone.utc)

        try:
            result = await self.run(input_data)
            task_run.output_data = result
            task_run.status = TaskStatus.waiting_review
            logger.info("agent_run_complete", agent=self.agent_id, run_id=task_run.run_id)
        except Exception as e:
            task_run.status = TaskStatus.failed
            task_run.error_message = str(e)
            logger.error("agent_run_failed", agent=self.agent_id, run_id=task_run.run_id, error=str(e))

        return task_run

    async def _chat(self, user_message: str, system_override: Optional[str] = None) -> str:
        """Call the LLM with the agent's system prompt + OFFICE_HANDBOOK rules."""
        base_prompt = system_override or self.get_system_prompt()
        system_prompt = base_prompt + HANDBOOK_RULES_BRIEF
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            temperature=0.3,
            max_tokens=4096,
        )
        return response.choices[0].message.content or ""


# Agent registry
_AGENT_REGISTRY: dict[str, BaseAgent] = {}


def register_agent(agent: BaseAgent):
    _AGENT_REGISTRY[agent.agent_id] = agent


def get_agent(agent_id: str) -> Optional[BaseAgent]:
    return _AGENT_REGISTRY.get(agent_id)


def list_agents() -> list[str]:
    return list(_AGENT_REGISTRY.keys())
