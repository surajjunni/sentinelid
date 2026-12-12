// Shared breach-check logic, usable from both the popup (window) and the
// background service worker (worker). Attaches to `self` so both scopes see it.
// Self-check only; calls free keyless APIs directly (host_permissions bypass CORS).
(function (root) {
  const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

  const HOT = new Set([
    "Passwords", "Bank account numbers", "Credit cards", "Passport numbers",
    "Social security numbers", "Government issued IDs", "Partial credit card data",
    "Security questions and answers", "Tax records",
  ]);
  const MED = new Set(["Phone numbers", "Physical addresses", "Dates of birth", "Private messages"]);

  function riskOf(breaches, stealerFound) {
    if (!breaches.length && !stealerFound) return { level: "None", score: 0 };
    let score = Math.min(breaches.length, 4);
    const cats = new Set();
    breaches.forEach((b) => (b.data_classes || []).forEach((c) => cats.add(c)));
    if ([...cats].some((c) => HOT.has(c))) score += 4;
    if ([...cats].some((c) => MED.has(c))) score += 1;
    if (stealerFound) score = Math.max(score, 8);
    let level = "Low";
    if (score >= 8) level = "Critical";
    else if (score >= 5) level = "High";
    else if (score >= 3) level = "Medium";
    return { level, score };
  }

  async function xposed(email) {
    try {
      const r = await fetch(`https://api.xposedornot.com/v1/breach-analytics?email=${encodeURIComponent(email)}`);
      if (r.status === 404) return [];
      const d = await r.json();
      const det = ((d || {}).ExposedBreaches || {}).breaches_details || [];
      return det.map((b) => ({
        name: b.breach, domain: b.domain || "", date: String(b.xposed_date || ""),
        data_classes: (b.xposed_data || "").split(";").map((s) => s.trim()).filter(Boolean),
      }));
    } catch (e) { return null; }
  }

  async function stealer(email) {
    try {
      const r = await fetch(`https://cavalier.hudsonrock.com/api/json/v2/osint-tools/search-by-email?email=${encodeURIComponent(email)}`);
      if (!r.ok) return { ok: false };
      const d = await r.json();
      const n = (d.total_user_services || 0) + (d.total_corporate_services || 0);
      return { ok: true, found: n > 0, services: d.total_user_services || 0 };
    } catch (e) { return { ok: false }; }
  }

  // One combined self-check with partial-result handling: succeeds if at least
  // one provider responds. `breachError` flags that the breach DB didn't answer.
  // Returns { ok, breaches, breachError, stealer, risk } or { ok:false }.
  async function runCheck(email) {
    const [breaches, st] = await Promise.all([xposed(email), stealer(email)]);
    const breachOk = breaches !== null;
    const stealerOk = !!(st && st.ok);
    if (!breachOk && !stealerOk) return { ok: false }; // both providers failed
    const b = breachOk ? breaches : [];
    return {
      ok: true,
      breaches: b,
      breachError: !breachOk,
      stealer: st,
      risk: riskOf(b, stealerOk && st.found),
    };
  }

  // --- Risk triage: classify each breach as active / defunct / aggregated ---
  const DEFUNCT = new Set([
    "dubsmash.com", "dunzo.com", "plus.google.com", "google+",
    "friendster.com", "orkut.com", "vine.co", "path.com", "grooveshark.com",
    "musical.ly", "edmodo.com", "ticketfly.com", "kooapp.com", "koo.com",
    "groups.yahoo.com", "stumbleupon.com", "klout.com",
  ]);
  const DEFUNCT_NAME = /dubsmash|dunzo|friendster|orkut|grooveshark|musical\.?ly|edmodo|ticketfly|stumbleupon|\bklout\b|google\+/i;
  const COMBO = /combo|cit0day|collection\s*#|unique email|stealer|antipublic|exploit\.?in|compilation|naz\.?api|\blist\b|\bdump\b/i;

  function classifyBreach(b) {
    const name = (b.name || "").toLowerCase();
    const domain = (b.domain || "").toLowerCase();
    const hasPw = (b.data_classes || []).some((c) => /password/i.test(c));
    const hexish = /^[0-9a-f]{16,}$/.test(name.replace(/[^0-9a-f]/g, "")) && name.replace(/[^0-9a-f]/g, "").length >= 16;
    let kind;
    if (!domain || hexish || COMBO.test(name)) kind = "aggregated";
    else if (DEFUNCT.has(domain) || DEFUNCT_NAME.test(name)) kind = "defunct";
    else kind = "active";
    return { kind, hasPw, domain };
  }

  root.SentinelCheck = { EMAIL_RE, riskOf, xposed, stealer, runCheck, classifyBreach };
})(self);
