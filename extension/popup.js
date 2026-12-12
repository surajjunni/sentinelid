// SentinelID popup — self-check only. Uses shared logic from check.js and
// stores the watchlist in chrome.storage.local (this device only).

const DASHBOARD_URL = "http://localhost:8000"; // change to your hosted web app

const $ = (id) => document.getElementById(id);
const esc = (s) => (s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const hasChrome = typeof chrome !== "undefined" && chrome.storage && chrome.storage.local;

let lastEmail = "";

async function check() {
  const email = $("email").value.trim().toLowerCase();
  if (!$("consent").checked) return render(`<div class="verdict info">Please confirm this is your own email.</div>`);
  if (!SentinelCheck.EMAIL_RE.test(email)) return render(`<div class="verdict info">Enter a valid email address.</div>`);
  $("checkBtn").disabled = true;
  render(`<div class="verdict info">Checking trusted databases…</div>`);

  const res = await SentinelCheck.runCheck(email);
  $("checkBtn").disabled = false;
  if (!res.ok) return render(`<div class="verdict info">Lookup failed. Try again shortly.</div>`);

  lastEmail = email;
  const { breaches, stealer: st, risk, breachError } = res;
  const stealerFound = st.ok && st.found;
  const notice = breachError
    ? `<div class="verdict info" style="margin-bottom:10px">⚠️ Breach database didn't respond — results may be incomplete.</div>` : "";

  if (breachError && breaches.length === 0 && !stealerFound) {
    render(notice + `<div class="verdict info">Couldn't complete the check. Try again shortly.</div>` + watchBtn(email));
  } else if (!breachError && breaches.length === 0 && !stealerFound) {
    render(`<div class="verdict clean">✅ Not found in any known breach${st.ok ? " or infostealer log" : ""}.</div>`
      + `<p class="hint">Good news. Monitor it so you're told if that changes.</p>` + watchBtn(email));
  } else {
    const pct = Math.min(100, risk.score * 11);
    const header = breaches.length
      ? `<div class="verdict pwned">⚠️ Found in ${breaches.length} known breach(es).</div>` : "";
    const stealerLine = stealerFound
      ? `<div class="verdict pwned" style="margin-top:10px">🦠 In infostealer logs (${st.services} services) — a device may be infected. Run anti-malware + reset passwords.</div>` : "";
    render(notice + `
      ${header}
      ${stealerLine}
      <div class="meter"><span style="width:${pct}%"></span></div>
      <div class="rlabel"><span>Exposure risk</span><span class="rlevel ${risk.level}">${risk.level}</span></div>
      ${triageSummary(breaches)}
      <div class="blist">${breaches.slice(0, 40).map(breachRow).join("")}</div>
      <p class="hint">Change exposed passwords, enable 2FA, see the dashboard for full steps.</p>` + watchBtn(email));
  }
  wireWatchBtn();
}

function triageSummary(breaches) {
  let active = 0, defunct = 0, aggregated = 0, pwLive = 0;
  breaches.forEach((b) => {
    const c = SentinelCheck.classifyBreach(b);
    if (c.kind === "active") { active++; if (c.hasPw) pwLive++; }
    else if (c.kind === "defunct") defunct++; else aggregated++;
  });
  const parts = [];
  if (active) parts.push(`<span class="tp act"><b>${active}</b> to fix${pwLive ? ` · ${pwLive} pw` : ""}</span>`);
  if (defunct) parts.push(`<span class="tp def"><b>${defunct}</b> shut down</span>`);
  if (aggregated) parts.push(`<span class="tp agg"><b>${aggregated}</b> list${aggregated > 1 ? "s" : ""}</span>`);
  return `<div class="triage">${parts.join("")}</div>`;
}

function breachRow(b) {
  const c = SentinelCheck.classifyBreach(b);
  const label = c.kind === "active" ? "Active" : c.kind === "defunct" ? "Shut down" : "List";
  let action;
  if (c.kind === "aggregated") action = "Not a site — rotate any reused password.";
  else if (c.kind === "defunct") action = "Shut down — change the password only where you reused it.";
  else if (c.hasPw) action = `🔑 Password leaked — <a href="https://${esc(c.domain)}" target="_blank" rel="noopener">change it on ${esc(c.domain)}</a> + reuses.`;
  else action = "No password here — lower risk.";
  return `<div class="brow">
    <div class="brow-head"><span class="bn">${esc(b.name)}</span><span class="bstatus ${c.kind}">${label}</span></div>
    <div class="bc">${esc((b.data_classes || []).slice(0, 5).join(", ") || "unknown")}</div>
    <div class="baction ${c.kind}">${action}</div>
  </div>`;
}

function watchBtn(email) {
  if (!hasChrome) return "";
  return `<button id="watchBtn" class="secondary" data-email="${esc(email)}">🔔 Monitor this email on this device</button>`;
}
function wireWatchBtn() {
  const b = $("watchBtn");
  if (b) b.addEventListener("click", () => addWatch(b.dataset.email));
}

function render(html) { $("result").innerHTML = html; }

// ---------------- Watchlist (chrome.storage.local) ----------------
async function getWatch() {
  if (!hasChrome) return {};
  const { watchlist } = await chrome.storage.local.get("watchlist");
  return watchlist || {};
}
async function addWatch(email) {
  if (!hasChrome) return;
  const w = await getWatch();
  w[email] = w[email] || { breachCount: 0, stealerFound: false, lastChecked: 0 };
  await chrome.storage.local.set({ watchlist: w });
  try { chrome.runtime.sendMessage({ type: "recheckNow" }); } catch (e) {}
  renderWatch();
}
async function removeWatch(email) {
  if (!hasChrome) return;
  const w = await getWatch();
  delete w[email];
  await chrome.storage.local.set({ watchlist: w });
  renderWatch();
}
async function renderWatch() {
  if (!hasChrome) { $("watchSection").style.display = "none"; return; }
  const w = await getWatch();
  const emails = Object.keys(w);
  if (!emails.length) { $("watchSection").style.display = "none"; return; }
  $("watchSection").style.display = "block";
  $("watchList").innerHTML = emails.map((e) => {
    const x = w[e];
    const lvl = x.riskLevel || (x.breachCount ? "exposed" : "clean");
    return `<div class="wrow">
      <span class="we">${esc(mask(e))}</span>
      <span class="ws ${esc(lvl)}">${x.breachCount ? x.breachCount + " breach(es)" : "clean"}${x.stealerFound ? " · stealer" : ""}</span>
      <button class="wx" data-email="${esc(e)}">✕</button></div>`;
  }).join("");
  document.querySelectorAll(".wx").forEach((btn) =>
    btn.addEventListener("click", () => removeWatch(btn.dataset.email)));
}
function mask(email) {
  const [u, d] = email.split("@");
  if (!d) return email;
  const head = u.length <= 2 ? u[0] : u.slice(0, 2);
  return `${head}${"•".repeat(Math.max(1, u.length - 2))}@${d}`;
}

$("checkBtn").addEventListener("click", check);
$("email").addEventListener("keydown", (e) => { if (e.key === "Enter") check(); });
$("dash").href = DASHBOARD_URL;
renderWatch();
