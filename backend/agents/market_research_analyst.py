"""Market Research Analyst — primary research fact source with web search."""

import asyncio
import json
import structlog
import os
from agents import BaseAgent, register_agent
from schemas import MarketSnapshot
from tools import search_btc_news, search_btc_x_posts

logger = structlog.get_logger()

# Phase 2.5 BOOT CHECK: This log MUST appear if new code is running
# DO NOT COMMENT OUT - Used for deployment verification
_BOOT_CHECK = {
    "agent": "market_research_analyst",
    "version": "2.1-phase2.5",
    "boot_timestamp": str(asyncio.get_event_loop().time() if asyncio.get_event_loop().is_running() else "sync_mode"),
    "robot_project_root": os.getenv("ROBOT_PROJECT_ROOT", "NOT_SET"),
    "shared_core_import": "pending"
}

# Phase 2: Import shared_core for real market data
try:
    from shared_core.adapters.robot_data_access import (
        get_indicator_context,
        get_decision_payload,
        get_archive_case_matches,
        get_signal_history_slice,
    )
    SHARED_CORE_AVAILABLE = True
    _BOOT_CHECK["shared_core_import"] = "SUCCESS"
    logger.warning("🚀 MRA_PHASE2_5_BOOT_SUCCESS", **_BOOT_CHECK)
except ImportError as e:
    logger.warning("🚀 MRA_PHASE2_5_BOOT_FAILED", error=str(e), **_BOOT_CHECK)
    SHARED_CORE_AVAILABLE = False

NEWS_KEYWORDS = ["新闻", "news", "最新", "最近", "一周", "搜索", "动态", "事件", "发生", "happened", "recent", "实时", "x api", "tavily", "x和tavily", "拉"]


class MarketResearchAnalyst(BaseAgent):
    agent_id = "market_research_analyst"
    display_name = "Market Research Analyst"
    version = "2.0.0"
    supports_group_chat_run = True  # orchestrator will call run() directly for group chat

    async def run(self, input_data: dict) -> dict:
        if "user_message" in input_data:
            return await self._handle_chat(input_data)
        # Structured workflow mode
        return await self._handle_workflow(input_data)

    async def _handle_chat(self, input_data: dict) -> dict:
        user_message: str = input_data["user_message"]
        chat_log: str = input_data.get("chat_log", "")
        archive_context: str = input_data.get("archive_context", "")
        group_chat_mode: bool = input_data.get("group_chat_mode", False)

        # 🚀 REQUEST ENTRY LOG - Can't be missed
        robot_project_root = os.getenv("ROBOT_PROJECT_ROOT", "").strip()
        logger.warning(
            "🚀 MRA_CHAT_REQUEST",
            robot_project_root=robot_project_root[:50] if robot_project_root else "NOT_SET",
            shared_core_available=SHARED_CORE_AVAILABLE,
            user_message_start=user_message[:50]
        )

        # Phase 2.5: Enforce shared_core access requirement
        has_real_mode = bool(robot_project_root)  # Real mode intended
        
        shared_core_context = ""
        fallback_reason = None
        
        if SHARED_CORE_AVAILABLE:
            try:
                indicator_context = get_indicator_context()
                robot_mode = "Real Mode" if has_real_mode else "Demo Mode"
                
                # Check if we got valid data
                has_data = (
                    indicator_context.bottom_stage or 
                    indicator_context.top_stage or 
                    indicator_context.regime
                )
                
                if not has_data and has_real_mode:
                    # CRITICAL: Real mode intended but no data - BLOCK
                    logger.error("🚀 MRA_BLOCKED_REAL_MODE_NO_DATA", robot_project_root=robot_project_root[:50])
                    return {
                        "reply": "❌ BLOCKED: Real mode configured (ROBOT_PROJECT_ROOT set) but shared_core returned no data.\n"
                                 f"ROBOT_PROJECT_ROOT: {robot_project_root}\n"
                                 "Check:\n"
                                 "1. ROBOT_PROJECT_ROOT points to valid upstream-analysis location\n"
                                 "2. daily_stage_labels.csv exists\n"
                                 "3. daily_regime_labels.csv exists\n"
                                 "4. CSV files have current data",
                        "status": "blocked",
                        "reason": "real_mode_data_unavailable"
                    }
                
                # Also load market snapshot and decision payload for richer context
                from shared_core.adapters.robot_data_access import get_market_snapshot
                snapshot = get_market_snapshot()
                decision = get_decision_payload()
                
                shared_core_context = (
                    f"\n【当前市场状态 - 来自真实研究数据】\n"
                    f"🔄 SOURCE_MODE: {robot_mode}\n"
                    f"📅 AS_OF: {indicator_context.as_of}\n"
                    f"📍 ROBOT_PROJECT_ROOT: {robot_project_root[:50] if has_real_mode else 'N/A'}\n"
                    f"---\n"
                )
                if snapshot.btc_price:
                    shared_core_context += f"BTC Price: ${snapshot.btc_price:,.0f}"
                    if snapshot.change_24h is not None:
                        shared_core_context += f" ({snapshot.change_24h:+.1f}%)\n"
                    else:
                        shared_core_context += "\n"
                if snapshot.fear_greed is not None:
                    shared_core_context += f"Fear & Greed: {snapshot.fear_greed}\n"
                if snapshot.mvrv is not None:
                    shared_core_context += f"MVRV: {snapshot.mvrv}\n"
                if snapshot.funding_rate is not None:
                    shared_core_context += f"Funding Rate: {snapshot.funding_rate}\n"
                if snapshot.price_vs_ma200 is not None:
                    shared_core_context += f"Price vs MA200: {snapshot.price_vs_ma200:+.2%}\n"
                shared_core_context += f"Bottom Stage: {indicator_context.bottom_stage}\n"
                shared_core_context += f"Top Stage: {indicator_context.top_stage}\n"
                shared_core_context += f"Regime: {indicator_context.regime}\n"
                if decision.position_band:
                    shared_core_context += f"Position Band: {decision.position_band}\n"
                if decision.decision_confidence:
                    shared_core_context += f"Decision Confidence: {decision.decision_confidence}\n"
                if decision.trigger_add:
                    shared_core_context += f"Add Triggers: {', '.join(decision.trigger_add)}\n"
                if decision.risk_note:
                    shared_core_context += f"Risk Note: {decision.risk_note}\n"
                shared_core_context += "---\n"
                logger.info("🚀 MRA_SHARED_CORE_LOADED", as_of=indicator_context.as_of, mode=robot_mode, has_real=has_real_mode)
            except Exception as e:
                logger.error("🚀 MRA_SHARED_CORE_EXCEPTION", error=str(e), robot_project_root=robot_project_root[:50] if robot_project_root else "not_set")
                
                if has_real_mode:
                    # Real mode intended but exception - BLOCK
                    return {
                        "reply": f"❌ BLOCKED: Real mode configured but shared_core raised exception:\n{str(e)}\n"
                                 f"ROBOT_PROJECT_ROOT: {robot_project_root[:100]}",
                        "status": "blocked",
                        "reason": f"shared_core_exception: {type(e).__name__}"
                    }
                
                # Demo mode - log and continue with warning
                fallback_reason = str(e)
                logger.warning("🚀 MRA_FALLBACK_DEMO_MODE", error=fallback_reason[:50], robot_project_root="not_set")
        else:
            if has_real_mode:
                # Real mode intended but shared_core not loaded - BLOCK
                logger.error("🚀 MRA_BLOCKED_SHARED_CORE_UNAVAILABLE", robot_project_root=robot_project_root)
                return {
                    "reply": "❌ BLOCKED: Real mode configured (ROBOT_PROJECT_ROOT set) but shared_core module not available.\n"
                             "Check Python import and shared_core installation.",
                    "status": "blocked",
                    "reason": "shared_core_import_unavailable"
                }
            
            shared_core_context = "\n【⚠️ 降级模式】\nshared_core 模块未加载，使用 LLM 回答\n"

        # Auto-detect if this is a news search request
        is_news_query = any(kw in user_message.lower() for kw in NEWS_KEYWORDS)

        news_context = ""
        if is_news_query:
            search_query = user_message + " bitcoin BTC cryptocurrency"
            logger.info("mra_web_search", query=search_query[:80])

            # Run Tavily and X search in parallel
            tavily_items, x_items = await asyncio.gather(
                search_btc_news(search_query, max_results=8),
                search_btc_x_posts("BTC bitcoin 最新", max_results=10),
            )

            sections = []

            if tavily_items:
                lines = []
                for i, item in enumerate(tavily_items, 1):
                    date = item.get("date", "")[:10] if item.get("date") else "—"
                    lines.append(
                        f"{i}. [{date}] **{item['title']}** ({item['source']})\n"
                        f"   {item['content'][:300]}"
                    )
                sections.append("【Tavily 实时搜索结果】\n" + "\n".join(lines))
                logger.info("mra_tavily_found", count=len(tavily_items))

            if x_items:
                lines = [f"{i}. {p['text'][:250]} — @{p['author']} [{p['date'][:10]}]" for i, p in enumerate(x_items, 1)]
                sections.append("【X (Twitter) 实时热帖】\n" + "\n".join(lines))
                logger.info("mra_x_found", count=len(x_items))

            if sections:
                news_context = "\n\n".join(sections)
            else:
                news_context = "【搜索未返回结果，以下分析基于知识库，截止时间可能早于当前日期】"

        # Build prompt - shared_core data has highest priority
        system = self.get_system_prompt()

        if group_chat_mode and chat_log:
            prompt_parts = [
                shared_core_context,  # Phase 2: Real data first
                "以下是当前群聊记录：\n" + chat_log,
                "老板的原始指令是：" + user_message,
            ]
        else:
            prompt_parts = [
                shared_core_context,  # Phase 2: Real data first
                user_message
            ]

        if news_context:
            prompt_parts.insert(1, news_context)  # Web search results come after shared_core

        if archive_context:
            prompt_parts.insert(0, "【档案室资料】\n" + archive_context)

        full_prompt = "\n\n".join(prompt_parts)

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": full_prompt},
            ],
            temperature=0.4,
            max_tokens=1024,
        )
        reply = response.choices[0].message.content or ""
        return {"reply": reply}

    async def _handle_workflow(self, input_data: dict) -> dict:
        data_sources = input_data.get("data_sources", {})
        focus_areas = input_data.get("focus_areas", ["on-chain", "macro", "sentiment", "price_structure"])

        prompt = (
            "Analyze the current BTC market state based on the following data and focus areas.\n\n"
            f"Data sources: {json.dumps(data_sources, ensure_ascii=False)}\n"
            f"Focus areas: {focus_areas}\n\n"
            "Produce a structured JSON MarketSnapshot:\n"
            "{\n"
            '  "phase": "accumulation|markup|distribution|markdown",\n'
            '  "bottom_resonance": 0.0-1.0,\n'
            '  "top_risk": 0.0-1.0,\n'
            '  "btc_price": <current price>,\n'
            '  "key_observations": ["...", "..."],\n'
            '  "indicators": {\n'
            '    "mvrv_z": <value>,\n'
            '    "nupl": <value>,\n'
            '    "puell_multiple": <value>,\n'
            '    "stf_deviation": <value>\n'
            "  },\n"
            '  "data_citations": ["source1", "source2"]\n'
            "}\n"
            "Be factual. Do not speculate. Cite data sources."
        )

        response = await self._chat(prompt)
        try:
            snapshot = json.loads(response)
        except json.JSONDecodeError:
            snapshot = {
                "raw_analysis": response,
                "phase": "unknown",
                "bottom_resonance": 0.0,
                "top_risk": 0.0,
                "btc_price": 0.0,
                "key_observations": [],
            }
        return snapshot


register_agent(MarketResearchAnalyst())
