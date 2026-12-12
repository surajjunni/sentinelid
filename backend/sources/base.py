"""Common data model and connector interface for all content sources.

Every source (news, X, Instagram, ...) turns whatever it can fetch into a
list of `Item`s with the same shape, so the rest of the app never has to care
where a piece of content came from.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any


@dataclass
class Item:
    """One piece of content from any source."""

    source: str                       # "news" | "x" | "instagram"
    title: str                        # headline or post text (short)
    url: str = ""
    text: str = ""                    # fuller body/caption if available
    author: str = ""
    domain: str = ""                  # publisher / handle
    language: str = ""
    country: str = ""                 # ISO-ish source country if known
    published: Optional[str] = None   # ISO 8601 string
    image: str = ""
    # Engagement signals. Not every source has every field.
    likes: int = 0
    shares: int = 0
    comments: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SourceResult:
    """What a connector returns: the items plus a status the UI can show."""

    source: str
    items: List[Item] = field(default_factory=list)
    ok: bool = True
    note: str = ""      # human-readable status, e.g. "needs X_BEARER_TOKEN"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "ok": self.ok,
            "note": self.note,
            "count": len(self.items),
            "items": [i.to_dict() for i in self.items],
        }


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Source:
    """Base class for a content source connector."""

    name: str = "base"

    async def fetch(self, region: str, query: str = "", limit: int = 50) -> SourceResult:
        raise NotImplementedError
