"""
web_search — unified web search tool for AutoGen agents
=========================================================

This is the ONLY entry-point for web search within the agent system.
Individual agents (Market_Research_Analyst, Website_SEO_Editor) must call
``search_web()`` rather than constructing Tavily requests themselves.

Allowed callers
---------------
+--------------------------+------------------+----------------------------------+
| Agent                    | May call?        | Notes                            |
+==========================+==================+==================================+
| Market_Research_Analyst  | YES              | Supplementary research           |
| Website_SEO_Editor       | YES              | Topic / keyword research         |
| Chief_Orchestrator       | NO               | Delegates to sub-agents only     |
| Signal_Strategist        | RESTRICTED       | Must process via research layer; |
|                          |                  | must not use raw results as      |
|                          |                  | final conclusions                |
| All other agents         | NO               | Request via Market_Research if   |
|                          |                  | needed                           |
+--------------------------+------------------+----------------------------------+

Audit logging
-------------
Every call is logged via Python logging with::

    [web_search] caller=<str> query=<str> results=<int> ok=<bool>
    duration=<float>s

Structured audit records should additionally be written to the ``audit_logs``
table by the caller's service layer (not handled here to avoid coupling).

Usage — from a FastAPI route
-----------------------------
    from backend.services.tools.web_search import search_web

    async def my_endpoint(...):
        result = await search_web(
            query="bitcoin miner capitulation 2024",
            caller="Market_Research_Analyst",
            topic="finance",
        )
        if result.ok:
            context = result.to_context_text()

Usage — as an AutoGen FunctionTool
-----------------------------------
    from autogen_core.tools import FunctionTool
    from backend.services.tools.web_search import search_web_for_agent

    tool = FunctionTool(search_web_for_agent, description="Search the web via Tavily")
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Optional

from services.integrations.tavily_client import (
    TavilyClient,
    TavilySearchResponse,
    TavilySearchResult,
)

logger = logging.getLogger(__name__)

# Re-export types for convenience
WebSearchResult = TavilySearchResult
WebSearchResponse = TavilySearchResponse

# Module-level client singleton (lazy-initialised)
_client: Optional[TavilyClient] = None


def _get_client() -> TavilyClient:
    global _client
    if _client is None:
        _client = TavilyClient()
    return _client


async def search_web(
    query: str,
    *,
    caller: str = "unknown",
    topic: Optional[str] = None,
    max_results: Optional[int] = None,
    search_depth: str = "basic",
    include_answer: bool = False,
    include_domains: Optional[list[str]] = None,
    exclude_domains: Optional[list[str]] = None,
) -> WebSearchResponse:
    """
    Perform a web search via Tavily with unified error handling and audit logging.

    Parameters
    ----------
    query:
        Search query string.
    caller:
        Identifier of the calling agent or service.  Used for audit logging.
    topic:
        Optional Tavily topic filter (e.g. ``"finance"``, ``"crypto"``).
    max_results:
        Maximum number of results (default: configured TAVILY_MAX_RESULTS).
    search_depth:
        ``"basic"`` (fast, default) or ``"advanced"`` (slower, richer).
    include_answer:
        If True, include a Tavily AI-generated answer summary.
    include_domains:
        Whitelist of domains to include in results.
    exclude_domains:
        Blacklist of domains to exclude from results.

    Returns
    -------
    WebSearchResponse
        A structured response.  Check ``.ok`` before consuming ``.results``.
    """
    start = time.monotonic()
    client = _get_client()

    response = await client.search(
        query,
        topic=topic,
        max_results=max_results,
        search_depth=search_depth,
        include_answer=include_answer,
        include_domains=include_domains,
        exclude_domains=exclude_domains,
    )

    duration = time.monotonic() - start

    logger.info(
        "[web_search] caller=%s query=%r results=%d ok=%s duration=%.2fs",
        caller,
        query,
        len(response.results),
        response.ok,
        duration,
    )

    return response


# ── AutoGen FunctionTool wrapper ───────────────────────────────────────────────

async def search_web_for_agent(
    query: str,
    topic: str = "",
    max_results: int = 5,
) -> str:
    """
    AutoGen FunctionTool-compatible wrapper around ``search_web``.

    Returns a plain-text context block.  Use with::

        from autogen_core.tools import FunctionTool
        tool = FunctionTool(
            search_web_for_agent,
            description=(
                "Search the web for up-to-date information. "
                "Returns formatted research results. "
                "Provide a clear search query."
            ),
        )

    Parameters
    ----------
    query:
        Natural language search query.
    topic:
        Optional topic filter, e.g. 'finance', 'crypto', ''.
    max_results:
        Number of results to return (1-10).
    """
    response = await search_web(
        query,
        caller="agent_tool_wrapper",
        topic=topic or None,
        max_results=max(1, min(10, max_results)),
        include_answer=True,
    )

    if not response.ok:
        return f"[web_search error] {response.error}"

    return response.to_context_text() or "[web_search] No results found."
