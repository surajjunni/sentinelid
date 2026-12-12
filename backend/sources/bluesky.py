"""Bluesky via authenticated post search.

Bluesky's public AppView now rejects unauthenticated `searchPosts` (403), so
this connector signs in with a free **app password** and then searches. It
exposes like / repost / reply counts, our like-vs-dislike signal.

Setup (free): in the Bluesky app, Settings -> App Passwords -> add one, then set
    BLUESKY_IDENTIFIER=you.bsky.social
    BLUESKY_APP_PASSWORD=xxxx-xxxx-xxxx-xxxx
Without these the connector returns cleanly with a note.
"""
from __future__ import annotations

import os
import time
import httpx
from typing import List, Optional

from .base import Source, SourceResult, Item

PDS = "https://bsky.social"
SESSION_URL = f"{PDS}/xrpc/com.atproto.server.createSession"
SEARCH_URL = f"{PDS}/xrpc/app.bsky.feed.searchPosts"


class Bluesky(Source):
    name = "bluesky"

    def __init__(self) -> None:
        self._jwt: Optional[str] = None
        self._jwt_at: float = 0.0

    async def _session(self, ident: str, pw: str) -> Optional[str]:
        if self._jwt and time.time() - self._jwt_at < 90 * 60:
            return self._jwt
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(SESSION_URL, json={"identifier": ident, "password": pw})
        resp.raise_for_status()
        self._jwt = resp.json().get("accessJwt")
        self._jwt_at = time.time()
        return self._jwt

    async def fetch(self, region: str, query: str = "", limit: int = 50) -> SourceResult:
        ident = os.environ.get("BLUESKY_IDENTIFIER", "").strip()
        pw = os.environ.get("BLUESKY_APP_PASSWORD", "").strip()
        if not (ident and pw):
            return SourceResult(
                self.name, [], ok=True,
                note="Bluesky disabled: set BLUESKY_IDENTIFIER and BLUESKY_APP_PASSWORD (free app password) to enable.",
            )

        terms = " ".join(t for t in [region, query] if t).strip() or "news"
        try:
            jwt = await self._session(ident, pw)
            async with httpx.AsyncClient(timeout=20) as client:
                resp = await client.get(
                    SEARCH_URL,
                    params={"q": terms, "limit": str(min(max(limit, 1), 100)), "sort": "top"},
                    headers={"Authorization": f"Bearer {jwt}", "User-Agent": "RegionPulse/0.1"},
                )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as e:
            return SourceResult(self.name, [], ok=False, note=f"Bluesky request failed: {e}")

        items: List[Item] = []
        for p in data.get("posts", []):
            rec = p.get("record", {}) or {}
            text = rec.get("text", "")
            if not text:
                continue
            author = p.get("author", {}) or {}
            handle = author.get("handle", "")
            uri = p.get("uri", "")
            rkey = uri.rsplit("/", 1)[-1] if uri else ""
            web_url = f"https://bsky.app/profile/{handle}/post/{rkey}" if handle and rkey else ""
            items.append(
                Item(
                    source=self.name,
                    title=text[:140],
                    text=text,
                    url=web_url,
                    author=handle,
                    domain="bsky.app",
                    language=(rec.get("langs") or [""])[0],
                    published=rec.get("createdAt") or p.get("indexedAt"),
                    likes=int(p.get("likeCount") or 0),
                    shares=int(p.get("repostCount") or 0),
                    comments=int(p.get("replyCount") or 0),
                )
            )
        return SourceResult(self.name, items, ok=True, note="" if items else "No Bluesky posts matched.")
