"""RegionPulse backend.

Run:  uvicorn backend.api:app --reload --port 8000
Then open http://localhost:8000
"""
from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .sources import build_sources, ALL_SOURCES
from .analysis import build_incidents
from . import safety

app = FastAPI(title="RegionPulse", version="0.1.0")

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

# Which env var (if any) each source needs to be active.
SOURCE_REQUIREMENTS = {
    "news": None,
    "rss": None,
    "hackernews": None,
    "bluesky": "BLUESKY_IDENTIFIER",
    "youtube": "YOUTUBE_API_KEY",
    "reddit": "REDDIT_CLIENT_ID",
    "x": "X_BEARER_TOKEN",
    "instagram": "INSTAGRAM_PROVIDER_TOKEN",
}

SOURCE_LABELS = {
    "news": "News (GDELT)",
    "rss": "News channels (RSS)",
    "youtube": "YouTube news",
    "hackernews": "Hacker News",
    "bluesky": "Bluesky",
    "reddit": "Reddit",
    "x": "X / Twitter",
    "instagram": "Instagram",
}


@app.get("/api/sources")
def list_sources():
    out = []
    for key in ALL_SOURCES:
        req = SOURCE_REQUIREMENTS.get(key)
        active = req is None or bool(os.environ.get(req, "").strip())
        out.append({
            "key": key,
            "label": SOURCE_LABELS.get(key, key),
            "keyless": req is None,
            "active": active,
            "requires": req,
        })
    return {"sources": out}


@app.get("/api/scan")
async def scan(
    region: str = Query("", description="Region/place, e.g. 'Kerala' or 'Ukraine'"),
    query: str = Query("", description="Optional topic filter"),
    preset: Optional[str] = Query(None, description="Incident type: breaches|hatecrimes|scams"),
    sources: Optional[str] = Query(None, description="Comma-separated source keys"),
    limit: int = Query(40, ge=5, le=100),
):
    # A preset injects topic keywords. GDELT gets boolean syntax; keyword-only
    # sources get a plain phrase they can actually match.
    query_boolean = query
    query_simple = query
    if preset and preset in safety.SCAN_PRESETS:
        p = safety.SCAN_PRESETS[preset]
        query_boolean = f"{query} {p['query']}".strip() if query else p["query"]
        query_simple = f"{query} {p['terms']}".strip() if query else p["terms"]

    selected: List[str] = [s for s in (sources or "").split(",") if s] or None
    connectors = build_sources(selected)

    results = await asyncio.gather(
        *[
            c.fetch(
                region=region,
                query=query_boolean if key in safety.BOOLEAN_QUERY_SOURCES else query_simple,
                limit=limit,
            )
            for key, c in connectors.items()
        ],
        return_exceptions=True,
    )

    source_status = []
    all_items = []
    for (key, _), res in zip(connectors.items(), results):
        if isinstance(res, Exception):
            source_status.append({"source": key, "ok": False, "note": f"error: {res}", "count": 0})
            continue
        source_status.append({
            "source": key, "ok": res.ok, "note": res.note, "count": len(res.items),
        })
        all_items.extend(res.items)

    incidents = build_incidents(all_items) if all_items else []

    # Engagement-weighted overall reception; fall back to an unweighted mean
    # when sources carry no engagement (e.g. news/RSS only), so it never shows 0/0.
    weighted = sum(i["engagement"] for i in incidents)
    if weighted > 0:
        like = sum(i["like_pct"] * i["engagement"] for i in incidents) / weighted
    elif incidents:
        like = sum(i["like_pct"] for i in incidents) / len(incidents)
    else:
        like = 0
    summary = {
        "total_items": len(all_items),
        "total_incidents": len(incidents),
        "overall_like_pct": round(like),
        "overall_dislike_pct": round(100 - like) if incidents else 0,
    }

    return JSONResponse({
        "region": region,
        "query": query,
        "summary": summary,
        "sources": source_status,
        "incidents": incidents,
    })


@app.get("/api/presets")
def presets():
    return {"presets": [{"key": k, "label": v["label"]} for k, v in safety.SCAN_PRESETS.items()]}


@app.get("/api/recent-breaches")
async def recent_breaches(limit: int = Query(12, ge=1, le=50)):
    return await safety.recent_breaches(limit=limit)


@app.get("/api/breachcheck")
async def breachcheck(email: str = Query(..., description="YOUR OWN email to self-check")):
    result = await safety.check_account(email)
    result["guidance"] = safety.GUIDANCE if result.get("status") == "pwned" else None
    return result


@app.get("/api/guidance")
def guidance():
    return safety.GUIDANCE


# Serve the frontend (mounted last so /api/* wins).
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
