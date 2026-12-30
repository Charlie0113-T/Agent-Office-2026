"""Signal Strategist — translates research into actionable strategy."""

import json
import os
import structlog
from agents import BaseAgent, register_agent

logger = structlog.get_logger()

# Phase 2: Import shared_core for real signal history and archive cases
try:
    from shared_core.adapters.robot_data_access import (
        get_signal_history_slice,
        get_archive_case_matches,
        get_decision_payload,
    )
    SHARED_CORE_AVAILABLE = True
except ImportError as e:
    logger.warning("shared_core_import_failed", error=str(e))
    SHARED_CORE_AVAILABLE = False


class SignalStrategist(BaseAgent):
    agent_id = "signal_strategist"
    display_name = "Signal Strategist"
    version = "1.0.0"

    async def run(self, input_data: dict) -> dict:
        if "user_message" in input_data:
            # Phase 2: Load signal history for chat context
            user_message = input_data["user_message"]
            shared_core_context = ""
            
            if SHARED_CORE_AVAILABLE:
                try:
                    # Load recent signal history (30 records with 30/90/180d outcomes)
                    history = get_signal_history_slice(limit=30)
                    
                    # Load archive cases for reference
                    cases = get_archive_case_matches(limit=5)
                    
                    # Load decision payload for regime / position context
                    decision = get_decision_payload()

                    robot_mode = "Phase 2 Real Mode" if os.getenv("ROBOT_PROJECT_ROOT") else "Demo Mode"
                    
                    shared_core_context = f"""
【信号策略知识库 - Phase 2 实时数据】
运行模式: {robot_mode}

【当前决策环境】
Regime: {decision.regime}
Position Band: {decision.position_band}
Bottom Stage: {decision.bottom_stage}
Decision Confidence: {decision.decision_confidence}
Trigger Add: {', '.join(decision.trigger_add) if decision.trigger_add else 'None'}
Trigger Hold: {', '.join(decision.trigger_hold) if decision.trigger_hold else 'None'}
Risk Note: {decision.risk_note or 'N/A'}

【最近 30 条信号历史】（包含 30/90/180 天价格走势）
"""
                    for i, hist in enumerate(history[:5], 1):  # Show top 5 recent
                        shared_core_context += f"\n{i}. [{hist.date}] Score:{hist.score} Zone:{hist.zone}"
                        if hist.outcome_30d:
                            shared_core_context += f" | 30d outcome: {hist.outcome_30d:+.2%}"
                        if hist.outcome_90d:
                            shared_core_context += f" | 90d outcome: {hist.outcome_90d:+.2%}"
                        if hist.outcome_180d:
                            shared_core_context += f" | 180d outcome: {hist.outcome_180d:+.2%}"
                    
                    if cases:
                        shared_core_context += f"\n\n【参考相似案例】（{len(cases)} 个）\n"
                        for case in cases[:3]:
                            shared_core_context += f"- {case.title or 'Case'} ({case.period or '?'}) | {case.similarity_note or ''}\n"
                    
                    logger.info("signal_strategist_shared_core_loaded", history_count=len(history), mode=robot_mode)
                except Exception as e:
                    logger.warning("signal_strategist_shared_core_failed", error=str(e))
                    shared_core_context = f"\n【警告】无法读取信号历史: {str(e)}\n"
            else:
                shared_core_context = "\n【警告】shared_core 未加载，使用降级模式\n"
            
            # Prepend shared_core context to user message
            full_message = shared_core_context + "\n\n用户问题: " + user_message if shared_core_context else user_message
            reply = await self._chat(full_message)
            return {"reply": reply}
        
        snapshot = input_data.get("market_snapshot", {})

        prompt = (
            "Based on the following market research snapshot, produce a StrategyDecision.\n\n"
            f"Snapshot: {json.dumps(snapshot, ensure_ascii=False)}\n\n"
            "Output JSON:\n"
            "{\n"
            '  "decision_type": "hold|accumulate|reduce|hedge|no_action",\n'
            '  "summary": "one paragraph summary",\n'
            '  "confidence": 0.0-1.0,\n'
            '  "evidence": ["point1", "point2"],\n'
            '  "contingency_plans": [\n'
            '    {"if": "condition", "then": "action"}\n'
            "  ],\n"
            '  "time_horizon": "short|medium|long",\n'
            '  "risk_level": "low|medium|high"\n'
            "}\n\n"
            "RULES:\n"
            "- Never promise returns\n"
            "- Always include contingency plans\n"
            "- Confidence must be justified by evidence\n"
            "- If data is insufficient, set confidence below 0.3"
        )

        response = await self._chat(prompt)

        try:
            decision = json.loads(response)
        except json.JSONDecodeError:
            decision = {"raw_decision": response, "decision_type": "no_action", "confidence": 0.0}

        return decision


register_agent(SignalStrategist())
