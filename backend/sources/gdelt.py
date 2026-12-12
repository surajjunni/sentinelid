"""News source backed by GDELT DOC 2.0 API.

GDELT is free, needs no key, monitors news worldwide and is geo-aware, which
makes it the reliable backbone for "what incidents are happening in a region".
Docs: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/
"""
from __future__ import annotations

import asyncio
import httpx
from datetime import datetime, timezone
from typing import List

from .base import Source, SourceResult, Item

GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"


def _parse_seendate(raw: str) -> str:
    # GDELT format: 20261208T120000Z
    try:
        dt = datetime.strptime(raw, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        return dt.isoformat()
    except Exception:
        return raw or ""


class GdeltNews(Source):
    name = "news"

    def __init__(self, timespan: str = "48h"):
        self.timespan = timespan

    def _build_query(self, region: str, query: str) -> str:
        parts: List[str] = []
        region = (region or "").strip()
        query = (query or "").strip()
        if region:
            # Quote multi-word regions so GDELT treats them as a phrase.
            parts.append(f'"{region}"' if " " in region else region)
        if query:
            parts.append(f'"{query}"' if " " in query else query)
        if not parts:
            parts.append("news")
        return " ".join(parts)

    async def fetch(self, region: str, query: str = "", limit: int = 50) -> SourceResult:
        q = self._build_query(region, query)
        params = {
            "query": q,
            "mode": "artlist",
            "maxrecords": str(min(limit, 250)),
            "format": "json",
            "timespan": self.timespan,
            "sort": "datedesc",
        }
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(
                    GDELT_URL, params=params,
                    headers={"User-Agent": "RegionPulse/0.1 (news aggregator)"},
                )
                # GDELT throttles to ~1 request / 5s; back off briefly once on 429.
                if resp.status_code == 429:
                    await asyncio.sleep(2)
                    resp = await client.get(
                        GDELT_URL, params=params,
                        headers={"User-Agent": "RegionPulse/0.1 (news aggregator)"},
                    )
            if resp.status_code == 429:
                return SourceResult(self.name, [], ok=False, note="GDELT is rate-limiting (1 request / 5s). Wait a moment and scan again.")
            resp.raise_for_status()
            # GDELT sometimes returns empty body or HTML on throttling.
            if not resp.text.strip():
                return SourceResult(self.name, [], ok=True, note="No news matched this region/time window.")
            data = resp.json()
        except httpx.HTTPError as e:
            detail = str(e) or type(e).__name__
            return SourceResult(self.name, [], ok=False, note=f"GDELT unreachable/slow ({detail}). It rate-limits to 1 req/5s; retry shortly.")
        except ValueError:
            return SourceResult(self.name, [], ok=False, note="GDELT returned a non-JSON response (likely rate-limited). Try again shortly.")

        articles = data.get("articles", []) or []
        items: List[Item] = []
        for a in articles:
            items.append(
                Item(
                    source=self.name,
                    title=a.get("title", "").strip(),
                    url=a.get("url", ""),
                    domain=a.get("domain", ""),
                    language=a.get("language", ""),
                    country=a.get("sourcecountry", ""),
                    published=_parse_seendate(a.get("seendate", "")),
                    image=a.get("socialimage", ""),
                    author=a.get("domain", ""),
                )
            )
        note = "" if items else "No news matched this region/time window."
        return SourceResult(self.name, items, ok=True, note=note)
