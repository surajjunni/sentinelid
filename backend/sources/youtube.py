"""YouTube news video search via the Data API v3.

Covers news-channel video coverage and gives like + comment counts (great for
the like-vs-dislike view). Needs a free API key in YOUTUBE_API_KEY. Without it,
the connector returns cleanly with a note.

Get a key free: https://console.cloud.google.com -> enable "YouTube Data API v3".
"""
from __future__ import annotations

import os
import httpx
from typing import List

from .base import Source, SourceResult, Item

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"


class YouTube(Source):
    name = "youtube"

    async def fetch(self, region: str, query: str = "", limit: int = 50) -> SourceResult:
        key = os.environ.get("YOUTUBE_API_KEY", "").strip()
        if not key:
            return SourceResult(
                self.name, [], ok=True,
                note="YouTube disabled: set YOUTUBE_API_KEY (free) to pull news-channel video coverage.",
            )
        terms = " ".join(t for t in [region, query, "news"] if t).strip()
        try:
            async with httpx.AsyncClient(timeout=20) as client:
                s = await client.get(SEARCH_URL, params={
                    "part": "snippet", "q": terms, "type": "video",
                    "videoCategoryId": "25",  # News & Politics
                    "order": "date", "maxResults": str(min(limit, 50)), "key": key,
                })
                s.raise_for_status()
                sdata = s.json()
                ids = [it["id"]["videoId"] for it in sdata.get("items", []) if it.get("id", {}).get("videoId")]
                if not ids:
                    return SourceResult(self.name, [], ok=True, note="No YouTube news videos matched.")
                v = await client.get(VIDEOS_URL, params={
                    "part": "statistics,snippet", "id": ",".join(ids), "key": key,
                })
                v.raise_for_status()
                vdata = v.json()
        except httpx.HTTPError as e:
            return SourceResult(self.name, [], ok=False, note=f"YouTube request failed: {e}")

        items: List[Item] = []
        for it in vdata.get("items", []):
            sn = it.get("snippet", {})
            st = it.get("statistics", {})
            vid = it.get("id", "")
            items.append(
                Item(
                    source=self.name,
                    title=sn.get("title", ""),
                    text=sn.get("description", "")[:500],
                    url=f"https://www.youtube.com/watch?v={vid}",
                    author=sn.get("channelTitle", ""),
                    domain="youtube.com",
                    language=sn.get("defaultAudioLanguage", "") or "",
                    published=sn.get("publishedAt"),
                    image=(sn.get("thumbnails", {}).get("medium", {}) or {}).get("url", ""),
                    likes=int(st.get("likeCount") or 0),
                    comments=int(st.get("commentCount") or 0),
                    shares=int(st.get("viewCount") or 0),  # views as reach signal
                )
            )
        return SourceResult(self.name, items, ok=True, note="")
