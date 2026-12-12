"""Lightweight, dependency-free sentiment + reception scoring.

No heavy ML model: a compact opinion lexicon scores the tone of a headline or
post, and that tone is combined with real engagement (likes, and up/down votes
where a source provides them) into a single "reception" value in [-1, 1]:
    +1 = strongly liked,  -1 = strongly disliked.
"""
from __future__ import annotations

import math
import re
from typing import List, Tuple

from ..sources.base import Item

POSITIVE = {
    "win", "wins", "won", "success", "successful", "boost", "boosts", "surge", "gain",
    "gains", "record", "breakthrough", "hope", "hopeful", "support", "praise", "praised",
    "celebrate", "celebrated", "agreement", "deal", "peace", "recovery", "recover",
    "improve", "improved", "growth", "strong", "safe", "rescue", "rescued", "help",
    "progress", "approve", "approved", "relief", "thriving", "optimistic", "milestone",
    "good", "great", "best", "positive", "benefit", "resolved", "heroic", "award",
}
NEGATIVE = {
    "war", "attack", "attacks", "attacked", "kill", "killed", "dead", "death", "deaths",
    "crisis", "crash", "collapse", "fear", "fears", "protest", "protests", "violence",
    "violent", "scandal", "corruption", "fraud", "ban", "banned", "threat", "threats",
    "disaster", "tragedy", "fail", "failed", "failure", "loss", "losses", "decline",
    "outrage", "angry", "anger", "controversy", "controversial", "backlash", "riot",
    "shooting", "bomb", "blast", "flood", "quake", "fire", "injured", "victim", "victims",
    "corrupt", "arrest", "arrested", "lawsuit", "layoffs", "recession", "shortage",
    "bad", "worst", "negative", "danger", "dangerous", "warning", "chaos", "deadly",
}
NEGATORS = {"not", "no", "never", "without", "n't"}

_WORD = re.compile(r"[a-z']+")


def text_polarity(text: str) -> float:
    """Lexicon polarity of a piece of text in [-1, 1]."""
    words = _WORD.findall((text or "").lower())
    if not words:
        return 0.0
    score = 0
    hits = 0
    for i, w in enumerate(words):
        # Try the word, then a crude singular (floods -> flood, attacks -> attack).
        stem = w[:-1] if len(w) > 4 and w.endswith("s") else w
        val = 0
        if w in POSITIVE or stem in POSITIVE:
            val = 1
        elif w in NEGATIVE or stem in NEGATIVE:
            val = -1
        if val:
            prev = words[i - 1] if i > 0 else ""
            if prev in NEGATORS:
                val = -val
            score += val
            hits += 1
    if hits == 0:
        return 0.0
    # Normalise by sqrt(hits) so a couple of strong words count without a long
    # article drowning them out.
    return max(-1.0, min(1.0, score / math.sqrt(hits * 2)))


def label_for(polarity: float) -> str:
    if polarity > 0.15:
        return "positive"
    if polarity < -0.15:
        return "negative"
    return "neutral"


def score_item(item: Item) -> Tuple[float, float]:
    """Return (reception, weight) for one item.

    reception in [-1, 1]; weight ~ how much attention it got (for aggregation).
    """
    tone = text_polarity(item.title + ". " + item.text)

    if item.source == "reddit":
        # Reddit carries an explicit like/dislike split (we stored dislike
        # estimate in `shares`). Blend vote balance with tone.
        ups, downs = item.likes, item.shares
        total = ups + downs
        vote_balance = (ups - downs) / total if total else 0.0
        reception = 0.65 * vote_balance + 0.35 * tone
        weight = math.log10(total + item.comments + 10)
    else:
        # No explicit downvotes: tone is the main like/dislike cue, amplified a
        # little by how much engagement it drew.
        eng = item.likes + item.comments + item.shares
        reception = tone
        weight = math.log10(eng + 10)

    return max(-1.0, min(1.0, reception)), max(weight, 0.5)
