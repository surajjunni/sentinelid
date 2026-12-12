# Chrome Web Store — listing & submission notes

Copy-paste material for the Developer Dashboard, plus an honest status of the
pre-release checklist.

## Listing

**Name:** SentinelID — Personal Data Breach & Privacy Check

**Single-purpose description (required):**
> Let a user check whether their own email address appears in known data breaches
> and infostealer logs, and show them what to do about it.

**Short description (132 chars max):**
> Check your own email for known data breaches and infostealer exposure, see the risk, and get clear steps to protect yourself.

**Detailed description:**
> SentinelID helps you understand your digital exposure and take meaningful steps
> to protect your identity.
>
> • Check your own email for known data breaches.
> • Identify potential infostealer (stealer-log) exposure.
> • See an exposure risk level based on what was leaked.
> • Triage results: which sites are still active (change your password),
>   which have shut down (no action there), and which are aggregated credential
>   lists (rotate reused passwords).
> • Optionally monitor your own addresses on-device and get alerts.
>
> SentinelID is self-check only: it checks identifiers you control and cannot look
> up other people. It queries external breach-intelligence providers and does not
> host stolen datasets or display raw leaked credentials.
>
> Know your exposure. Take action.

**Category:** Productivity (or Tools)

**Privacy policy URL:** https://github.com/surajjunni/sentinelid/blob/main/PRIVACY.md
_(For a cleaner URL, enable GitHub Pages and use the hosted PRIVACY page.)_

## Permission justifications (Dashboard → Privacy practices)
- **storage** — store the user's on-device watchlist and preferences.
- **alarms** — schedule periodic re-checks of watched addresses.
- **notifications** — alert the user locally when new exposure is found.
- **host permission `api.xposedornot.com`** — perform the user's breach check.
- **host permission `cavalier.hudsonrock.com`** — perform the user's infostealer check.
- **Remote code:** none. All code ships in the package.

## Data use disclosures (answer truthfully in the Dashboard)
- Collects **Personally identifiable information**: yes — the email address the
  user enters, transmitted to the breach-check providers to perform the check.
- Sold to third parties: **No**.
- Used/transferred for purposes unrelated to core function: **No**.
- Used for creditworthiness / lending: **No**.
- Data is transmitted over HTTPS: **Yes**.

## Pre-release checklist status
- [x] Manifest V3 compliance
- [x] Minimum required permissions (no tabs/scripting/host-wide access)
- [x] HTTPS for all API communications
- [x] No remotely hosted executable code
- [x] No exposed API keys or sensitive logs (extension uses keyless APIs)
- [x] Provider failure and partial-result handling (`runCheck` returns partial
      results and flags `breachError`)
- [x] Public privacy policy (PRIVACY.md) + third-party API disclosure
- [x] Single-purpose description
- [x] Accurate personal-data collection disclosures (above)
- [ ] **Enforced email ownership verification** — NOT in v1. True verification
      (emailing a confirmation code) requires a backend. v1 uses an explicit
      "this is my own email" consent gate, which matches how HIBP/XposedOrNot
      single-checks work. Plan for v2 with a lightweight backend.
- [ ] **Screenshots & store tile images** — must be captured from the running
      extension (1280×800 or 640×400 screenshots; 440×280 small tile).

## Packaging
Zip the **contents** of the `extension/` folder (manifest.json at the zip root):
```bash
cd extension && zip -r ../sentinelid-extension.zip . -x '*.DS_Store' 'STORE_LISTING.md'
```
Upload `sentinelid-extension.zip` in the Developer Dashboard.
