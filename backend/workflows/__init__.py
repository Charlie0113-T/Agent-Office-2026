"""Workflow orchestration — defines and executes multi-agent workflows.

Workflows no longer start with an internal research step.
Step 1 is always "Fetch Analysis Source" (upstream bot data),
followed by "Normalize Analysis Input" by the orchestrator,
then Signal_Strategist interprets, then content agents draft.
"""

import json
import structlog
from typing import Any
from uuid import uuid4

from agents import get_agent, BaseAgent
from schemas import TaskRun
from services.tools.fetch_analysis_source import fetch_analysis_summary, fetch_signal_inputs

logger = structlog.get_logger()


class WorkflowStep:
    def __init__(self, order: int, agent_id: str, task_description: str, depends_on: list[int] | None = None):
        self.order = order
        self.agent_id = agent_id
        self.task_description = task_description
        self.depends_on = depends_on or []
        self.result: dict | None = None
        self.status: str = "pending"


# Special sentinel — step handled by the workflow engine, not an agent
FETCH_SOURCE_AGENT = "__fetch_analysis_source__"
NORMALIZE_AGENT = "__normalize_analysis_input__"


class Workflow:
    def __init__(self, workflow_type: str, steps: list[WorkflowStep]):
        self.workflow_id = uuid4().hex[:12]
        self.workflow_type = workflow_type
        self.steps = steps
        self.results: dict[int, Any] = {}
        self.status = "pending"

    async def execute(self, initial_context: dict | None = None) -> dict:
        self.status = "running"
        context = initial_context or {}

        for step in sorted(self.steps, key=lambda s: s.order):
            # Check dependencies
            for dep in step.depends_on:
                if dep not in self.results:
                    step.status = "blocked"
                    self.status = "failed"
                    logger.error("workflow_step_blocked", workflow=self.workflow_id, step=step.order, missing_dep=dep)
                    return {"status": "failed", "error": f"Step {step.order} blocked: dependency {dep} not completed"}

            # ── Built-in source fetch step ────────────────────
            if step.agent_id == FETCH_SOURCE_AGENT:
                logger.info("workflow_fetch_source", workflow=self.workflow_id, step=step.order)
                period = context.get("period", "daily")
                summary = await fetch_analysis_summary(caller=f"workflow:{self.workflow_type}", period=period)
                step.result = summary
                step.status = "waiting_review"
                self.results[step.order] = summary
                continue

            # ── Built-in normalization step ───────────────────
            if step.agent_id == NORMALIZE_AGENT:
                logger.info("workflow_normalize_input", workflow=self.workflow_id, step=step.order)
                raw = {}
                for dep in step.depends_on:
                    raw.update(self.results.get(dep, {}))
                normalized = {
                    "analysis_input": raw,
                    "key_points": raw.get("key_points", []),
                    "overall_phase": raw.get("overall_phase", ""),
                    "overall_confidence": raw.get("overall_confidence", 0),
                }
                step.result = normalized
                step.status = "waiting_review"
                self.results[step.order] = normalized
                continue

            # ── Normal agent step ─────────────────────────────
            agent = get_agent(step.agent_id)
            if not agent:
                step.status = "failed"
                self.status = "failed"
                logger.error("workflow_agent_not_found", agent_id=step.agent_id)
                return {"status": "failed", "error": f"Agent {step.agent_id} not found"}

            # Build input from context + dependency outputs
            step_input = {**context}
            for dep in step.depends_on:
                dep_output = self.results.get(dep, {})
                step_input.update(dep_output)

            logger.info("workflow_step_start", workflow=self.workflow_id, step=step.order, agent=step.agent_id)

            task_run = await agent.execute(step_input)
            step.result = task_run.output_data
            step.status = task_run.status.value
            self.results[step.order] = task_run.output_data

            if task_run.status.value == "failed":
                self.status = "failed"
                return {
                    "status": "failed",
                    "failed_step": step.order,
                    "error": task_run.error_message,
                    "partial_results": self.results,
                }

        self.status = "success"
        return {
            "status": "success",
            "workflow_id": self.workflow_id,
            "results": self.results,
        }


# ── Predefined Workflows ─────────────────────────────────────

def create_daily_monitoring_workflow() -> Workflow:
    return Workflow(
        workflow_type="daily_monitoring",
        steps=[
            WorkflowStep(1, FETCH_SOURCE_AGENT, "Fetch upstream analysis source (daily)"),
            WorkflowStep(2, NORMALIZE_AGENT, "Normalize analysis input", depends_on=[1]),
            WorkflowStep(3, "signal_strategist", "Interpret analysis and produce strategy decision", depends_on=[2]),
            WorkflowStep(4, "telegram_operator", "Draft Telegram update from strategy", depends_on=[2, 3]),
            WorkflowStep(5, "x_content_editor", "Draft X thread from strategy", depends_on=[2, 3]),
            WorkflowStep(6, "compliance_guard", "Review all drafts for compliance", depends_on=[4, 5]),
        ],
    )


def create_weekly_content_workflow() -> Workflow:
    return Workflow(
        workflow_type="weekly_content",
        steps=[
            WorkflowStep(1, FETCH_SOURCE_AGENT, "Fetch upstream analysis source (weekly)"),
            WorkflowStep(2, NORMALIZE_AGENT, "Normalize weekly analysis input", depends_on=[1]),
            WorkflowStep(3, "signal_strategist", "Weekly strategy summary and outlook", depends_on=[2]),
            WorkflowStep(4, "website_seo_editor", "Write weekly analysis article", depends_on=[2, 3]),
            WorkflowStep(5, "telegram_operator", "Draft weekly Telegram digest", depends_on=[2, 3]),
            WorkflowStep(6, "x_content_editor", "Draft weekly X summary", depends_on=[2, 3]),
            WorkflowStep(7, "youtube_content_producer", "Produce weekly YouTube video package", depends_on=[2, 3]),
            WorkflowStep(8, "growth_crm_manager", "Draft weekly newsletter email", depends_on=[2, 3]),
            WorkflowStep(9, "compliance_guard", "Review all weekly content", depends_on=[4, 5, 6, 7, 8]),
        ],
    )


def create_extreme_event_workflow() -> Workflow:
    return Workflow(
        workflow_type="extreme_market_event",
        steps=[
            WorkflowStep(1, FETCH_SOURCE_AGENT, "Emergency: fetch latest upstream analysis"),
            WorkflowStep(2, NORMALIZE_AGENT, "Normalize emergency analysis input", depends_on=[1]),
            WorkflowStep(3, "signal_strategist", "Rapid risk assessment", depends_on=[2]),
            WorkflowStep(4, "telegram_operator", "Draft urgent Telegram alert", depends_on=[2, 3]),
            WorkflowStep(5, "compliance_guard", "Fast-track compliance review", depends_on=[4]),
        ],
    )


def create_monthly_review_workflow() -> Workflow:
    return Workflow(
        workflow_type="monthly_review",
        steps=[
            WorkflowStep(1, FETCH_SOURCE_AGENT, "Fetch upstream analysis source (monthly)"),
            WorkflowStep(2, NORMALIZE_AGENT, "Normalize monthly analysis input", depends_on=[1]),
            WorkflowStep(3, "signal_strategist", "Monthly signal accuracy review", depends_on=[2]),
            WorkflowStep(4, "website_seo_editor", "Monthly review article", depends_on=[2, 3]),
            WorkflowStep(5, "youtube_content_producer", "Monthly YouTube review video", depends_on=[2, 3]),
            WorkflowStep(6, "growth_crm_manager", "Monthly report email", depends_on=[2, 3]),
            WorkflowStep(7, "compliance_guard", "Review monthly content", depends_on=[4, 5, 6]),
        ],
    )


WORKFLOW_FACTORIES = {
    "daily_monitoring": create_daily_monitoring_workflow,
    "weekly_content": create_weekly_content_workflow,
    "extreme_market_event": create_extreme_event_workflow,
    "monthly_review": create_monthly_review_workflow,
}


def create_workflow(workflow_type: str) -> Workflow | None:
    factory = WORKFLOW_FACTORIES.get(workflow_type)
    return factory() if factory else None
