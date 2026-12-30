"""X Content Editor — adapts approved content for X/Twitter."""

import json
from agents import BaseAgent, register_agent
from agents._shared_context import get_market_context_brief


class XContentEditor(BaseAgent):
    agent_id = "x_content_editor"
    display_name = "X Content Editor"
    version = "1.0.0"

    async def run(self, input_data: dict) -> dict:
        if "user_message" in input_data:
            context = get_market_context_brief()
            msg = context + input_data["user_message"] if context else input_data["user_message"]
            reply = await self._chat(msg)
            return {"reply": reply}
        strategy = input_data.get("strategy_decision", {})
        snapshot = input_data.get("market_snapshot", {})

        prompt = (
            "Create an X/Twitter thread from the following strategy content.\n\n"
            f"Strategy: {json.dumps(strategy, ensure_ascii=False)}\n"
            f"Market context: {json.dumps(snapshot, ensure_ascii=False)}\n\n"
            "Requirements:\n"
            "- Thread of 3-5 tweets, each ≤ 280 characters\n"
            "- First tweet must be a strong, factual hook\n"
            "- No engagement bait, no hype, no trade calls\n"
            "- Include data points where possible\n"
            "- Last tweet: disclaimer + source link\n\n"
            "Output JSON:\n"
            '{"title": "...", "body": "tweet1\\n---\\ntweet2\\n---\\ntweet3", "thread_count": N}'
        )

        response = await self._chat(prompt)

        try:
            content = json.loads(response)
        except json.JSONDecodeError:
            content = {"title": "Market Update", "body": response, "thread_count": 1}

        content["channel"] = "x"
        return content


register_agent(XContentEditor())
