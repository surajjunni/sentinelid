# SentinelID — Privacy Policy

_Last updated: 2026-12-12_

SentinelID (the browser extension and the web dashboard) helps you check whether
**your own** email address appears in known data breaches and infostealer logs,
and what to do about it. This policy explains exactly what data is handled.

## The short version
- SentinelID is **self-check only**. You check identifiers you control. It does
  **not** let anyone look up another person's data.
- We do **not** run our own servers that collect your data for the extension.
  The extension talks directly to third-party breach-checking services.
- We do **not** sell, share for advertising, or profile your data.
- We never store or display the actual leaked data (passwords, etc.), only the
  **name** of a breach and the **categories** of data it exposed.

## What data is processed, and where it goes
When you enter an email address and press **Check exposure**, that email address
is sent, over HTTPS, to the breach-checking providers so they can tell you if it
appears in their datasets:

- **XposedOrNot** — <https://xposedornot.com> ([their privacy policy](https://xposedornot.com/privacy_policy))
- **Hudson Rock (Cavalier)** — <https://www.hudsonrock.com> ([their site](https://www.hudsonrock.com))

These providers receive the email address you choose to check. SentinelID does
not add your name, browsing history, or any other personal data to those
requests. SentinelID has no backend of its own in the extension; nothing is sent
to a SentinelID-operated server.

If you self-host the optional web dashboard and set an `HIBP_API_KEY`, the
dashboard will also query **Have I Been Pwned** (<https://haveibeenpwned.com>)
server-side.

## What is stored, and where
- **Watchlist:** if you choose "Monitor this email", the address and its last
  known breach/exposure counts are stored **only in your browser's local storage
  on this device** (`chrome.storage.local`). It is never uploaded anywhere. You
  can remove any entry at any time, which deletes it from local storage.
- **No analytics, no tracking, no cookies** are used by SentinelID.

## Background monitoring
If you add an address to your watchlist, the extension periodically re-checks it
with the same third-party providers (above) and shows a local browser
notification if new exposure appears. This runs on your device; no monitoring
data is sent to any SentinelID server.

## Permissions and why they are needed
- `storage` — save your on-device watchlist and preferences.
- `alarms` — schedule periodic re-checks of your watchlist.
- `notifications` — alert you locally when new exposure is found.
- Host access to `api.xposedornot.com` and `cavalier.hudsonrock.com` — to perform
  the breach and infostealer checks you request.

The extension requests **no access to your browsing**, page content, tabs, or any
website other than the two breach-check APIs.

## Your choices
- You decide which addresses to check and monitor.
- Remove watchlist entries at any time from the popup.
- Uninstalling the extension deletes all locally stored data.

## Contact
Questions: open an issue at <https://github.com/surajjunni/sentinelid/issues>.
