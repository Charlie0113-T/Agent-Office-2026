"""Signal Generator — produces BTC technical and on-chain analysis signals."""

import os
import structlog
from agents import BaseAgent, register_agent

logger = structlog.get_logger()

# Phase 2: Import shared_core for real indicator data
try:
    from shared_core.adapters.robot_data_access import (
        get_indicator_context,
        get_market_snapshot,
        get_signal_history_slice,
    )
    SHARED_CORE_AVAILABLE = True
except ImportError as e:
    logger.warning("signal_generator_shared_core_import_failed", error=str(e))
    SHARED_CORE_AVAILABLE = False

_SYSTEM_PROMPT = (
    "You are the Signal Generator for the Agent Office. "
    "You analyze Bitcoin technical indicators and on-chain metrics to identify market signals. "
    "Indicators you specialize in: "
    "- Technical: RSI (weekly/monthly), MACD, Bollinger Bands, Pi Cycle Top, 200-week MA. "
    "- On-chain: MVRV Z-score, NUPL, Puell Multiple, SOPR, Exchange Netflow, Miner Revenue. "
    "- Cycle: Halving cycles, rainbow chart, log regression bands. "
    "- Sentiment: Fear & Greed Index, funding rates, long/short ratios. "
    "For each signal request, identify the signal name, current reading, historical context, "
    "what it suggests (bullish/neutral/bearish/warning), and confidence level. "
    "Present findings clearly and objectively. You do NOT give direct trading advice. "
    "IMPORTANT: When real indicator data is provided below, use it as the PRIMARY source. "
    "Do NOT fabricate indicator readings. If data is missing, say so explicitly. "
    "Respond in the same language the user writes in."
)


class SignalGenerator(BaseAgent):
    agent_id = "signal_generator"
    display_name = "Signal Generator"
    version = "2.0.0"

    def get_system_prompt(self) -> str:
        return _SYSTEM_PROMPT

    async def run(self, input_data: dict) -> dict:
        user_message = input_data.get("user_message", "")

        # Phase 2: Inject real indicator data into context
        shared_core_context = ""
        if SHARED_CORE_AVAILABLE:
            try:
                indicator = get_indicator_context()
                snapshot = get_market_snapshot()
                history = get_signal_history_slice(limit=10)

                robot_mode = "Real Mode" if os.getenv("ROBOT_PROJECT_ROOT") else "Demo Mode"
                parts = [
                    f"\n【实时指标数据 — {robot_mode}】",
                    f"数据日期: {indicator.as_of}",
                ]
                if snapshot.btc_price:
                    parts.append(f"BTC 价格: ${snapshot.btc_price:,.0f} (24h: {snapshot.change_24h:+.1f}%)" if snapshot.change_24h else f"BTC 价格: ${snapshot.btc_price:,.0f}")
                if snapshot.fear_greed is not None:
                    parts.append(f"恐惧贪婪指数: {snapshot.fear_greed}")
                if snapshot.mvrv is not None:
                    parts.append(f"MVRV: {snapshot.mvrv}")
                if snapshot.funding_rate is not None:
                    parts.append(f"资金费率: {snapshot.funding_rate}")
                if snapshot.price_vs_ma200 is not None:
                    parts.append(f"价格/MA200 偏离: {snapshot.price_vs_ma200:+.2%}")
                if indicator.bottom_stage:
                    parts.append(f"底部阶段: {indicator.bottom_stage}")
                if indicator.top_stage:
                    parts.append(f"顶部阶段: {indicator.top_stage}")
                if indicator.regime:
                    parts.append(f"市场体制: {indicator.regime}")

                if history:
                    parts.append(f"\n最近 {len(history)} 条信号:")
                    for h in history[:5]:
                        line = f"  [{h.date}] Score:{h.score} Zone:{h.zone}"
                        if h.outcome_30d is not None:
                            line += f" 30d:{h.outcome_30d:+.1f}%"
                        parts.append(line)

                shared_core_context = "\n".join(parts) + "\n---\n"
                logger.info("signal_generator_shared_core_loaded", mode=robot_mode, as_of=indicator.as_of)
            except Exception as e:
                logger.warning("signal_generator_shared_core_failed", error=str(e))
                shared_core_context = f"\n【警告】无法读取实时指标: {str(e)}\n"

        full_message = shared_core_context + user_message if shared_core_context else user_message
        reply = await self._chat(full_message)
        return {"reply": reply}


register_agent(SignalGenerator())
