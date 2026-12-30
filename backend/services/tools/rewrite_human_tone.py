"""
Rewrite-human-tone tool — AutoGen FunctionTool wrapper for style guard.

Agents call this to check and optionally rewrite their output before
submitting to Compliance Guard.
"""

from __future__ import annotations

import json
import structlog
from dataclasses import asdict

from services.style_guard import check_ai_tone, rewrite_human_tone as _rewrite

logger = structlog.get_logger()


async def check_and_rewrite(text: str, auto_rewrite: bool = True) -> str:
    """
    AutoGen-compatible function tool.

    1. Checks text for forbidden AI-tone patterns.
    2. If auto_rewrite=True and patterns found, rewrites via LLM.
    3. Returns JSON with score, matches, and optionally rewritten text.
    """
    if auto_rewrite:
        result = await _rewrite(text)
    else:
        result = check_ai_tone(text)

    return json.dumps(asdict(result), ensure_ascii=False, default=str)
