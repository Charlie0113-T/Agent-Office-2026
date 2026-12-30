"""shared_core/adapters/robot_data_access.py

只读桥接层：读取 upstream-analysis 项目里的成熟结果，封成标准对象给 AGENT 调用。

Two-tier access:
  1. RobotDataAccess class — reads real CSV/JSON from upstream-analysis project (needs pandas)
  2. Module-level convenience functions — auto-detects ROBOT_PROJECT_ROOT,
     falls back to demo JSON files when class is unavailable
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from shared_core.models import (
    ArchiveCaseMatch,
    DecisionPayload,
    IndicatorContext,
    MarketSnapshot,
    SignalHistoryItem,
    SourceEntry,
)

# pandas: required only for RobotDataAccess class (CSV reading from real robot project)
try:
    import pandas as pd
    _HAS_PANDAS = True
except ImportError:
    pd = None  # type: ignore[assignment]
    _HAS_PANDAS = False


# ═══════════════════════════════════════════════════════════════════════
# RobotDataAccess class — real robot project reader
# ═══════════════════════════════════════════════════════════════════════


class RobotDataAccessError(RuntimeError):
    pass


class RobotDataAccess:
    """
    只读桥接层：
    - 读取 upstream-analysis 项目里的成熟结果
    - 不重新计算复杂逻辑
    - 不直接做内容生成
    """

    def __init__(self, robot_project_root: str | Path):
        if not _HAS_PANDAS:
            raise RobotDataAccessError(
                "pandas is required for RobotDataAccess. Install: pip install pandas"
            )

        self.root = Path(robot_project_root)

        self.processed_dir = self.root / "data" / "processed"
        self.data_dir = self.root / "data"

        self.raw_indicators_path = self.processed_dir / "raw_indicators_master.csv"
        self.scales_path = self.processed_dir / "indicator_scales_daily.csv"
        self.stage_labels_path = self.processed_dir / "daily_stage_labels.csv"
        self.regime_labels_path = self.processed_dir / "daily_regime_labels.csv"
        self.archive_cases_path = self.data_dir / "archive_cases.json"
        self.scores_db_path = self.data_dir / "scores.db"

    # ── internal helpers ──────────────────────────────────────────────

    def _require_file(self, path: Path) -> None:
        if not path.exists():
            raise RobotDataAccessError(f"Required file not found: {path}")

    def _read_csv(self, path: Path) -> "pd.DataFrame":
        self._require_file(path)
        return pd.read_csv(path)

    def _read_json(self, path: Path) -> Any:
        self._require_file(path)
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)

    def _latest_row(self, df: "pd.DataFrame") -> "pd.Series":
        if "date" not in df.columns:
            raise RobotDataAccessError("CSV missing required 'date' column")
        df = df.sort_values("date")
        return df.iloc[-1]

    def _row_for_date(self, df: "pd.DataFrame", as_of: Optional[str]) -> "pd.Series":
        if "date" not in df.columns:
            raise RobotDataAccessError("CSV missing required 'date' column")
        df = df.sort_values("date")
        if not as_of:
            return df.iloc[-1]
        matched = df[df["date"] == as_of]
        if not matched.empty:
            return matched.iloc[-1]
        earlier = df[df["date"] <= as_of]
        if not earlier.empty:
            return earlier.iloc[-1]
        return df.iloc[-1]

    # ── public API ────────────────────────────────────────────────────

    def get_market_snapshot(self) -> MarketSnapshot:
        """读取机器人当前已处理的最新市场快照。"""
        df = self._read_csv(self.raw_indicators_path)
        row = self._latest_row(df)

        as_of = str(row["date"])

        source_map = {
            "btc_price": SourceEntry(source="robot_raw_indicators", as_of=as_of),
            "change_24h": SourceEntry(source="robot_raw_indicators", as_of=as_of),
            "fear_greed": SourceEntry(source="robot_raw_indicators", as_of=as_of),
            "funding_rate": SourceEntry(source="robot_raw_indicators", as_of=as_of),
            "price_vs_ma200": SourceEntry(source="robot_raw_indicators", as_of=as_of),
            "mvrv": SourceEntry(source="robot_raw_indicators", as_of=as_of),
        }

        return MarketSnapshot(
            as_of=as_of,
            btc_price=_safe_float(row.get("close")),
            change_24h=_safe_float(row.get("pct_change_24h")),
            fear_greed=_safe_float(row.get("fear_greed")),
            funding_rate=_safe_float(row.get("funding_rate")),
            price_vs_ma200=_safe_float(row.get("price_vs_ma200")),
            mvrv=_safe_float(row.get("mvrv")),
            source_map=source_map,
            freshness_ok=True,  # 第一版先透传；后面可接共享 freshness
        )

    def get_indicator_context(self, as_of: Optional[str] = None) -> IndicatorContext:
        stage_df = self._read_csv(self.stage_labels_path)
        regime_df = self._read_csv(self.regime_labels_path)
        scales_df = self._read_csv(self.scales_path)

        stage_row = self._row_for_date(stage_df, as_of)
        regime_row = self._row_for_date(regime_df, as_of)
        scale_row = self._row_for_date(scales_df, as_of)

        resolved_as_of = str(stage_row["date"])

        notes: List[str] = []

        bottom_conf = _count_bottom_conf(scale_row)
        top_conf = _count_top_conf(scale_row)

        position_band = _derive_position_band(
            bottom_stage=stage_row.get("bottom_stage_label"),
            regime=regime_row.get("regime_label"),
            bottom_conf=bottom_conf,
            top_conf=top_conf,
        )

        return IndicatorContext(
            as_of=resolved_as_of,
            bottom_stage=_safe_str(stage_row.get("bottom_stage_label")),
            top_stage=_safe_str(stage_row.get("top_stage_label")),
            regime=_safe_str(regime_row.get("regime_label")),
            bottom_conf=bottom_conf,
            bottom_conf_model_total=6,
            top_conf=top_conf,
            top_conf_model_total=5,
            position_band=position_band,
            decision_confidence="medium",
            notes=notes,
            raw={
                "stage_row": stage_row.to_dict(),
                "regime_row": regime_row.to_dict(),
                "scale_row": scale_row.to_dict(),
            },
        )

    def get_decision_payload(self, as_of: Optional[str] = None) -> DecisionPayload:
        ctx = self.get_indicator_context(as_of=as_of)

        trigger_add: List[str] = []
        trigger_hold: List[str] = []

        if ctx.bottom_stage in {"bottom_early", "bottom_capitulation"}:
            trigger_add.append("若估值继续下探但共振增强，可考虑逐步加仓。")
        if ctx.regime and "deleveraging" in ctx.regime:
            trigger_hold.append("宏观仍偏逆风，仓位上限不宜快速抬升。")

        risk_note = "当前结论来自机器人既有研究结果，只用于结构化共享，不代表新增独立判断。"

        return DecisionPayload(
            as_of=ctx.as_of,
            bottom_stage=ctx.bottom_stage,
            top_stage=ctx.top_stage,
            regime=ctx.regime,
            bottom_conf=ctx.bottom_conf,
            bottom_conf_model_total=ctx.bottom_conf_model_total,
            top_conf=ctx.top_conf,
            top_conf_model_total=ctx.top_conf_model_total,
            position_band=ctx.position_band,
            position_reason="来自机器人既有阶段/Regime/共振与仓位映射逻辑。",
            trigger_add=trigger_add,
            trigger_hold=trigger_hold,
            decision_confidence=ctx.decision_confidence,
            risk_note=risk_note,
            raw=ctx.raw,
        )

    def get_archive_case_matches(
        self,
        as_of: Optional[str] = None,
        limit: int = 5,
    ) -> List[ArchiveCaseMatch]:
        data = self._read_json(self.archive_cases_path)

        matches: List[ArchiveCaseMatch] = []
        for item in data[:limit]:
            matches.append(
                ArchiveCaseMatch(
                    case_id=str(item.get("id", "")),
                    title=_safe_str(item.get("title_zh") or item.get("title_en")),
                    period=_safe_str(item.get("period")),
                    similarity_note=_safe_str(
                        item.get("outcome_zh") or item.get("outcome_en")
                    ),
                    body=_safe_str(item.get("body_zh") or item.get("body_en")),
                    raw=item,
                )
            )
        return matches

    def get_signal_history_slice(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 20,
    ) -> List[SignalHistoryItem]:
        """Read signal history from scores.db daily_metrics table.

        Returns most recent records first (reverse chronological).
        Includes forward-looking performance outcomes where available.
        """
        if not self.scores_db_path.exists():
            return []

        try:
            conn = sqlite3.connect(str(self.scores_db_path))
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            where_clauses: List[str] = []
            params: List[Any] = []

            if start_date:
                where_clauses.append("date >= ?")
                params.append(start_date)
            if end_date:
                where_clauses.append("date <= ?")
                params.append(end_date)

            where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

            query = f"""
                SELECT
                    date,
                    score_close   AS score,
                    zone,
                    btc_price_close AS price,
                    fear_greed,
                    rsi_14,
                    mvrv,
                    funding_rate,
                    price_vs_ma200,
                    score_confidence,
                    forward_7d,
                    forward_14d,
                    forward_30d,
                    forward_90d,
                    forward_180d,
                    forward_365d,
                    forward_540d
                FROM daily_metrics
                {where_sql}
                ORDER BY date DESC
                LIMIT ?
            """
            params.append(limit)

            cursor.execute(query, params)
            rows = cursor.fetchall()
            conn.close()

            out: List[SignalHistoryItem] = []
            for row in rows:
                raw_dict = dict(row)
                zone = raw_dict.get("zone") or ""
                score = raw_dict.get("score")

                # Build a human-readable summary
                summary_parts: List[str] = []
                if zone:
                    summary_parts.append(zone)
                if raw_dict.get("price"):
                    summary_parts.append(f"${raw_dict['price']:,.0f}")
                if raw_dict.get("fear_greed") is not None:
                    summary_parts.append(f"FG={raw_dict['fear_greed']}")
                summary = " | ".join(summary_parts) if summary_parts else None

                out.append(
                    SignalHistoryItem(
                        date=raw_dict.get("date") or "",
                        score=score,
                        zone=zone or None,
                        signal_type=zone or None,
                        summary=summary,
                        outcome_7d=raw_dict.get("forward_7d"),
                        outcome_14d=raw_dict.get("forward_14d"),
                        outcome_30d=raw_dict.get("forward_30d"),
                        outcome_90d=raw_dict.get("forward_90d"),
                        outcome_180d=raw_dict.get("forward_180d"),
                        outcome_365d=raw_dict.get("forward_365d"),
                        outcome_540d=raw_dict.get("forward_540d"),
                        raw=raw_dict,
                    )
                )
            return out

        except Exception:
            return []


# ═══════════════════════════════════════════════════════════════════════
# Helper functions (used by class methods)
# ═══════════════════════════════════════════════════════════════════════


def _safe_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        if _HAS_PANDAS and pd.isna(value):
            return None
    except Exception:
        pass
    try:
        return float(value)
    except Exception:
        return None


def _safe_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    try:
        if _HAS_PANDAS and pd.isna(value):
            return None
    except Exception:
        pass
    text = str(value).strip()
    return text or None


def _count_bottom_conf(row: Any) -> int:
    fields = [
        "mvrv__pct_rank",
        "funding_rate__pct_rank",
        "price_vs_ma200__pct_rank",
        "ahr999_proxy__pct_rank",
        "fear_greed__pct_rank",
        "rsi_14__pct_rank",
    ]
    count = 0
    for field in fields:
        value = _safe_float(row.get(field))
        if value is not None and value <= 20:
            count += 1
    return count


def _count_top_conf(row: Any) -> int:
    fields = [
        "mvrv__pct_rank",
        "funding_rate__pct_rank",
        "price_vs_ma200__pct_rank",
        "fear_greed__pct_rank",
        "rsi_14__pct_rank",
    ]
    count = 0
    for field in fields:
        value = _safe_float(row.get(field))
        if value is not None and value >= 80:
            count += 1
    return count


def _derive_position_band(
    bottom_stage: Optional[str],
    regime: Optional[str],
    bottom_conf: int,
    top_conf: int,
) -> Optional[str]:
    if top_conf >= 3:
        return "0%–15%"
    if bottom_stage in {"bottom_capitulation", "bottom_early"} and bottom_conf >= 4:
        if regime and "deleveraging" in regime:
            return "20%–35%"
        return "25%–40%"
    if bottom_stage in {"bottom_recovery", "bottom_breakout"}:
        return "35%–60%"
    return "15%–30%"


# ═══════════════════════════════════════════════════════════════════════
# Module-level convenience functions (backward-compatible)
#
# Delegates to RobotDataAccess when ROBOT_PROJECT_ROOT is configured,
# falls back to demo JSON files otherwise.
# All existing agent imports continue to work unchanged.
# ═══════════════════════════════════════════════════════════════════════

_ROBOT_PROJECT_ROOT = os.getenv("ROBOT_PROJECT_ROOT", "")
_DATA_ROOT = Path(os.getenv("AGENT_OFFICE_DATA_ROOT", "data"))

_instance: Optional[RobotDataAccess] = None


def _get_instance() -> Optional[RobotDataAccess]:
    global _instance
    if _instance is not None:
        return _instance
    if _ROBOT_PROJECT_ROOT and Path(_ROBOT_PROJECT_ROOT).exists() and _HAS_PANDAS:
        try:
            _instance = RobotDataAccess(_ROBOT_PROJECT_ROOT)
            return _instance
        except Exception:
            return None
    return None


def _read_json_if_exists(path: Path) -> Optional[Any]:
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _to_source_map(raw: Optional[Dict[str, Any]], as_of: Optional[str]) -> Dict[str, SourceEntry]:
    out: Dict[str, SourceEntry] = {}
    if not raw:
        return out
    for k, v in raw.items():
        if isinstance(v, dict):
            try:
                out[k] = SourceEntry(**v)
            except Exception:
                out[k] = SourceEntry(source=str(v), as_of=as_of)
        else:
            out[k] = SourceEntry(source=str(v), as_of=as_of)
    return out


def get_market_snapshot(as_of: Optional[str] = None) -> MarketSnapshot:
    """Module-level: returns MarketSnapshot from class or demo JSON."""
    inst = _get_instance()
    if inst:
        return inst.get_market_snapshot()

    # Demo fallback
    payload = _read_json_if_exists(_DATA_ROOT / "market_snapshot.json")
    if not payload:
        ts = as_of or datetime.utcnow().isoformat() + "Z"
        return MarketSnapshot(as_of=ts, freshness_ok=False)

    ts = payload.get("as_of") or as_of or datetime.utcnow().isoformat() + "Z"
    source_map = _to_source_map(payload.get("source_map"), ts)

    return MarketSnapshot(
        as_of=ts,
        btc_price=payload.get("btc_price"),
        change_24h=payload.get("change_24h"),
        fear_greed=payload.get("fear_greed"),
        funding_rate=payload.get("funding_rate"),
        price_vs_ma200=payload.get("price_vs_ma200"),
        mvrv=payload.get("mvrv"),
        source_map=source_map,
        freshness_ok=bool(payload.get("freshness_ok", False)),
    )


def get_indicator_context(as_of: Optional[str] = None) -> IndicatorContext:
    """Module-level: returns IndicatorContext from class or minimal demo stub."""
    inst = _get_instance()
    if inst:
        return inst.get_indicator_context(as_of)

    # Demo fallback: no CSV data available, return minimal context
    return IndicatorContext(
        as_of=as_of or datetime.utcnow().isoformat() + "Z",
        notes=["Demo mode: no real indicator data available"],
    )


def get_decision_payload(as_of: Optional[str] = None) -> DecisionPayload:
    """Module-level: returns DecisionPayload from class or demo JSON."""
    inst = _get_instance()
    if inst:
        return inst.get_decision_payload(as_of)

    # Demo fallback
    src = _read_json_if_exists(_DATA_ROOT / "decision_payload.json")
    if not src:
        return DecisionPayload(as_of=as_of or datetime.utcnow().isoformat() + "Z")

    return DecisionPayload(
        as_of=src.get("as_of", as_of or ""),
        bottom_stage=src.get("bottom_stage"),
        top_stage=src.get("top_stage"),
        regime=src.get("regime"),
        bottom_conf=src.get("bottom_conf"),
        bottom_conf_model_total=src.get("bottom_conf_model_total"),
        top_conf=src.get("top_conf"),
        top_conf_model_total=src.get("top_conf_model_total"),
        position_band=src.get("position_band"),
        position_reason=src.get("position_reason"),
        trigger_add=src.get("trigger_add") or [],
        trigger_hold=src.get("trigger_hold") or [],
        decision_confidence=src.get("decision_confidence"),
        risk_note=src.get("risk_note"),
        raw=src,
    )


def get_archive_case_matches(as_of: Optional[str] = None, limit: int = 5) -> List[ArchiveCaseMatch]:
    """Module-level: returns archive cases from class or demo JSON."""
    inst = _get_instance()
    if inst:
        return inst.get_archive_case_matches(as_of, limit)

    # Demo fallback
    data = _read_json_if_exists(_DATA_ROOT / "archive_cases.json")
    if not data:
        return []

    items = data if isinstance(data, list) else data.get("cases", [])
    out: List[ArchiveCaseMatch] = []
    for item in items[:limit]:
        out.append(
            ArchiveCaseMatch(
                case_id=str(item.get("id") or item.get("case_id") or ""),
                title=item.get("title") or item.get("title_zh") or item.get("title_en"),
                period=item.get("period"),
                similarity_note=item.get("similarity_note") or item.get("outcome_zh") or item.get("outcome_en"),
                body=item.get("body") or item.get("body_zh") or item.get("body_en"),
                raw=item,
            )
        )
    return out


def get_signal_history_slice(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 20,
) -> List[SignalHistoryItem]:
    """Module-level: returns signal history from class or demo JSON."""
    inst = _get_instance()
    if inst:
        return inst.get_signal_history_slice(start_date, end_date, limit)

    # Demo fallback
    json_data = _read_json_if_exists(_DATA_ROOT / "signal_history.json")
    if not json_data:
        return []

    items = json_data if isinstance(json_data, list) else json_data.get("signals", [])
    out: List[SignalHistoryItem] = []
    for it in items[:limit]:
        out.append(
            SignalHistoryItem(
                date=it.get("date") or "",
                score=it.get("score"),
                zone=it.get("zone"),
                signal_type=it.get("signal_type"),
                summary=it.get("summary"),
                outcome_7d=it.get("outcome_7d"),
                outcome_14d=it.get("outcome_14d"),
                outcome_30d=it.get("outcome_30d"),
                outcome_90d=it.get("outcome_90d"),
                outcome_180d=it.get("outcome_180d"),
                outcome_365d=it.get("outcome_365d"),
                outcome_540d=it.get("outcome_540d"),
                raw=it,
            )
        )
    return out
