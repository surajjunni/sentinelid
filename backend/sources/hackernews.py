"""Hacker News via the keyless Algolia search API.

No key, no limits worth worrying about. Gives points and comment counts,
which we use as engagement signal.
"""
from __future__ import annotations

import httpx
from datetime import datetime, timezone
from typing import List

from .base import Source, SourceResult, Item

HN_URL = "https://hn.algolia.com/api/v1/search_by_date"


class HackerNews(Source):
    name = "hackernews"

    async def fetch(self, region: str, query: str = "", limit: int = 50) -> SourceResult:
        terms = " ".join(t for t in [region, query] if t).strip()
        if not terms:
            terms = "news"
        params = {"query": terms, "tags": "story", "hitsPerPage": str(min(limit, 50))}
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.get(HN_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as e:
            return SourceResult(self.name, [], ok=False, note=f"Hacker News request failed: {e}")

        items: List[Item] = []
        for h in data.get("hits", []):
            title = h.get("title") or h.get("story_title") or ""
            if not title:
                continue
            ts = h.get("created_at_i")
            published = (
                datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if ts else h.get("created_at")
            )
            oid = h.get("objectID", "")
            items.append(
                Item(
                    source=self.name,
                    title=title,
                    url=h.get("url") or f"https://news.ycombinator.com/item?id={oid}",
                    author=h.get("author", ""),
                    domain="news.ycombinator.com",
                    language="en",
                    published=published,
                    likes=int(h.get("points") or 0),
                    comments=int(h.get("num_comments") or 0),
                )
            )
        return SourceResult(self.name, items, ok=True, note="" if items else "No HN stories matched.")
