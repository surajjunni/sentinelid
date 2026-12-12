"""Reddit via the official API (free OAuth, non-commercial).

This is the best free source for the like-vs-dislike feature: each post carries
a score and an `upvote_ratio` (share of votes that were upvotes), from which we
derive approximate likes and dislikes.

Setup (free): create a "script" app at https://www.reddit.com/prefs/apps and set
    REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET
Without those env vars the connector returns cleanly with a note.
"""
from __future__ import annotations

import os
import time
import httpx
from datetime import datetime, timezone
from typing import List, Optional

from .base import Source, SourceResult, Item

TOKEN_URL = "https://www.reddit.com/api/v1/access_token"
SEARCH_URL = "https://oauth.reddit.com/search"
USER_AGENT = "RegionPulse/0.1 (regional incident monitor)"


class Reddit(Source):
    name = "reddit"

    def __init__(self) -> None:
        self._token: Optional[str] = None
        self._token_expiry: float = 0.0

    async def _get_token(self, cid: str, secret: str) -> Optional[str]:
        if self._token and time.time() < self._token_expiry - 30:
            return self._token
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(
                TOKEN_URL,
                data={"grant_type": "client_credentials"},
                auth=(cid, secret),
                headers={"User-Agent": USER_AGENT},
            )
        resp.raise_for_status()
        payload = resp.json()
        self._token = payload.get("access_token")
        self._token_expiry = time.time() + int(payload.get("expires_in", 3600))
        return self._token

    async def fetch(self, region: str, query: str = "", limit: int = 50) -> SourceResult:
        cid = os.environ.get("REDDIT_CLIENT_ID", "").strip()
        secret = os.environ.get("REDDIT_CLIENT_SECRET", "").strip()
        if not (cid and secret):
            return SourceResult(
                self.name, [], ok=True,
                note="Reddit disabled: set REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET (free) to enable up/downvote signal.",
            )

        terms = " ".join(t for t in [region, query] if t).strip() or "news"
        try:
            token = await self._get_token(cid, secret)
            params = {"q": terms, "sort": "relevance", "t": "week", "limit": str(min(limit, 100))}
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.get(
                    SEARCH_URL, params=params,
                    headers={"Authorization": f"Bearer {token}", "User-Agent": USER_AGENT},
                )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as e:
            return SourceResult(self.name, [], ok=False, note=f"Reddit request failed: {e}")

        items: List[Item] = []
        for child in data.get("data", {}).get("children", []):
            d = child.get("data", {})
            score = int(d.get("score") or 0)
            ratio = float(d.get("upvote_ratio") or 0.5)
            # Reddit hides raw downvotes; reconstruct an estimate from score+ratio.
            # score = ups - downs ; ratio = ups / (ups + downs)
            if 0 < ratio < 1 and score > 0:
                total = score / (2 * ratio - 1) if (2 * ratio - 1) != 0 else score
                ups = int(round(total * ratio))
                downs = max(int(round(total * (1 - ratio))), 0)
            else:
                ups, downs = max(score, 0), 0
            ts = d.get("created_utc")
            published = (
                datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if ts else None
            )
            items.append(
                Item(
                    source=self.name,
                    title=d.get("title", ""),
                    text=d.get("selftext", "")[:500],
                    url="https://www.reddit.com" + d.get("permalink", ""),
                    author=d.get("author", ""),
                    domain="r/" + d.get("subreddit", ""),
                    language="en",
                    published=published,
                    likes=ups,
                    shares=downs,          # we repurpose `shares` to carry dislike estimate
                    comments=int(d.get("num_comments") or 0),
                )
            )
        return SourceResult(self.name, items, ok=True, note="" if items else "No Reddit posts matched.")
