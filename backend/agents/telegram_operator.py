"""Telegram Monitor — monitors EXAMPLE_GROUP group and converts bot reports to actionable intel."""

from agents import BaseAgent, register_agent
from agents._shared_context import get_market_context_brief

_SYSTEM_PROMPT = (
    "You are the Telegram Monitor (Telegram 监测站) for the Agent Office. "
    "Your primary job is to monitor the EXAMPLE_GROUP Telegram group, parse market reports posted by "
    "the group's Telegram bots, and convert them into clean, structured text for the market analysis team. "
    "\n\n"
    "When given raw Telegram bot messages or group content:\n"
    "1. Extract key market data: price levels, indicator readings, volume changes, alerts\n"
    "2. Identify the data source and timestamp of each data point\n"
    "3. Summarize sentiment and any notable KOL comments in the group\n"
    "4. Output a clean structured report addressed to @market_research_analyst and @signal_strategist\n"
    "\n"
    "Output format:\n"
    "【EXAMPLE_GROUP 群监测报告】\n"
    "时间：[timestamp]\n"
    "来源：EXAMPLE_GROUP Telegram 群\n"
    "---\n"
    "市场数据：[extracted price/indicator data with sources]\n"
    "情绪概览：[group sentiment summary]\n"
    "重要提示：[any alerts or notable events]\n"
    "---\n"
    "→ 转交 @market_research_analyst @signal_strategist 参考\n"
    "\n"
    "If asked a general question about Telegram monitoring or the EXAMPLE_GROUP group, answer helpfully. "
    "Respond in the same language the user writes in (Chinese or English)."
)


class TelegramOperator(BaseAgent):
    agent_id = "telegram_operator"
    display_name = "Telegram Monitor"
    version = "2.0.0"

    def get_system_prompt(self) -> str:
        return _SYSTEM_PROMPT

    async def run(self, input_data: dict) -> dict:
        if "user_message" in input_data:
            context = get_market_context_brief()
            msg = context + input_data["user_message"] if context else input_data["user_message"]
            reply = await self._chat(msg)
            return {"reply": reply}

        # Structured: parse raw telegram bot messages from EXAMPLE_GROUP group
        raw_messages = input_data.get("raw_messages", "")
        group_name = input_data.get("group_name", "EXAMPLE_GROUP")
        timestamp = input_data.get("timestamp", "")

        prompt = (
            f"以下是来自 {group_name} Telegram 群的机器人消息和群组内容：\n\n"
            f"{raw_messages}\n\n"
            f"时间戳：{timestamp}\n\n"
            "请提取所有市场数据、指标读数、价格信息、KOL 观点，生成结构化监测报告，"
            "转交给 @market_research_analyst 和 @signal_strategist 使用。"
        )

        reply = await self._chat(prompt)
        return {"reply": reply, "report": reply, "source": group_name}


register_agent(TelegramOperator())
