"""X (Twitter) source via the official API v2 recent-search endpoint.

Requires a paid X API bearer token in the X_BEARER_TOKEN environment variable.
Without it, the connector returns cleanly with a note instead of failing, so
the rest of the app keeps working on news alone.

There is no reliable, ToS-compliant way to read public X content without the
paid API, so this adapter does not scrape.
"""
from __future__ import annotations

import os
import httpx
from typing import List

from .base import Source, SourceResult, Item

SEARCH_URL = "https://api.twitter.com/2/tweets/search/recent"


class XSource(Source):
    name = "x"

    async def fetch(self, region: str, query: str = "", limit: int = 50) -> SourceResult:
        token = os.environ.get("X_BEARER_TOKEN", "").strip()
        if not token:
            return SourceResult(
                self.name, [], ok=True,
                note="X disabled: set X_BEARER_TOKEN (paid X API) to enable.",
            )

        terms = " ".join(t for t in [region, query] if t).strip() or "news"
        q = f"{terms} -is:retweet lang:en"
        params = {
            "query": q,
            "max_results": str(min(max(limit, 10), 100)),
            "tweet.fields": "created_at,public_metrics,lang",
            "expansions": "author_id",
            "user.fields": "username,name",
        }
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.get(
                    SEARCH_URL, params=params,
                    headers={"Authorization": f"Bearer {token}"},
                )
            if resp.status_code == 429:
                return SourceResult(self.name, [], ok=False, note="X rate limit hit. Try again later.")
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as e:
            return SourceResult(self.name, [], ok=False, note=f"X request failed: {e}")

        users = {u["id"]: u for u in data.get("includes", {}).get("users", [])}
        items: List[Item] = []
        for t in data.get("data", []):
            m = t.get("public_metrics", {})
            u = users.get(t.get("author_id", ""), {})
            text = t.get("text", "")
            items.append(
                Item(
                    source=self.name,
                    title=text[:140],
                    text=text,
                    url=f"https://x.com/i/web/status/{t.get('id','')}",
                    author=u.get("username", ""),
                    domain="x.com",
                    language=t.get("lang", ""),
                    published=t.get("created_at"),
                    likes=m.get("like_count", 0),
                    shares=m.get("retweet_count", 0),
                    comments=m.get("reply_count", 0),
                )
            )
        return SourceResult(self.name, items, ok=True, note="" if items else "No recent posts matched.")
