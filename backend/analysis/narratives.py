"""Group raw items into narrative "incidents".

Dependency-free clustering: each item is reduced to a set of significant words;
items are greedily grouped when they share enough of those words. Each resulting
incident gets a label, the sources that carried it, total engagement, a time
window, and an aggregate like/dislike reception.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Any

from ..sources.base import Item
from .sentiment import score_item, text_polarity, label_for

STOPWORDS = set("""
a an the and or but if then so of to in on for with at by from into over after
before as is are was were be been being this that these those it its it's he she
they we you i his her their our your my new says say said will would can could
how why what when where who amid over under up down out about more most than two
first after before latest report reports update news video live breaking
""".split())

_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]+")


def _keywords(item: Item) -> set:
    words = _WORD.findall(item.title.lower())
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def _similar(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    return inter / min(len(a), len(b))  # overlap coefficient


def cluster(items: List[Item], threshold: float = 0.34) -> List[List[int]]:
    kws = [_keywords(it) for it in items]
    clusters: List[Dict[str, Any]] = []  # {"idx":[...], "kw":set}
    for i, kw in enumerate(kws):
        best, best_sim = -1, 0.0
        for c, cl in enumerate(clusters):
            sim = _similar(kw, cl["kw"])
            if sim > best_sim:
                best, best_sim = c, sim
        if best >= 0 and best_sim >= threshold:
            clusters[best]["idx"].append(i)
            clusters[best]["kw"] |= kw
        else:
            clusters.append({"idx": [i], "kw": set(kw)})
    return [c["idx"] for c in clusters]


def _label(items: List[Item]) -> str:
    counter: Counter = Counter()
    for it in items:
        for w in _keywords(it):
            counter[w] += 1
    top = [w for w, _ in counter.most_common(4)]
    if not top:
        return items[0].title[:60] if items else "Untitled"
    return " · ".join(top)


def build_incidents(items: List[Item]) -> List[Dict[str, Any]]:
    groups = cluster(items)
    incidents: List[Dict[str, Any]] = []

    for gi, idxs in enumerate(groups):
        group = [items[i] for i in idxs]

        rec_w = total_w = 0.0
        scored = []
        for it in group:
            reception, weight = score_item(it)
            scored.append((it, reception, weight))
            total_w += weight
            rec_w += reception * weight

        # mean reception in [-1, 1]; map to a 0-100 like/dislike split so that
        # neutral coverage reads ~50/50 rather than defaulting to one side.
        mean_reception = round(rec_w / (total_w or 1.0), 3)
        like_pct = round(50 * (mean_reception + 1))
        dislike_pct = 100 - like_pct

        engagement = sum(it.likes + it.comments + it.shares for it in group)
        sources = sorted({it.source for it in group})
        times = [it.published for it in group if it.published]
        scored.sort(key=lambda s: s[1])  # most disliked first

        incidents.append({
            "id": gi,
            "label": _label(group),
            "headline": max(group, key=lambda it: it.likes + it.comments + it.shares).title,
            "size": len(group),
            "sources": sources,
            "engagement": engagement,
            "like_pct": like_pct,
            "dislike_pct": dislike_pct,
            "reception": mean_reception,
            "mood": label_for(mean_reception),
            "first_seen": min(times) if times else None,
            "last_seen": max(times) if times else None,
            "most_disliked": [i.to_dict() for i, _, _ in scored[:2]],
            "most_liked": [i.to_dict() for i, _, _ in reversed(scored[-2:])],
            "items": [
                {**it.to_dict(), "reception": round(r, 3), "mood": label_for(r)}
                for it, r, _ in scored
            ],
        })

    # Biggest, most-engaged incidents first.
    incidents.sort(key=lambda x: (x["size"], x["engagement"]), reverse=True)
    for rank, inc in enumerate(incidents):
        inc["id"] = rank
    return incidents
