"""Minimal tools module shim for smoke testing."""

from typing import List, Dict, Any
import asyncio


async def search_btc_news(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """Mock search for BTC news via Tavily.
    
    In smoke tests, returns empty list.
    """
    await asyncio.sleep(0)  # yield to event loop
    return []


async def search_btc_x_posts(query: str, max_results: int = 10) -> List[Dict[str, Any]]:
    """Mock search for BTC X/Twitter posts.
    
    In smoke tests, returns empty list.
    """
    await asyncio.sleep(0)  # yield to event loop
    return []
