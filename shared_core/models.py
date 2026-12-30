from __future__ import annotations

from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class SourceEntry(BaseModel):
    source: str
    as_of: Optional[str] = None
    fresh: Optional[bool] = None
    age_seconds: Optional[int] = None
    threshold_seconds: Optional[int] = None


class MarketSnapshot(BaseModel):
    as_of: str
    btc_price: Optional[float] = None
    change_24h: Optional[float] = None
    fear_greed: Optional[float] = None
    funding_rate: Optional[float] = None
    price_vs_ma200: Optional[float] = None
    mvrv: Optional[float] = None

    source_map: Dict[str, SourceEntry] = Field(default_factory=dict)
    freshness_ok: bool = False


class IndicatorContext(BaseModel):
    as_of: str

    bottom_stage: Optional[str] = None
    top_stage: Optional[str] = None
    regime: Optional[str] = None

    bottom_conf: Optional[int] = None
    bottom_conf_model_total: Optional[int] = None
    top_conf: Optional[int] = None
    top_conf_model_total: Optional[int] = None

    position_band: Optional[str] = None
    decision_confidence: Optional[str] = None

    notes: List[str] = Field(default_factory=list)
    raw: Dict[str, Any] = Field(default_factory=dict)


class DecisionPayload(BaseModel):
    as_of: str

    bottom_stage: Optional[str] = None
    top_stage: Optional[str] = None
    regime: Optional[str] = None

    bottom_conf: Optional[int] = None
    bottom_conf_model_total: Optional[int] = None
    top_conf: Optional[int] = None
    top_conf_model_total: Optional[int] = None

    position_band: Optional[str] = None
    position_reason: Optional[str] = None

    trigger_add: List[str] = Field(default_factory=list)
    trigger_hold: List[str] = Field(default_factory=list)

    decision_confidence: Optional[str] = None
    risk_note: Optional[str] = None

    raw: Dict[str, Any] = Field(default_factory=dict)


class ArchiveCaseMatch(BaseModel):
    case_id: str
    title: Optional[str] = None
    period: Optional[str] = None
    similarity_note: Optional[str] = None
    body: Optional[str] = None
    raw: Dict[str, Any] = Field(default_factory=dict)


class SignalHistoryItem(BaseModel):
    """Historical signal record with forward-looking performance outcomes.
    
    Phase 2.3: Real robot signal history from SQLite scores.db
    - date: Signal date (YYYY-MM-DD)
    - score: Compass score (0-100)
    - zone: Evaluation zone (bottom_watch, observe_bullish, etc.)
    - outcome_*d: Forward price movement (%) for *d days after signal
    """
    date: str
    score: Optional[int] = None
    zone: Optional[str] = None
    signal_type: Optional[str] = None
    summary: Optional[str] = None
    
    outcome_7d: Optional[float] = None
    outcome_14d: Optional[float] = None
    outcome_30d: Optional[float] = None
    outcome_90d: Optional[float] = None
    outcome_180d: Optional[float] = None
    outcome_365d: Optional[float] = None
    outcome_540d: Optional[float] = None
    
    raw: Dict[str, Any] = Field(default_factory=dict)
