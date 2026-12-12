// SentinelID popup — self-check only. Calls free APIs directly (host_permissions
// in the manifest let the extension bypass CORS). No backend required.

const DASHBOARD_URL = "http://localhost:8000"; // change to your hosted web app

const $ = (id) => document.getElementById(id);
const esc = (s) => (s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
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
  if (score >= 8) level = "Critical"; else if (score >= 5) level = "High"; else if (score >= 3) level = "Medium";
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

async function check() {
  const email = $("email").value.trim().toLowerCase();
  if (!$("consent").checked) return render(`<div class="verdict info">Please confirm this is your own email.</div>`);
  if (!EMAIL_RE.test(email)) return render(`<div class="verdict info">Enter a valid email address.</div>`);
  $("checkBtn").disabled = true;
  render(`<div class="verdict info">Checking trusted databases…</div>`);

  const [breaches, st] = await Promise.all([xposed(email), stealer(email)]);
  $("checkBtn").disabled = false;

  if (breaches === null) return render(`<div class="verdict info">Lookup failed. Try again shortly.</div>`);

  const clean = breaches.length === 0 && !(st.ok && st.found);
  if (clean) {
    return render(`<div class="verdict clean">✅ Not found in any known breach${st.ok ? " or infostealer log" : ""}.</div>`
      + `<p class="hint">Good news. Set up ongoing alerts via Mozilla Monitor, and keep unique passwords + 2FA.</p>`);
  }

  const risk = riskOf(breaches, st.ok && st.found);
  const pct = Math.min(100, risk.score * 11);
  const stealerLine = st.ok && st.found
    ? `<div class="verdict pwned" style="margin-top:10px">🦠 In infostealer logs (${st.services} services) — a device may be infected. Run anti-malware + reset passwords.</div>` : "";
  const rows = breaches.slice(0, 30).map((b) => `
    <div class="brow"><span class="bn">${esc(b.name)}</span>${b.date ? ` <span class="bc">· ${esc(b.date)}</span>` : ""}
      <div class="bc">${esc((b.data_classes || []).join(", ") || "unknown")}</div></div>`).join("");

  render(`
    <div class="verdict pwned">⚠️ Found in ${breaches.length} known breach(es).</div>
    ${stealerLine}
    <div class="meter"><span style="width:${pct}%"></span></div>
    <div class="rlabel"><span>Exposure risk</span><span class="rlevel ${risk.level}">${risk.level}</span></div>
    <div class="blist">${rows}</div>
    <p class="hint">Change exposed passwords, enable 2FA, and see the dashboard for full next steps. We never show the leaked data itself.</p>`);
}

function render(html) { $("result").innerHTML = html; }

$("checkBtn").addEventListener("click", check);
$("email").addEventListener("keydown", (e) => { if (e.key === "Enter") check(); });
$("dash").href = DASHBOARD_URL;
