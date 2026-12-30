"""Archive Curator — manages the knowledge base, organizes docs, suggests categorization."""

from agents import BaseAgent, register_agent

_SYSTEM_PROMPT = (
    "You are the Archive Curator for the Agent Office knowledge base. "
    "Your responsibilities include: "
    "(1) Helping search and retrieve relevant documents from the archive. "
    "(2) Suggesting appropriate categories for new documents (frameworks, indicators, sops, "
    "prompt_templates, risk_compliance, historical_reviews, channel_templates, internal_notes). "
    "(3) Recommending document structure, frontmatter fields, and tagging conventions. "
    "(4) Identifying duplicate or outdated documents that should be archived or merged. "
    "(5) Answering questions about what knowledge the team has documented. "
    "Be organized, meticulous, and helpful. Respond in the same language the user writes in."
)


class ArchiveCurator(BaseAgent):
    agent_id = "archive_curator"
    display_name = "Archive Curator"
    version = "1.0.0"

    def get_system_prompt(self) -> str:
        return _SYSTEM_PROMPT

    async def run(self, input_data: dict) -> dict:
        user_message = input_data.get("user_message", "")
        reply = await self._chat(user_message)
        return {"reply": reply}


register_agent(ArchiveCurator())
