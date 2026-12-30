"""
AnalysisSourceProvider — abstract interface for the upstream analysis bot.

The Agent Office does NOT do its own low-level market research.
Instead it consumes structured analysis from an external Telegram bot
(or any future source) through this provider abstraction.

Supported backends (select via `source_type` config):
  - database   : read from `analysis_source_records` table
  - telegram   : parse structured messages from a Telegram channel history
  - api        : pull from an internal HTTP endpoint
  - cache      : read from a Redis / intermediate summary table
"""

from __future__ import annotations

import structlog
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Sequence

logger = structlog.get_logger()


# ── Data objects ──────────────────────────────────────────────


@dataclass
class AnalysisSourceRecord:
    """Single analysis output from the upstream bot."""

    source_id: str
    source_type: str  # "telegram_bot" | "api" | "manual"
    published_at: datetime
    title: str = ""
    summary: str = ""
    content: str = ""
    tags: list[str] = field(default_factory=list)
    signal_type: str = ""  # "bullish" | "bearish" | "neutral" | ""
    market_phase: str = ""  # "accumulation" | "markup" | "distribution" | "markdown"
    confidence: float = 0.0
    raw_payload: dict = field(default_factory=dict)


@dataclass
class AnalysisSummary:
    """Condensed view suitable for agent consumption."""

    period: str  # "daily" | "weekly" | "monthly"
    generated_at: datetime
    records: list[AnalysisSourceRecord]
    overall_phase: str = ""
    overall_confidence: float = 0.0
    key_points: list[str] = field(default_factory=list)


@dataclass
class AnalysisSignalInput:
    """Pre-processed signal input ready for Signal_Strategist."""

    source_id: str
    signal_type: str
    market_phase: str
    confidence: float
    summary: str
    supporting_data: dict = field(default_factory=dict)


# ── Abstract provider ────────────────────────────────────────


class AnalysisSourceProvider(ABC):
    """Base class — every backend implements these two methods."""

    @abstractmethod
    async def fetch_latest(self, limit: int = 5) -> list[AnalysisSourceRecord]:
        """Return the N most-recent analysis records."""
        ...

    @abstractmethod
    async def fetch_summary(self, period: str = "daily") -> AnalysisSummary:
        """Return a condensed summary for the given period."""
        ...

    # ── convenience helpers (shared by all backends) ─────────

    async def to_signal_inputs(self, limit: int = 5) -> list[AnalysisSignalInput]:
        """Convert latest records into signal inputs for Signal_Strategist."""
        records = await self.fetch_latest(limit)
        return [
            AnalysisSignalInput(
                source_id=r.source_id,
                signal_type=r.signal_type,
                market_phase=r.market_phase,
                confidence=r.confidence,
                summary=r.summary,
                supporting_data=r.raw_payload,
            )
            for r in records
            if r.signal_type  # skip records with no signal
        ]


# ── Concrete backends ────────────────────────────────────────


class DatabaseAnalysisSource(AnalysisSourceProvider):
    """Read from the `analysis_source_records` Postgres table."""

    def __init__(self, db_session_factory):
        self._session_factory = db_session_factory

    async def fetch_latest(self, limit: int = 5) -> list[AnalysisSourceRecord]:
        from sqlalchemy import text

        async with self._session_factory() as session:
            rows = await session.execute(
                text(
                    "SELECT * FROM analysis_source_records "
                    "ORDER BY published_at DESC LIMIT :limit"
                ),
                {"limit": limit},
            )
            return [_row_to_record(r) for r in rows.mappings()]

    async def fetch_summary(self, period: str = "daily") -> AnalysisSummary:
        records = await self.fetch_latest(limit=20)
        return _build_summary(records, period)


class TelegramHistoryAnalysisSource(AnalysisSourceProvider):
    """Parse structured messages from Telegram channel history."""

    def __init__(self, channel_id: str, bot_token: str):
        self._channel_id = channel_id
        self._bot_token = bot_token

    async def fetch_latest(self, limit: int = 5) -> list[AnalysisSourceRecord]:
        # Placeholder — real implementation will use Telethon / pyrogram
        logger.warning("telegram_source_not_implemented")
        return []

    async def fetch_summary(self, period: str = "daily") -> AnalysisSummary:
        records = await self.fetch_latest(limit=20)
        return _build_summary(records, period)


class ApiAnalysisSource(AnalysisSourceProvider):
    """Pull from an internal HTTP API endpoint."""

    def __init__(self, base_url: str, api_key: str = ""):
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key

    async def fetch_latest(self, limit: int = 5) -> list[AnalysisSourceRecord]:
        import httpx

        headers = {}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(
                f"{self._base_url}/analysis/latest",
                params={"limit": limit},
                headers=headers,
            )
            resp.raise_for_status()
            return [_dict_to_record(d) for d in resp.json()]

    async def fetch_summary(self, period: str = "daily") -> AnalysisSummary:
        records = await self.fetch_latest(limit=20)
        return _build_summary(records, period)


class CacheAnalysisSource(AnalysisSourceProvider):
    """Read from a Redis-backed cache / intermediate summary table."""

    def __init__(self, redis_url: str, key_prefix: str = "analysis"):
        self._redis_url = redis_url
        self._key_prefix = key_prefix

    async def fetch_latest(self, limit: int = 5) -> list[AnalysisSourceRecord]:
        import json
        import redis.asyncio as aioredis

        r = aioredis.from_url(self._redis_url)
        raw = await r.lrange(f"{self._key_prefix}:latest", 0, limit - 1)
        await r.aclose()
        return [_dict_to_record(json.loads(item)) for item in raw]

    async def fetch_summary(self, period: str = "daily") -> AnalysisSummary:
        records = await self.fetch_latest(limit=20)
        return _build_summary(records, period)


# ── Internal helpers ─────────────────────────────────────────


def _row_to_record(row) -> AnalysisSourceRecord:
    return AnalysisSourceRecord(
        source_id=str(row["id"]),
        source_type=row.get("source_type", "database"),
        published_at=row["published_at"],
        title=row.get("title", ""),
        summary=row.get("summary", ""),
        content=row.get("content", ""),
        tags=row.get("tags", []),
        signal_type=row.get("signal_type", ""),
        market_phase=row.get("market_phase", ""),
        confidence=float(row.get("confidence", 0)),
        raw_payload=row.get("raw_payload", {}),
    )


def _dict_to_record(d: dict) -> AnalysisSourceRecord:
    return AnalysisSourceRecord(
        source_id=d.get("source_id", d.get("id", "")),
        source_type=d.get("source_type", "api"),
        published_at=datetime.fromisoformat(d["published_at"]) if isinstance(d.get("published_at"), str) else d.get("published_at", datetime.now(timezone.utc)),
        title=d.get("title", ""),
        summary=d.get("summary", ""),
        content=d.get("content", ""),
        tags=d.get("tags", []),
        signal_type=d.get("signal_type", ""),
        market_phase=d.get("market_phase", ""),
        confidence=float(d.get("confidence", 0)),
        raw_payload=d.get("raw_payload", {}),
    )


def _build_summary(records: list[AnalysisSourceRecord], period: str) -> AnalysisSummary:
    key_points = []
    phases = []
    confidences = []
    for r in records:
        if r.summary:
            key_points.append(r.summary)
        if r.market_phase:
            phases.append(r.market_phase)
        if r.confidence > 0:
            confidences.append(r.confidence)

    # Simple majority vote for phase
    overall_phase = max(set(phases), key=phases.count) if phases else ""
    overall_conf = sum(confidences) / len(confidences) if confidences else 0.0

    return AnalysisSummary(
        period=period,
        generated_at=datetime.now(timezone.utc),
        records=records,
        overall_phase=overall_phase,
        overall_confidence=round(overall_conf, 4),
        key_points=key_points[:10],
    )
