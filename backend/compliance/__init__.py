"""Compliance Guard — reviews all content before publication."""

import json
from agents import BaseAgent, register_agent


class ComplianceGuard(BaseAgent):
    agent_id = "compliance_guard"
    display_name = "Compliance Guard"
    version = "1.0.0"

    COMPLIANCE_RULES = [
        "No exaggerated claims or return promises",
        "All data must be cited or from verified source agent",
        "No emotional manipulation or fear-mongering",
        "Required disclaimers must be present",
        "Core conclusions must match source research",
        "No unauthorized trading advice",
        "Content must be reproducible and auditable",
        "Language must be measured and professional",
    ]

    async def run(self, input_data: dict) -> dict:
        content = input_data.get("content", {})
        source_strategy = input_data.get("source_strategy", {})

        rules_text = "\n".join(f"- {r}" for r in self.COMPLIANCE_RULES)

        prompt = (
            "Review the following content draft for compliance violations.\n\n"
            f"Content: {json.dumps(content, ensure_ascii=False)}\n"
            f"Source strategy: {json.dumps(source_strategy, ensure_ascii=False)}\n\n"
            f"Compliance rules:\n{rules_text}\n\n"
            "Output JSON:\n"
            "{\n"
            '  "passed": true/false,\n'
            '  "issues": [\n'
            '    {"rule": "...", "severity": "critical|warning|info", "description": "...", "suggestion": "..."}\n'
            "  ],\n"
            '  "overall_risk": "low|medium|high",\n'
            '  "recommendation": "approve|revise|reject"\n'
            "}"
        )

        response = await self._chat(prompt)

        try:
            report = json.loads(response)
        except json.JSONDecodeError:
            report = {"passed": False, "issues": [{"rule": "parse_error", "severity": "critical", "description": "Could not parse compliance check"}], "overall_risk": "high", "recommendation": "revise"}

        return report


register_agent(ComplianceGuard())
