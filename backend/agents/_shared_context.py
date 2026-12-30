"""Shared context helper for injecting market data into agent chat mode."""

import os
import structlog

logger = structlog.get_logger()

# Market judgment boundary: content agents MUST NOT independently assess market conditions.
# They consume the shared data as-is and adapt it into content format only.
CONTENT_AGENT_BOUNDARY_RULE = (
    "\n\n【硬性约束 — 市场判断边界】\n"
    "你是内容/渠道侧员工，不是研究员。你必须遵守以下规则：\n"
    "1. 严禁独立判断市场阶段、底部/顶部、趋势方向\n"
    "2. 只能使用上方【市场背景】提供的数据（价格、体制、仓位建议等）\n"
    "3. 如果【市场背景】为空或不足，直接声明'当前无共享市场数据'，不要自行补充\n"
    "4. 可以改变表达形式（语气、格式、长度），但不能改变核心结论\n"
    "5. 不能添加市场背景中没有的价格预测、指标解读或策略建议\n"
)

try:
    from shared_core.adapters.robot_data_access import (
        get_market_snapshot,
        get_indicator_context,
        get_decision_payload,
    )
    SHARED_CORE_AVAILABLE = True
except ImportError:
    SHARED_CORE_AVAILABLE = False


def get_market_context_brief() -> str:
    """Return a brief market context string for content agents in chat mode.

    Returns empty string if shared_core is unavailable or data loading fails.
    """
    if not SHARED_CORE_AVAILABLE:
        return ""

    try:
        snapshot = get_market_snapshot()
        indicator = get_indicator_context()
        decision = get_decision_payload()

        robot_mode = "Real" if os.getenv("ROBOT_PROJECT_ROOT") else "Demo"
        parts = [f"\n【市场背景 — {robot_mode}】"]

        if snapshot.btc_price:
            price_str = f"BTC ${snapshot.btc_price:,.0f}"
            if snapshot.change_24h is not None:
                price_str += f" ({snapshot.change_24h:+.1f}%)"
            parts.append(price_str)
        if indicator.regime:
            parts.append(f"市场体制: {indicator.regime}")
        if indicator.bottom_stage:
            parts.append(f"底部: {indicator.bottom_stage}")
        if indicator.top_stage:
            parts.append(f"顶部: {indicator.top_stage}")
        if decision.position_band:
            parts.append(f"仓位: {decision.position_band}")

        return "\n".join(parts) + "\n---\n" + CONTENT_AGENT_BOUNDARY_RULE
    except Exception as e:
        logger.warning("shared_context_brief_failed", error=str(e))
        return ""
