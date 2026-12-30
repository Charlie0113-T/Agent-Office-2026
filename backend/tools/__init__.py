"""Agent tools: web search via Tavily + X (Twitter) real-time search."""

import asyncio
import httpx
import structlog

from config import settings

logger = structlog.get_logger()


# ── Tavily Search ──────────────────────────────────────────────────────────

async def search_btc_news(query: str = "BTC bitcoin news", max_results: int = 8) -> list[dict]:
    """Search latest BTC news via Tavily API."""
    api_key = settings.tavily_api_key
    if not api_key:
        logger.warning("tavily_no_api_key")
        return []
    try:
        async with httpx.AsyncClient(timeout=settings.tavily_timeout_seconds) as client:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": api_key,
                    "query": query,
                    "search_depth": "advanced",
                    "topic": "news",
                    "max_results": max_results,
                    "include_answer": False,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results", [])
            logger.info("tavily_search_ok", count=len(results), query=query[:60])
            return [
                {
                    "title": r.get("title", ""),
                    "content": r.get("content", ""),
                    "url": r.get("url", ""),
                    "date": r.get("published_date", ""),
                    "source": r.get("url", "").split("/")[2] if r.get("url") else "",
                }
                for r in results
            ]
    except Exception as e:
        logger.warning("tavily_search_failed", error=str(e))
        return []


# ── X (Twitter) Search ─────────────────────────────────────────────────────

async def search_btc_x_posts(query: str = "BTC bitcoin", max_results: int = 10) -> list[dict]:
    """Search recent X (Twitter) posts about BTC via Bearer Token."""
    bearer_token = settings.x_bearer_token
    if not bearer_token:
        logger.warning("x_no_bearer_token")
        return []
    try:
        # URL-decode the bearer token in case it was stored percent-encoded
        from urllib.parse import unquote
        token = unquote(bearer_token)

        search_query = f"{query} -is:retweet lang:en OR lang:zh"
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(
                "https://api.twitter.com/2/tweets/search/recent",
                headers={"Authorization": f"Bearer {token}"},
                params={
                    "query": search_query,
                    "max_results": min(max_results, 10),
                    "tweet.fields": "created_at,author_id,text,public_metrics",
                    "expansions": "author_id",
                    "user.fields": "username",
                },
            )
            resp.raise_for_status()
            data = resp.json()

            # Build username lookup
            users = {u["id"]: u["username"] for u in data.get("includes", {}).get("users", [])}
            tweets = data.get("data", [])
            logger.info("x_search_ok", count=len(tweets), query=query[:60])
            return [
                {
                    "text": t.get("text", ""),
                    "date": t.get("created_at", ""),
                    "author": users.get(t.get("author_id", ""), "unknown"),
                    "likes": t.get("public_metrics", {}).get("like_count", 0),
                    "retweets": t.get("public_metrics", {}).get("retweet_count", 0),
                }
                for t in tweets
            ]
    except Exception as e:
        logger.warning("x_search_failed", error=str(e))
        return []
