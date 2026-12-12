"""Broadcaster RSS feeds (keyless, real-time).

Pulls straight from named news channels and filters headlines by the region /
query terms. No API key needed. Edit FEEDS to add your own channels.
"""
from __future__ import annotations

import asyncio
import httpx
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from typing import List

from .base import Source, SourceResult, Item

# channel label -> RSS url
FEEDS = {
    "BBC": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "Reuters": "https://www.reutersagency.com/feed/?best-topics=top-news&post_type=best",
    "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
    "The Guardian": "https://www.theguardian.com/world/rss",
    "NDTV": "https://feeds.feedburner.com/ndtvnews-world-news",
    "NPR": "https://feeds.npr.org/1004/rss.xml",
}


def _text(el, tag):
    child = el.find(tag)
    return (child.text or "").strip() if child is not None and child.text else ""


def _iso(raw: str) -> str:
    try:
        return parsedate_to_datetime(raw).isoformat()
    except Exception:
        return raw or ""


class RssNews(Source):
    name = "rss"

    async def _one(self, client, label, url) -> List[Item]:
        try:
            resp = await client.get(url, headers={"User-Agent": "RegionPulse/0.1"})
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
        except Exception:
            return []
        items: List[Item] = []
        for it in root.iter("item"):
            title = _text(it, "title")
            if not title:
                continue
            items.append(Item(
                source=self.name,
                title=title,
                text=_text(it, "description")[:500],
                url=_text(it, "link"),
                author=label,
                domain=label,
                language="en",
                published=_iso(_text(it, "pubDate")),
            ))
        return items

    async def fetch(self, region: str, query: str = "", limit: int = 50) -> SourceResult:
        terms = [t.lower() for t in [region, query] if t and t.strip()]
        try:
            async with httpx.AsyncClient(timeout=8, follow_redirects=True) as client:
                results = await asyncio.gather(
                    *[self._one(client, label, url) for label, url in FEEDS.items()]
                )
        except Exception as e:
            return SourceResult(self.name, [], ok=False, note=f"RSS fetch failed: {e}")

        all_items: List[Item] = [i for sub in results for i in sub]
        if terms:
            filtered = [
                i for i in all_items
                if all(t in (i.title + " " + i.text).lower() for t in terms)
            ]
            # If strict AND match is too thin, fall back to OR match.
            if len(filtered) < 3:
                filtered = [
                    i for i in all_items
                    if any(t in (i.title + " " + i.text).lower() for t in terms)
                ]
            all_items = filtered
        all_items = all_items[:limit]
        note = "" if all_items else "No channel headlines matched this region/query."
        return SourceResult(self.name, all_items, ok=True, note=note)
