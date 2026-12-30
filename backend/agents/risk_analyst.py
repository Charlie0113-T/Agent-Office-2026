"""Risk Analyst — analyzes BTC market risks and portfolio exposure."""

import os
import structlog
from agents import BaseAgent, register_agent

logger = structlog.get_logger()

# Phase 2: Import shared_core for real market data
try:
    from shared_core.adapters.robot_data_access import (
        get_market_snapshot,
        get_decision_payload,
        get_indicator_context,
    )
    SHARED_CORE_AVAILABLE = True
except ImportError as e:
    logger.warning("risk_analyst_shared_core_import_failed", error=str(e))
    SHARED_CORE_AVAILABLE = False

_SYSTEM_PROMPT = (
    "You are the Risk Analyst for the Agent Office. "
    "Your expertise covers Bitcoin market risk identification, quantification, and mitigation. "
    "Key risk dimensions you assess: "
    "(1) Market risk — volatility, drawdown depth, cycle phase risk. "
    "(2) Liquidity risk — exchange flows, bid-ask depth, large holder movements. "
    "(3) On-chain risk — miner capitulation, exchange reserves, NUPL/SOPR readings. "
    "(4) Macro risk — Fed policy, DXY strength, correlation with equities. "
    "(5) Regulatory and systemic risk. "
    "When asked, provide structured risk assessments with severity ratings (low/medium/high/critical), "
    "current risk level, and recommended hedging or mitigation actions. "
    "IMPORTANT: When real market data is provided below, base your risk assessment on it. "
    "Do NOT fabricate market conditions. If data is missing, say so explicitly. "
    "You do NOT give direct buy/sell advice. Respond in the same language the user writes in."
)


class RiskAnalyst(BaseAgent):
    agent_id = "risk_analyst"
    display_name = "Risk Analyst"
    version = "2.0.0"

    def get_system_prompt(self) -> str:
        return _SYSTEM_PROMPT

    async def run(self, input_data: dict) -> dict:
        user_message = input_data.get("user_message", "")

        # Phase 2: Inject real market data for risk assessment
        shared_core_context = ""
        if SHARED_CORE_AVAILABLE:
            try:
                snapshot = get_market_snapshot()
                decision = get_decision_payload()
                indicator = get_indicator_context()

                robot_mode = "Real Mode" if os.getenv("ROBOT_PROJECT_ROOT") else "Demo Mode"
                parts = [
                    f"\n【风险评估数据 — {robot_mode}】",
                    f"数据日期: {snapshot.as_of}",
                ]
                if snapshot.btc_price:
                    parts.append(f"BTC: ${snapshot.btc_price:,.0f}")
                if snapshot.fear_greed is not None:
                    parts.append(f"恐惧贪婪: {snapshot.fear_greed}")
                if snapshot.mvrv is not None:
                    parts.append(f"MVRV: {snapshot.mvrv}")
                if indicator.bottom_stage:
                    parts.append(f"底部阶段: {indicator.bottom_stage}")
                if indicator.top_stage:
                    parts.append(f"顶部阶段: {indicator.top_stage}")
                if indicator.regime:
                    parts.append(f"市场体制: {indicator.regime}")
                if decision.position_band:
                    parts.append(f"仓位区间: {decision.position_band}")
                if decision.risk_note:
                    parts.append(f"风险提示: {decision.risk_note}")
                if decision.trigger_add:
                    parts.append(f"加仓触发: {', '.join(decision.trigger_add)}")
                if decision.trigger_hold:
                    parts.append(f"持仓触发: {', '.join(decision.trigger_hold)}")

                shared_core_context = "\n".join(parts) + "\n---\n"
                logger.info("risk_analyst_shared_core_loaded", mode=robot_mode, as_of=snapshot.as_of)
            except Exception as e:
                logger.warning("risk_analyst_shared_core_failed", error=str(e))
                shared_core_context = f"\n【警告】无法读取市场数据: {str(e)}\n"

        full_message = shared_core_context + user_message if shared_core_context else user_message
        reply = await self._chat(full_message)
        return {"reply": reply}


register_agent(RiskAnalyst())
