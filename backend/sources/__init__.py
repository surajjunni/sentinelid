"""Source registry.

`build_sources()` returns the connectors to run. News + Hacker News + Bluesky
work with zero setup. Reddit activates when its free OAuth keys are present.
X and Instagram stay in the codebase but self-disable unless credentials exist.
"""
from __future__ import annotations

from typing import Dict, List

from .base import Source, SourceResult, Item
from .gdelt import GdeltNews
from .rss import RssNews
from .hackernews import HackerNews
from .bluesky import Bluesky
from .reddit import Reddit
from .youtube import YouTube
from .twitter import XSource
from .instagram import Instagram

# Order here is the order shown in the UI legend.
ALL_SOURCES: Dict[str, Source] = {
    "news": GdeltNews(),
    "rss": RssNews(),
    "youtube": YouTube(),
    "hackernews": HackerNews(),
    "bluesky": Bluesky(),
    "reddit": Reddit(),
    "x": XSource(),
    "instagram": Instagram(),
}


def build_sources(selected: List[str] = None) -> Dict[str, Source]:
    if not selected:
        return ALL_SOURCES
    return {k: v for k, v in ALL_SOURCES.items() if k in selected}


__all__ = ["Source", "SourceResult", "Item", "build_sources", "ALL_SOURCES"]
