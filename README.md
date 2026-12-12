# SentinelID

**Know your exposure. Take action.**

A free, privacy-first tool that helps ordinary people answer three questions:

1. **Were my details caught in a leak?** — check an email address *you own* against trusted free breach databases.
2. **How serious is it?** — an exposure risk level based on how many breaches, how recent, and whether sensitive data (passwords, passport, financial) was involved.
3. **What do I do now?** — concrete steps and the official places to report, by situation.

It comes in two parts: a **web dashboard** and a **Chrome/Firefox extension** for one-click checks from your toolbar.

## Deliberate boundary (why this is safe to use)
SentinelID only ever checks identifiers **you control**. It does **not** let anyone look up a third party's leaked details, and it never shows the leaked data itself, only *which* breach and *which categories* were exposed. We query authorized providers and **never host leaked data**. This is the line that keeps a safety tool from becoming a doxxing tool.

## Data sources (free-first)
| Source | Role | Access |
|---|---|---|
| **XposedOrNot** | Email breach + stealer-log self-check | Free, keyless |
| **Hudson Rock** | Infostealer-log self-check | Free, keyless |
| **Have I Been Pwned** | Authoritative check + breach catalog | Catalog free; account check needs paid key |
| Mozilla Monitor / Cybernews / HPI | Second-opinion self-checks (email you a report) | Linked, no open API |

Keyless sources work out of the box. HIBP account check activates if `HIBP_API_KEY` is set.

## Run the web app
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.api:app --reload --port 8000
```
Open <http://localhost:8000>.

Optional:
```bash
export HIBP_API_KEY=xxx   # enables HIBP as an authoritative source
```

## Load the extension
1. Chrome → `chrome://extensions` → enable **Developer mode**.
2. **Load unpacked** → select the `extension/` folder.
3. Pin SentinelID and click it to self-check from any page.

The extension calls the free APIs directly (no backend needed). Set `DASHBOARD_URL` in `extension/popup.js` to your hosted web app for the "Open full dashboard" link.

## Project layout
```
backend/
  api.py          FastAPI app + endpoints
  safety.py       breach self-check (XposedOrNot + Hudson Rock + optional HIBP), risk, guidance
  analysis/       incident clustering + sentiment (legacy, unused by current UI)
  sources/        incident connectors (legacy)
frontend/         web dashboard (vanilla JS, 3 tabs)
extension/        Manifest V3 browser extension
```

## Status
Working: free self-check (breaches + infostealer), risk scoring, recent-breach catalog, response guidance, passport self-assessment, the web dashboard and the extension popup.
Roadmap: built-in hashed-identifier watchlist + background monitoring, jurisdiction-aware report/takedown drafts, evidence-tier/credibility scoring on an incident feed.

## License
MIT
