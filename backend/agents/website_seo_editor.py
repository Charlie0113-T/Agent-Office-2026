"""Website SEO Editor — produces SEO-optimized articles."""

import json
from agents import BaseAgent, register_agent
from agents._shared_context import get_market_context_brief


class WebsiteSEOEditor(BaseAgent):
    agent_id = "website_seo_editor"
    display_name = "Website SEO Editor"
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
            "Write an SEO-optimized article based on the following strategy and research.\n\n"
            f"Strategy: {json.dumps(strategy, ensure_ascii=False)}\n"
            f"Market context: {json.dumps(snapshot, ensure_ascii=False)}\n\n"
            "Requirements:\n"
            "- 800-1500 words\n"
            "- Proper H1, H2, H3 structure\n"
            "- Educational and research-oriented tone\n"
            "- No clickbait title\n"
            "- Include SEO keywords naturally\n"
            "- Include data tables or key metrics\n"
            "- Add disclaimer section\n"
            "- Suggest meta description (≤160 chars)\n\n"
            "Output JSON:\n"
            "{\n"
            '  "title": "...",\n'
            '  "body": "full article in markdown",\n'
            '  "meta_description": "...",\n'
            '  "seo_keywords": ["...", "..."],\n'
            '  "word_count": N\n'
            "}"
        )

        response = await self._chat(prompt)

        try:
            content = json.loads(response)
        except json.JSONDecodeError:
            content = {"title": "Market Analysis", "body": response, "meta_description": "", "seo_keywords": []}

        content["channel"] = "website"
        return content


register_agent(WebsiteSEOEditor())
