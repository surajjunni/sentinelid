// SentinelID background service worker: device-local monitoring.
// Periodically re-checks the user's own watched emails and notifies on NEW
// breach/infostealer exposure. The watchlist lives in chrome.storage.local on
// this device only; nothing is sent to any SentinelID server.
importScripts("check.js");

const ALARM = "sentinel-recheck";
const PERIOD_MIN = 720; // 12h

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create(ALARM, { periodInMinutes: PERIOD_MIN, delayInMinutes: 1 });
});
chrome.runtime.onStartup.addListener(() => {
  chrome.alarms.create(ALARM, { periodInMinutes: PERIOD_MIN });
});

chrome.alarms.onAlarm.addListener((a) => {
  if (a.name === ALARM) recheckAll();
});

// Popup can ask us to re-check immediately after adding an email.
chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg && msg.type === "recheckNow") {
    recheckAll().then(() => sendResponse({ done: true }));
    return true; // async response
  }
});

async function getWatch() {
  const { watchlist } = await chrome.storage.local.get("watchlist");
  return watchlist || {};
}

async function recheckAll() {
  const watch = await getWatch();
  const emails = Object.keys(watch);
  if (!emails.length) return;

  for (const email of emails) {
    const res = await SentinelCheck.runCheck(email);
    if (!res.ok) continue;
    const count = res.breaches.length;
    const stealerFound = res.stealer.ok && res.stealer.found;
    const prev = watch[email] || {};
    const prevCount = prev.breachCount || 0;

    const newBreaches = count - prevCount;
    const newlyStealer = stealerFound && !prev.stealerFound;

    if (newBreaches > 0 || newlyStealer) {
      notify(email, newBreaches, newlyStealer, res.risk.level);
    }
    watch[email] = {
      breachCount: count,
      stealerFound,
      riskLevel: res.risk.level,
      lastChecked: Date.now(),
    };
  }
  await chrome.storage.local.set({ watchlist: watch });
}

function notify(email, newBreaches, newlyStealer, level) {
  const bits = [];
  if (newBreaches > 0) bits.push(`${newBreaches} new breach${newBreaches > 1 ? "es" : ""}`);
  if (newlyStealer) bits.push("infostealer exposure");
  chrome.notifications.create(`sid-${email}-${Date.now()}`, {
    type: "basic",
    iconUrl: "icons/icon128.png",
    title: `SentinelID: new exposure (${level})`,
    message: `${mask(email)}: ${bits.join(" + ")}. Open SentinelID to see what to do.`,
    priority: 2,
  });
}

function mask(email) {
  const [u, d] = email.split("@");
  if (!d) return email;
  const head = u.length <= 2 ? u[0] : u.slice(0, 2);
  return `${head}${"•".repeat(Math.max(1, u.length - 2))}@${d}`;
}
