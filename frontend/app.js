const $ = (id) => document.getElementById(id);
const esc = (s) => (s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

const HOT_CATEGORIES = new Set([
  "Passwords", "Bank account numbers", "Credit cards", "Passport numbers",
  "Social security numbers", "Government issued IDs", "Partial credit card data",
  "Security questions and answers", "Tax records",
]);

// ---------------- Tabs ----------------
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    $("panel-" + btn.dataset.tab).classList.add("active");
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
});

// Deep-link support: #monitor / #respond / #exposure (e.g. from the extension).
function activateTabFromHash() {
  const name = (location.hash || "").replace("#", "");
  if (!name) return;
  const btn = document.querySelector(`.tab-btn[data-tab="${name}"]`);
  if (btn) btn.click();
}
activateTabFromHash();
window.addEventListener("hashchange", activateTabFromHash);

// ---------------- Exposure self-check ----------------
function renderGuidanceBlocks(g) {
  if (!g) return "";
  const secs = g.sections.map((s) =>
    `<h4>${esc(s.title)}</h4><ul>${s.steps.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`
  ).join("");
  return secs + `<div class="attrib">${esc(g.attribution || "")}</div>`;
}

function catChip(c) {
  const hot = HOT_CATEGORIES.has(c);
  return `<span class="cat ${hot ? "hot" : ""}">${esc(c)}</span>`;
}

// Best-effort: breached services known to have shut down (so "change password
// there" is pointless). Curated and conservative — add more as you confirm them.
const DEFUNCT = new Set([
  "dubsmash.com", "dunzo.com",
  "plus.google.com", "google+",          // Google+ (closed 2019)
  "friendster.com", "orkut.com",         // early social networks
  "vine.co", "path.com",                 // Vine (2017), Path (2018)
  "grooveshark.com",                     // music (2015)
  "musical.ly",                          // merged into TikTok (2018)
  "edmodo.com",                          // edtech (closed 2022)
  "ticketfly.com",                       // ticketing (shut after 2018 breach)
  "kooapp.com", "koo.com",               // Koo, Indian microblog (closed 2024)
  "groups.yahoo.com",                    // Yahoo Groups (2020)
  "iheart.com/vine", "stumbleupon.com",  // StumbleUpon (2018)
  "klout.com",                           // Klout (2018)
]);
// Match by breach name too, but only distinctive tokens (avoid false hits like
// "path" inside other words).
const DEFUNCT_NAME = /dubsmash|dunzo|friendster|orkut|grooveshark|musical\.?ly|edmodo|ticketfly|stumbleupon|\bklout\b|google\+/i;
// Aggregated credential dumps / combolists / stealer lists — not real sites.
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

function breachAction(c) {
  if (c.kind === "aggregated")
    return `<div class="baction aggregated">🗂️ Aggregated credential list — not a site you can visit. <strong>Change any password you reused elsewhere.</strong></div>`;
  if (c.kind === "defunct")
    return `<div class="baction defunct">⚫ This service has shut down — nothing to change there. If you reused that password, change it on your live accounts.</div>`;
  if (c.hasPw)
    return `<div class="baction active">🔑 Password exposed. <a href="https://${esc(c.domain)}" target="_blank" rel="noopener">Change your password on ${esc(c.domain)} →</a> and anywhere you reused it.</div>`;
  return `<div class="baction active">No password in this leak — lower risk. <a href="https://${esc(c.domain)}" target="_blank" rel="noopener">Review the account →</a></div>`;
}

function renderBreachChip(b) {
  const c = classifyBreach(b);
  const statusLabel = c.kind === "active" ? "Active site" : c.kind === "defunct" ? "Shut down" : "Aggregated list";
  return `<div class="breach-chip">
    <div class="bchip-head">
      <span class="bname">${esc(b.name)}</span>
      <span class="bstatus ${c.kind}">${statusLabel}</span>
    </div>
    <span class="muted sm">${b.breach_date ? esc(b.breach_date) : ""}${b.domain ? " · " + esc(b.domain) : ""}</span>
    <div class="cats">${(b.data_classes || []).map(catChip).join("") || '<span class="cat">unknown</span>'}</div>
    ${breachAction(c)}
  </div>`;
}

function triage(breaches) {
  let active = 0, defunct = 0, aggregated = 0, pwLive = 0;
  breaches.forEach((b) => {
    const c = classifyBreach(b);
    if (c.kind === "active") { active++; if (c.hasPw) pwLive++; }
    else if (c.kind === "defunct") defunct++;
    else aggregated++;
  });
  const parts = [];
  if (active) parts.push(`<span class="t-act"><strong>${active}</strong> active site${active > 1 ? "s" : ""} to fix${pwLive ? ` (${pwLive} leaked a password)` : ""}</span>`);
  if (defunct) parts.push(`<span class="t-def"><strong>${defunct}</strong> shut down — no action there</span>`);
  if (aggregated) parts.push(`<span class="t-agg"><strong>${aggregated}</strong> aggregated list${aggregated > 1 ? "s" : ""} — rotate reused passwords</span>`);
  return `<div class="triage">${parts.join("")}</div>`;
}

async function checkEmail() {
  const email = $("email").value.trim();
  if (!$("consent").checked) { flash("Please confirm this is your own email address."); return; }
  if (!email) { flash("Enter an email address."); return; }
  $("checkBtn").disabled = true;
  $("checkResult").innerHTML = `<div class="verdict info"><span class="vicon">⏳</span> Checking trusted breach databases…</div>`;
  try {
    const d = await (await fetch(`/api/breachcheck?email=${encodeURIComponent(email)}`)).json();
    $("checkResult").innerHTML = renderCheck(d);
  } catch (e) {
    $("checkResult").innerHTML = `<div class="verdict info">Check failed: ${esc(String(e))}</div>`;
  } finally {
    $("checkBtn").disabled = false;
  }
}

function stealerBlock(d) {
  const s = d.stealer;
  if (!s || !s.ok) return "";
  if (s.found)
    return `<div class="verdict pwned" style="margin-top:12px"><span class="vicon">🦠</span> Infostealer logs: found on ${s.user_services} service(s) — a device that used this address may be infected. Run anti-malware and reset passwords.</div>`;
  return `<div class="verdict clean" style="margin-top:12px"><span class="vicon">🛡️</span> Infostealer logs: not found (Hudson Rock).</div>`;
}

function renderCheck(d) {
  if (d.status === "invalid") return `<div class="verdict info">⚠️ ${esc(d.note)}</div>`;
  if (d.status === "clean")
    return `<div class="verdict clean"><span class="vicon">✅</span> ${esc(d.note)}</div>` + stealerBlock(d);
  if (d.status !== "pwned") return `<div class="verdict info">${esc(d.note)}</div>`;

  const r = d.risk || {};
  const pct = Math.min(100, (r.score || 0) * 11);
  const allBreaches = d.breaches || [];
  const triageHtml = triage(allBreaches);
  const breaches = allBreaches.slice(0, 25).map(renderBreachChip).join("");
  const more = allBreaches.length > 25 ? `<p class="muted sm">…and ${allBreaches.length - 25} more.</p>` : "";

  return `
    <div class="verdict pwned"><span class="vicon">⚠️</span> ${esc(d.note)}</div>
    ${stealerBlock(d)}
    <div class="risk">
      <div class="risk-head"><span class="muted">Exposure risk</span>
        <span class="risk-level ${esc(r.level || "")}">${esc(r.level || "?")}</span></div>
      <div class="meter"><span style="width:${pct}%"></span></div>
      <ul class="risk-reasons">${(r.reasons || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
    </div>
    <div class="steps-title">What actually needs action</div>
    ${triageHtml}
    <div class="breach-chips">${breaches}</div>${more}
    <div class="steps-title">What to do now</div>
    <div class="guidance">${renderGuidanceBlocks(d.guidance)}</div>
    <p class="attrib">Source: ${esc(d.source || "authorized provider")} · we never show the leaked data itself.</p>`;
}

function flash(msg) {
  $("checkResult").innerHTML = `<div class="verdict info">${esc(msg)}</div>`;
}

// ---------------- Second-opinion link-outs ----------------
// We already query XposedOrNot + Hudson Rock for you in the check above.
// These three can't be queried programmatically (Mozilla/HPI email the result
// to the address owner by design; Cybernews is a web form), so they're links.
const LINKOUTS = [
  { name: "Mozilla Monitor", desc: "Free ongoing alerts (emails you) — up to ~20 addresses", url: "https://monitor.mozilla.org" },
  { name: "Cybernews checker", desc: "Also checks phone numbers", url: "https://cybernews.com/personal-data-leak-check/" },
  { name: "HPI Identity Leak Checker", desc: "Academic service, emails you a report", url: "https://sec.hpi.de/ilc/" },
];
function renderLinkouts() {
  $("linkouts").innerHTML = LINKOUTS.map((l) => `
    <a class="linkout" href="${l.url}" target="_blank" rel="noopener">
      <span><span class="lo-name">${esc(l.name)}</span><br><span class="lo-desc">${esc(l.desc)}</span></span>
      <span class="arr">→</span>
    </a>`).join("");
}

// ---------------- Passport self-assessment (client-side) ----------------
const ASSESS_QS = [
  { id: "applied", q: "Applied for a visa/passport or used an online immigration service in the last few years?" },
  { id: "uploaded", q: "Submitted passport, national ID, or travel-document details online?" },
  { id: "phish", q: "Had unexpected calls, emails or texts referencing your travel, visa or passport?" },
  { id: "reuse", q: "Reused that account's password somewhere else?" },
];
function renderAssessQs() {
  $("assessQs").innerHTML = ASSESS_QS.map((i) =>
    `<label><input type="checkbox" data-aid="${i.id}" /> <span>${esc(i.q)}</span></label>`).join("");
}
function runAssessment() {
  const c = {};
  document.querySelectorAll('#assessQs input[data-aid]').forEach((i) => { c[i.dataset.aid] = i.checked; });
  const steps = []; let level = "Low";
  if (c.applied || c.uploaded) {
    level = "Elevated";
    steps.push("Contact the relevant country's immigration/visa authority and ask whether your records were affected.");
    steps.push("Contact your own passport-issuing authority for advice if exposure is confirmed.");
  }
  if (c.phish) { level = "High"; steps.push("Treat those messages as likely phishing using real details. Don't click links; verify directly."); }
  if (c.reuse) { level = "High"; steps.push("Change that reused password everywhere now and turn on 2FA."); }
  if (!steps.length) steps.push("No elevated signals. Still set up Have I Been Pwned / Mozilla Monitor alerts and stay alert to phishing.");
  steps.push("Watch for identity fraud and report anything suspicious (UK: Action Fraud; US: identitytheft.gov).");
  const cls = level === "Low" ? "info" : "pwned";
  $("assessResult").innerHTML =
    `<div class="verdict ${cls}"><span class="vicon">${level === "Low" ? "ℹ️" : "⚠️"}</span> Self-assessed signal: ${level}</div>
     <ul class="steps">${steps.map((s) => `<li>${esc(s)}</li>`).join("")}</ul>
     <p class="attrib">Self-assessment, not confirmation of a leak. Nothing left your device.</p>`;
}

// ---------------- Monitoring: recent breaches ----------------
async function loadRecentBreaches() {
  try {
    const d = await (await fetch("/api/recent-breaches?limit=14")).json();
    if (!d.ok || !d.breaches.length) { $("recentBreaches").textContent = d.note || "None."; return; }
    $("recentBreaches").innerHTML = d.breaches.map((b) => `
      <div class="bf-row">
        <div class="bf-top">
          <span class="bf-name">${esc(b.name)}${b.domain ? ` <span class="muted sm">· ${esc(b.domain)}</span>` : ""}</span>
          <span class="bf-date">added ${esc(b.added)}</span>
        </div>
        <div class="bf-meta">${(b.accounts || 0).toLocaleString()} accounts · ${esc((b.data_classes || []).slice(0, 6).join(", "))}</div>
      </div>`).join("");
  } catch (e) { $("recentBreaches").textContent = "Could not load."; }
}

// ---------------- Respond: guidance ----------------
async function loadGuidance() {
  try {
    const g = await (await fetch("/api/guidance")).json();
    $("guidance").innerHTML = renderGuidanceBlocks(g);
    $("footAttrib").textContent = g.attribution || "";
  } catch (e) { $("guidance").textContent = "Could not load guidance."; }
}

// ---------------- Wire up ----------------
$("checkBtn").addEventListener("click", checkEmail);
$("email").addEventListener("keydown", (e) => { if (e.key === "Enter") checkEmail(); });
$("assessBtn").addEventListener("click", runAssessment);

renderLinkouts();
renderAssessQs();
loadRecentBreaches();
loadGuidance();
