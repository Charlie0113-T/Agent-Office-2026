"""
Style Guard — detects and optionally rewrites AI-sounding expressions.

Checks content against a list of forbidden patterns typical of
machine-generated Chinese text. Returns an ai_tone_score (0-1),
lists matched patterns, and can do a single rewrite pass.
"""

from __future__ import annotations

import re
import structlog
from dataclasses import dataclass, field
from typing import Optional

from openai import AsyncOpenAI
from config import settings

logger = structlog.get_logger()


# ── Forbidden patterns ───────────────────────────────────────

FORBIDDEN_PATTERNS: list[tuple[str, str]] = [
    # (regex, human-readable label)
    (r"不是[^，。,\.]{1,20}而是", "不是……而是……"),
    (r"既[^，。,\.]{1,20}又", "既……又……"),
    (r"通过[^，。,\.]{1,20}来", "通过……来……"),
    (r"从[^，。,\.]{1,20}到[^，。,\.]{1,20}", "从……到……"),
    (r"这意味着", "这意味着"),
    (r"值得注意的是", "值得注意的是"),
    (r"可以看到", "可以看到"),
    (r"不难发现", "不难发现"),
    (r"首先[，,]", "首先"),
    (r"其次[，,]", "其次"),
    (r"最后[，,]", "最后"),
    (r"以下是", "以下是"),
    (r"综上所述", "综上所述"),
    (r"总而言之", "总而言之"),
    (r"让我们", "让我们"),
    (r"接下来", "接下来"),
    (r"在这个背景下", "在这个背景下"),
    (r"需要指出的是", "需要指出的是"),
    (r"毫无疑问", "毫无疑问"),
    (r"众所周知", "众所周知"),
]


# ── Data objects ─────────────────────────────────────────────


@dataclass
class StyleCheckResult:
    """Result of a style guard check."""

    ai_tone_score: float  # 0.0 = clean, 1.0 = full AI
    forbidden_patterns_found: list[str] = field(default_factory=list)
    rewrite_applied: bool = False
    original_text: str = ""
    rewritten_text: str = ""
    style_notes: list[str] = field(default_factory=list)


# ── Core check function ─────────────────────────────────────


def check_ai_tone(text: str) -> StyleCheckResult:
    """
    Scan text for forbidden AI-tone patterns.
    Returns a StyleCheckResult with score and matched patterns.
    """
    hits: list[str] = []
    for pattern, label in FORBIDDEN_PATTERNS:
        if re.search(pattern, text):
            hits.append(label)

    # Score: ratio of distinct patterns matched vs total patterns
    score = min(len(hits) / max(len(FORBIDDEN_PATTERNS) * 0.3, 1), 1.0)

    notes = []
    if score > 0.5:
        notes.append("高 AI 味：建议整段重写")
    elif score > 0.2:
        notes.append("中度 AI 味：替换标记表达即可")
    elif hits:
        notes.append("轻微 AI 味：个别表达可改")

    return StyleCheckResult(
        ai_tone_score=round(score, 4),
        forbidden_patterns_found=hits,
        original_text=text,
        style_notes=notes,
    )


# ── LLM-powered rewrite ─────────────────────────────────────


async def rewrite_human_tone(text: str) -> StyleCheckResult:
    """
    Check text, then call LLM to rewrite if forbidden patterns found.
    Returns the full StyleCheckResult with rewritten_text if applicable.
    """
    result = check_ai_tone(text)

    if not result.forbidden_patterns_found:
        result.style_notes.append("无需重写")
        return result

    client = AsyncOpenAI(
        api_key=settings.dashscope_api_key,
        base_url=settings.dashscope_base_url,
    )

    system_prompt = (
        "你是一个文风改写助手。\n"
        "任务：把下面这段文字改写成更自然的人话。\n\n"
        "硬性规则：\n"
        "- 禁止使用：不是……而是……、既……又……、通过……来……、从……到……\n"
        "- 禁止使用：这意味着、值得注意的是、可以看到、不难发现\n"
        "- 禁止使用：首先/其次/最后、以下是、综上所述、总而言之\n"
        "- 句子要短\n"
        "- 多写具体动作和数据\n"
        "- 少写抽象词\n"
        "- 不要像 AI 助手，不要像公文，不要像模板化自媒体\n"
        "- 不要自我解释，不要过度总结\n"
        "- 保留原文的核心信息和数据，只改措辞和结构\n\n"
        "只输出改写后的文字，不要加任何解释。"
    )

    response = await client.chat.completions.create(
        model=settings.dashscope_model_light,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": text},
        ],
        temperature=0.4,
        max_tokens=4096,
    )

    rewritten = response.choices[0].message.content or text

    result.rewrite_applied = True
    result.rewritten_text = rewritten
    result.style_notes.append("已通过 LLM 重写一次")

    # Re-check the rewritten text
    recheck = check_ai_tone(rewritten)
    if recheck.forbidden_patterns_found:
        result.style_notes.append(
            f"重写后仍有 {len(recheck.forbidden_patterns_found)} 个命中，建议人工审核"
        )

    logger.info(
        "style_rewrite_done",
        original_score=result.ai_tone_score,
        rewrite_score=recheck.ai_tone_score,
        patterns_before=len(result.forbidden_patterns_found),
        patterns_after=len(recheck.forbidden_patterns_found),
    )

    return result
