"""
Fetch analysis from the upstream source — AutoGen FunctionTool wrapper.

This is the ONLY entry point agents use to access upstream analysis data.
No agent may import analysis_source_provider directly.
"""

from __future__ import annotations

import json
import structlog
from dataclasses import asdict
from typing import Optional

from services.integrations.analysis_source_provider import (
    AnalysisSourceProvider,
    AnalysisSourceRecord,
    AnalysisSummary,
    AnalysisSignalInput,
    DatabaseAnalysisSource,
)

logger = structlog.get_logger()

# ── Module-level provider instance (set at startup) ──────────

_provider: Optional[AnalysisSourceProvider] = None


def configure_provider(provider: AnalysisSourceProvider) -> None:
    """Called once at app startup to inject the active backend."""
    global _provider
    _provider = provider
    logger.info("analysis_source_provider_configured", provider_type=type(provider).__name__)


def _get_provider() -> AnalysisSourceProvider:
    if _provider is None:
        raise RuntimeError("AnalysisSourceProvider not configured. Call configure_provider() at startup.")
    return _provider


# ── Public functions (used by agents / routes) ───────────────


async def fetch_latest_analysis(
    caller: str = "",
    limit: int = 5,
) -> list[dict]:
    """Fetch the N most-recent analysis records as dicts."""
    provider = _get_provider()
    logger.info("fetch_latest_analysis", caller=caller, limit=limit)
    records = await provider.fetch_latest(limit=limit)
    return [asdict(r) for r in records]


async def fetch_analysis_summary(
    caller: str = "",
    period: str = "daily",
) -> dict:
    """Fetch a condensed summary for the given period."""
    provider = _get_provider()
    logger.info("fetch_analysis_summary", caller=caller, period=period)
    summary = await provider.fetch_summary(period=period)
    return asdict(summary)


async def fetch_signal_inputs(
    caller: str = "",
    limit: int = 5,
) -> list[dict]:
    """Fetch pre-processed signal inputs for Signal_Strategist."""
    provider = _get_provider()
    logger.info("fetch_signal_inputs", caller=caller, limit=limit)
    inputs = await provider.to_signal_inputs(limit=limit)
    return [asdict(i) for i in inputs]


# ── AutoGen FunctionTool wrapper ─────────────────────────────

async def fetch_analysis_for_agent(query: str = "latest") -> str:
    """
    AutoGen-compatible function tool.

    Accepts a free-text query hint ("latest", "daily summary", "signal inputs")
    and returns a JSON string suitable for LLM consumption.
    """
    q = query.strip().lower()
    if "signal" in q:
        data = await fetch_signal_inputs(caller="agent_tool")
    elif "summary" in q or "daily" in q or "weekly" in q:
        period = "weekly" if "weekly" in q else "daily"
        data = await fetch_analysis_summary(caller="agent_tool", period=period)
    else:
        data = await fetch_latest_analysis(caller="agent_tool", limit=5)
    return json.dumps(data, ensure_ascii=False, default=str)
