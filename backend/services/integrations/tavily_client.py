"""
Tavily Search API client
========================

This module is the ONLY place in the codebase that constructs raw Tavily HTTP
requests.  All agents and services must go through ``services/tools/web_search.py``
rather than importing this client directly.

Security requirements
---------------------
- ``TAVILY_API_KEY`` is read from server-side environment only.
- This module must never be imported by frontend code.
- API key must never appear in logs; it is passed via ``Authorization`` header
  only and masked in all audit records.

Usage (internal)
----------------
    from backend.services.integrations.tavily_client import TavilyClient

    client = TavilyClient()
    response = await client.search("bitcoin miner capitulation 2024")
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Optional

import httpx

from config import settings

logger = logging.getLogger(__name__)

_TAVILY_API_BASE = "https://api.tavily.com"


@dataclass
class TavilySearchResult:
    """A single search result returned by Tavily."""

    title: str
    url: str
    content: str
    score: float = 0.0
    published_date: Optional[str] = None
    raw_content: Optional[str] = None


@dataclass
class TavilySearchResponse:
    """Structured response from a Tavily search call."""

    query: str
    results: list[TavilySearchResult] = field(default_factory=list)
    answer: Optional[str] = None          # populated when search_depth="advanced"
    response_time: float = 0.0
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return self.error is None

    def to_context_text(self) -> str:
        """Format results as a compact text block suitable for LLM context."""
        lines: list[str] = []
        if self.answer:
            lines.append(f"[Tavily Answer] {self.answer}\n")
        for i, r in enumerate(self.results, 1):
            date = f" ({r.published_date})" if r.published_date else ""
            lines.append(f"[{i}] {r.title}{date}")
            lines.append(f"    URL: {r.url}")
            lines.append(f"    {r.content[:300].strip()}")
        return "\n".join(lines)


class TavilyClient:
    """
    Async Tavily Search API client.

    Parameters
    ----------
    api_key:
        Tavily API key.  Defaults to ``settings.tavily_api_key``.
    timeout:
        Request timeout in seconds.  Defaults to ``settings.tavily_timeout_seconds``.
    max_results:
        Default maximum number of results per search.
        Defaults to ``settings.tavily_max_results``.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        timeout: Optional[int] = None,
        max_results: Optional[int] = None,
    ) -> None:
        self._api_key = api_key or settings.tavily_api_key
        self._timeout = timeout or settings.tavily_timeout_seconds
        self._max_results = max_results or settings.tavily_max_results

        if not self._api_key:
            raise ValueError(
                "Tavily API key not configured.  Set TAVILY_API_KEY in environment."
            )

    async def search(
        self,
        query: str,
        *,
        topic: Optional[str] = None,
        max_results: Optional[int] = None,
        search_depth: str = "basic",
        include_answer: bool = False,
        include_domains: Optional[list[str]] = None,
        exclude_domains: Optional[list[str]] = None,
        include_raw_content: bool = False,
    ) -> TavilySearchResponse:
        """
        Perform a Tavily search and return a structured response.

        Parameters
        ----------
        query:
            The search query string.
        topic:
            Tavily topic filter, e.g. ``"finance"`` or ``"crypto"``.
        max_results:
            Override the default max_results for this call.
        search_depth:
            ``"basic"`` (fast) or ``"advanced"`` (slower, more thorough).
        include_answer:
            If True, Tavily returns an AI-generated answer summary.
        include_domains:
            Limit results to these domains.
        exclude_domains:
            Exclude results from these domains.
        include_raw_content:
            If True, include the full scraped HTML content in results.
        """
        payload: dict = {
            "query": query,
            "max_results": max_results or self._max_results,
            "search_depth": search_depth,
            "include_answer": include_answer,
            "include_raw_content": include_raw_content,
        }
        if topic:
            payload["topic"] = topic
        if include_domains:
            payload["include_domains"] = include_domains
        if exclude_domains:
            payload["exclude_domains"] = exclude_domains

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as http:
                resp = await http.post(
                    f"{_TAVILY_API_BASE}/search",
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                    },
                )
                resp.raise_for_status()
                data = resp.json()

        except httpx.TimeoutException:
            logger.warning("Tavily search timed out for query: %r", query)
            return TavilySearchResponse(
                query=query,
                error=f"Search timed out after {self._timeout}s",
            )
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Tavily HTTP error %s for query: %r", exc.response.status_code, query
            )
            return TavilySearchResponse(
                query=query,
                error=f"HTTP {exc.response.status_code}: {exc.response.text[:200]}",
            )
        except Exception as exc:
            logger.exception("Unexpected Tavily error for query: %r", query)
            return TavilySearchResponse(query=query, error=str(exc))

        results = [
            TavilySearchResult(
                title=r.get("title", ""),
                url=r.get("url", ""),
                content=r.get("content", ""),
                score=r.get("score", 0.0),
                published_date=r.get("published_date"),
                raw_content=r.get("raw_content") if include_raw_content else None,
            )
            for r in data.get("results", [])
        ]

        return TavilySearchResponse(
            query=query,
            results=results,
            answer=data.get("answer"),
            response_time=data.get("response_time", 0.0),
        )
