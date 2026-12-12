"""Breach self-check, incident presets, and response guidance.

Design boundary: the account check works only as a SELF-check. Have I Been Pwned
(HIBP) only returns breaches for an address when queried with an API key, and we
expose it purely so a person can check their OWN email/domain. There is no
lookup for arbitrary third parties, and we never return the leaked data itself,
only the names of breaches an address appeared in. Breach data © HIBP (CC BY 4.0).
"""
from __future__ import annotations

import os
import re
import httpx
from urllib.parse import quote
from typing import Any, Dict, List

HIBP_BASE = "https://haveibeenpwned.com/api/v3"
XON_BASE = "https://api.xposedornot.com/v1"  # free, no key
HUDSONROCK_URL = "https://cavalier.hudsonrock.com/api/json/v2/osint-tools/search-by-email"  # free, no key
USER_AGENT = "RegionPulse-SafetyCheck/0.1"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# --- Incident scan presets (keyword expansions for the main /api/scan) -------

# `query` is GDELT boolean syntax; `terms` is a plain phrase for keyword-only
# sources (Hacker News, RSS, Reddit, Bluesky, YouTube) that can't parse OR/parens.
SCAN_PRESETS: Dict[str, Dict[str, str]] = {
    "breaches": {
        "label": "Data breaches & leaks",
        "query": '(data breach OR "data leak" OR hacked OR "records exposed" OR "personal data" OR ransomware)',
        "terms": "data breach",
    },
    "hatecrimes": {
        "label": "Hate crimes & targeted attacks",
        "query": '("hate crime" OR racist OR antisemitic OR islamophobic OR homophobic OR "targeted attack")',
        "terms": "hate crime",
    },
    "scams": {
        "label": "Scams & fraud",
        "query": '(scam OR fraud OR phishing OR "identity theft")',
        "terms": "scam fraud",
    },
}

# Sources that understand GDELT-style boolean queries.
BOOLEAN_QUERY_SOURCES = {"news"}


# --- HIBP self-check ---------------------------------------------------------

async def recent_breaches(limit: int = 12) -> Dict[str, Any]:
    """Keyless: the public catalog of known breaches, newest first."""
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(
                f"{HIBP_BASE}/breaches",
                headers={"User-Agent": USER_AGENT},
            )
        resp.raise_for_status()
        data = resp.json()
    except httpx.HTTPError as e:
        return {"ok": False, "note": f"Could not load breach catalog: {e}", "breaches": []}

    data.sort(key=lambda b: b.get("AddedDate", ""), reverse=True)
    out = []
    for b in data[:limit]:
        out.append({
            "name": b.get("Title") or b.get("Name"),
            "domain": b.get("Domain", ""),
            "breach_date": b.get("BreachDate", ""),
            "added": b.get("AddedDate", "")[:10],
            "accounts": b.get("PwnCount", 0),
            "data_classes": b.get("DataClasses", []),
            "description_snippet": re.sub("<[^>]+>", "", b.get("Description", ""))[:220],
        })
    return {"ok": True, "note": "", "breaches": out}


async def check_account(email: str) -> Dict[str, Any]:
    """Self-check one email for breach exposure.

    Uses XposedOrNot's free public API by default (no key needed), so the check
    works for everyone out of the box. If HIBP_API_KEY is set, HIBP is used as a
    second, authoritative source. This is a SELF-check only.
    """
    email = (email or "").strip().lower()
    if not EMAIL_RE.match(email):
        return {"ok": False, "status": "invalid", "note": "Enter a valid email address.", "breaches": []}

    # --- Primary: HIBP if a key is configured (authoritative) ---------------
    key = os.environ.get("HIBP_API_KEY", "").strip()
    result = None
    if key:
        result = await _check_hibp(email, key)  # None if HIBP errored
    if result is None:
        result = await _check_xposedornot(email)

    # Second source we can actually query ourselves: infostealer logs.
    stealer = await _check_hudsonrock(email)
    result["stealer"] = stealer
    if stealer.get("found"):
        _apply_stealer(result, stealer)
    return result


async def _check_hudsonrock(email: str) -> Dict[str, Any]:
    """Free infostealer-log self-check (Hudson Rock Cavalier). Server-side only."""
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            resp = await client.get(HUDSONROCK_URL, params={"email": email},
                                    headers={"User-Agent": USER_AGENT})
        resp.raise_for_status()
        d = resp.json()
    except (httpx.HTTPError, ValueError):
        return {"found": False, "ok": False, "note": "Stealer-log check unavailable."}
    count = int(d.get("total_user_services", 0) or 0) + int(d.get("total_corporate_services", 0) or 0)
    return {
        "found": count > 0,
        "ok": True,
        "user_services": int(d.get("total_user_services", 0) or 0),
        "corporate_services": int(d.get("total_corporate_services", 0) or 0),
        "note": "This address appears in infostealer logs — a device that used it may be infected."
                if count > 0 else "Not found in infostealer logs.",
    }


def _apply_stealer(result: Dict[str, Any], stealer: Dict[str, Any]) -> None:
    """Infostealer exposure is severe (full credential capture): escalate."""
    result["status"] = "pwned"
    extra = f" Also found in infostealer logs ({stealer['user_services']} services) — treat as a possibly compromised device."
    result["note"] = (result.get("note", "") + extra).strip()
    risk = result.get("risk") or risk_level([])
    risk["score"] = max(risk.get("score", 0), 8)
    if risk.get("level") not in ("High", "Critical"):
        risk["level"] = "High"
    risk.setdefault("reasons", []).append(
        "Infostealer exposure: credentials were likely captured from an infected device. Run anti-malware and reset passwords."
    )
    result["risk"] = risk


async def _check_xposedornot(email: str) -> Dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(
                f"{XON_BASE}/breach-analytics",
                params={"email": email},
                headers={"User-Agent": USER_AGENT},
            )
        if resp.status_code == 404:
            return {"ok": True, "status": "clean", "breaches": [], "risk": risk_level([]),
                    "note": "Good news: this address was not found in any known breach."}
        resp.raise_for_status()
        data = resp.json()
    except httpx.HTTPError as e:
        return {"ok": False, "status": "error", "note": f"Breach lookup failed: {e}", "breaches": []}

    details = ((data or {}).get("ExposedBreaches") or {}).get("breaches_details") or []
    if not details:
        return {"ok": True, "status": "clean", "breaches": [], "risk": risk_level([]),
                "note": "Good news: this address was not found in any known breach."}

    breaches = []
    for b in details:
        classes = [c.strip() for c in (b.get("xposed_data") or "").split(";") if c.strip()]
        breaches.append({
            "name": b.get("breach"),
            "domain": b.get("domain", ""),
            "breach_date": str(b.get("xposed_date", "")),
            "data_classes": classes,
        })
    risk = risk_level(breaches)
    return {"ok": True, "status": "pwned", "breaches": breaches, "risk": risk, "source": "XposedOrNot",
            "note": f"This address appears in {len(breaches)} known breach(es). Exposure risk: {risk['level']}. See the steps below."}


async def _check_hibp(email: str, key: str):
    """Returns a result dict, or None if HIBP itself errored (so we fall back)."""
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.get(
                f"{HIBP_BASE}/breachedaccount/{quote(email, safe='')}",
                params={"truncateResponse": "false"},
                headers={"hibp-api-key": key, "User-Agent": USER_AGENT},
            )
    except httpx.HTTPError:
        return None
    if resp.status_code == 404:
        return {"ok": True, "status": "clean", "breaches": [], "risk": risk_level([]), "source": "HIBP",
                "note": "Good news: this address was not found in any known breach."}
    if resp.status_code != 200:
        return None
    breaches = [{
        "name": b.get("Title") or b.get("Name"),
        "domain": b.get("Domain", ""),
        "breach_date": b.get("BreachDate", ""),
        "data_classes": b.get("DataClasses", []),
    } for b in resp.json()]
    risk = risk_level(breaches)
    return {"ok": True, "status": "pwned", "breaches": breaches, "risk": risk, "source": "HIBP",
            "note": f"This address appears in {len(breaches)} known breach(es). Exposure risk: {risk['level']}. See the steps below."}


# --- Risk scoring (an honest severity read, not a prediction) -----------------

_SENSITIVE_HIGH = {
    "Passwords", "Bank account numbers", "Credit cards", "Passport numbers",
    "Social security numbers", "Government issued IDs", "Tax records",
    "Security questions and answers", "Partial credit card data",
}
_SENSITIVE_MED = {"Phone numbers", "Physical addresses", "Dates of birth", "Private messages"}


def risk_level(breaches: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not breaches:
        return {"level": "None", "score": 0, "reasons": ["Not found in any known breach."]}

    score = min(len(breaches), 4)  # breadth of exposure
    reasons: List[str] = [f"Appears in {len(breaches)} breach(es)."]
    classes = set()
    for b in breaches:
        classes.update(b.get("data_classes", []))

    high_hits = sorted(classes & _SENSITIVE_HIGH)
    med_hits = sorted(classes & _SENSITIVE_MED)
    if high_hits:
        score += 4
        reasons.append("High-sensitivity data exposed: " + ", ".join(high_hits) + ".")
    if med_hits:
        score += 1
        reasons.append("Contact/personal data exposed: " + ", ".join(med_hits) + ".")

    level = "Low"
    if score >= 8:
        level = "Critical"
    elif score >= 5:
        level = "High"
    elif score >= 3:
        level = "Medium"
    return {"level": level, "score": score, "reasons": reasons}


# --- What to do if your data is leaked (UK-first, with US equivalents) --------

GUIDANCE: Dict[str, Any] = {
    "attribution": "Breach data from Have I Been Pwned (haveibeenpwned.com), CC BY 4.0.",
    "sections": [
        {
            "title": "1. Secure the affected accounts now",
            "steps": [
                "Change the password on every breached account, and anywhere you reused that password.",
                "Turn on two-factor authentication (2FA), ideally an authenticator app or passkey, not SMS.",
                "Use a password manager so every account has a unique password.",
                "Sign out all sessions / revoke devices where the service allows it.",
            ],
        },
        {
            "title": "2. Watch for follow-on scams",
            "steps": [
                "Expect targeted phishing that quotes real details from the leak. Do not click links in unexpected messages.",
                "Verify any 'security' contact by going to the official site yourself, not via the message.",
            ],
        },
        {
            "title": "3. If financial or identity data leaked (bank, passport, ID)",
            "steps": [
                "UK: report to Action Fraud at actionfraud.police.uk or 0300 123 2040.",
                "UK: consider CIFAS Protective Registration to flag your identity against fraud.",
                "UK passport leaked: contact HM Passport Office about a potentially compromised document.",
                "Check your credit file (Experian, Equifax, TransUnion) for accounts you did not open.",
                "US equivalent: report and get a recovery plan at identitytheft.gov, and place a free credit freeze with all three bureaus.",
            ],
        },
        {
            "title": "4. Hold the organisation to account / file a complaint",
            "steps": [
                "UK: you can report a company that mishandled your data to the ICO at ico.org.uk/make-a-complaint.",
                "UK/EU (GDPR): you can ask the organisation what they hold (access request) and request erasure.",
                "Ask the organisation directly what was exposed and what they are doing about it.",
            ],
        },
        {
            "title": "5. If this is harassment, doxxing or a hate crime",
            "steps": [
                "Emergency or immediate danger: call 999 (UK) / 911 (US).",
                "Non-emergency UK: call 101 or report a hate crime via report-it.org.uk (True Vision).",
                "Keep evidence: screenshots, URLs, dates, and who you reported it to.",
                "US: report hate crimes to the FBI at tips.fbi.gov or civilrights.justice.gov.",
            ],
        },
    ],
}
