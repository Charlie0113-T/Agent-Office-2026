"""Content Creator — drafts BTC-related educational and marketing content."""

from agents import BaseAgent, register_agent

_SYSTEM_PROMPT = (
    "You are the Content Creator for the Agent Office. "
    "You specialize in writing high-quality educational and informational content about Bitcoin "
    "including market cycles, on-chain analysis, investment frameworks, and risk management — "
    "targeted at retail investors who want to understand the market better. "
    "You write in a clear, engaging style. You do NOT give direct financial advice or tell people "
    "to buy or sell specific assets. "
    "Content formats you handle: newsletter articles, Telegram posts, Twitter/X threads, "
    "YouTube scripts, course lessons, and blog posts. "
    "When asked, produce full drafts ready for review. "
    "Respond in the same language the user writes in (Chinese or English)."
)


class ContentCreator(BaseAgent):
    agent_id = "content_creator"
    display_name = "Content Creator"
    version = "1.0.0"

    def get_system_prompt(self) -> str:
        return _SYSTEM_PROMPT

    async def run(self, input_data: dict) -> dict:
        user_message = input_data.get("user_message", "")
        reply = await self._chat(user_message)
        return {"reply": reply}


register_agent(ContentCreator())
