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
  const { breaches, stealer: st, risk } = res;
  const clean = breaches.length === 0 && !(st.ok && st.found);

  if (clean) {
    render(`<div class="verdict clean">✅ Not found in any known breach${st.ok ? " or infostealer log" : ""}.</div>`
      + `<p class="hint">Good news. Monitor it so you're told if that changes.</p>` + watchBtn(email));
  } else {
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
      <p class="hint">Change exposed passwords, enable 2FA, see the dashboard for full steps.</p>` + watchBtn(email));
  }
  wireWatchBtn();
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
