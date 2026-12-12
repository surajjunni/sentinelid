"""Instagram adapter (disabled by default).

Instagram has no free, ToS-compliant public search API. The Graph API only
reads accounts you own or manage (Business/Creator), not general public content
by region or topic. So this connector is a documented placeholder: it returns
cleanly with a note and never scrapes.

If you later obtain access (your own Business account via a long-lived token,
or a licensed third-party provider), implement fetch() here and the rest of the
app will pick it up automatically.
"""
from __future__ import annotations

import os

from .base import Source, SourceResult


class Instagram(Source):
    name = "instagram"

    async def fetch(self, region: str, query: str = "", limit: int = 50) -> SourceResult:
        if not os.environ.get("INSTAGRAM_PROVIDER_TOKEN", "").strip():
            return SourceResult(
                self.name, [], ok=True,
                note="Instagram disabled: no free public search API exists. Wire a licensed provider or your own Business-account token to enable.",
            )
        # Placeholder for a future provider integration.
        return SourceResult(
            self.name, [], ok=True,
            note="Instagram provider token set, but no provider integration is implemented yet.",
        )
