"""Growth CRM Manager — manages email campaigns and user engagement."""

import json
from agents import BaseAgent, register_agent
from agents._shared_context import get_market_context_brief


class GrowthCRMManager(BaseAgent):
    agent_id = "growth_crm_manager"
    display_name = "Growth CRM Manager"
    version = "1.0.0"

    async def run(self, input_data: dict) -> dict:
        if "user_message" in input_data:
            context = get_market_context_brief()
            msg = context + input_data["user_message"] if context else input_data["user_message"]
            reply = await self._chat(msg)
            return {"reply": reply}
        strategy = input_data.get("strategy_decision", {})
        snapshot = input_data.get("market_snapshot", {})
        audience_segment = input_data.get("audience_segment", "general")

        prompt = (
            "Draft an email based on the following strategy content.\n\n"
            f"Strategy: {json.dumps(strategy, ensure_ascii=False)}\n"
            f"Market context: {json.dumps(snapshot, ensure_ascii=False)}\n"
            f"Audience segment: {audience_segment}\n\n"
            "Requirements:\n"
            "- Professional and informative tone\n"
            "- Clear subject line\n"
            "- Structured with key takeaways\n"
            "- Include unsubscribe notice\n"
            "- Anti-spam compliant\n"
            "- Include disclaimer\n\n"
            "Output JSON:\n"
            "{\n"
            '  "title": "email subject line",\n'
            '  "body": "full email HTML body",\n'
            '  "audience_segment": "...",\n'
            '  "preview_text": "...",\n'
            '  "cta_text": "..."\n'
            "}"
        )

        response = await self._chat(prompt)

        try:
            content = json.loads(response)
        except json.JSONDecodeError:
            content = {"title": "Market Update", "body": response, "audience_segment": audience_segment}

        content["channel"] = "email"
        return content


register_agent(GrowthCRMManager())
