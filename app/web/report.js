// The weekly ranch report (A12): one printable page for the owner, a partner or the vet. Built from the same
// numbers the app shows; opens in a new tab and offers to print (or save as PDF from the print dialog).
import { ALERT_TITLES, LEARNED_HELP, api, when } from "./ui.js";

const esc = (v) => String(v ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

export async function weeklyReport(app) {
  const tab = window.open("", "_blank");  // opened inside the click, before any wait, so it isn't blocked
  if (!tab) throw new Error("Allow pop-ups to open the report");
  tab.document.write("<p style='font-family:sans-serif'>Making the report…</p>");
  try {
    await fillReport(app, tab);
  } catch (error) {
    if (tab.closed) return;
    tab.document.open();
    tab.document.write(`<!doctype html><meta charset="utf-8"><title>Report unavailable</title>
<style>body{font-family:system-ui,sans-serif;max-width:720px;margin:24px auto;padding:0 16px;color:#17211a}h1{font-size:22px}</style>
<h1>Couldn't make the report</h1><p>${esc(error?.message || "Report data could not be loaded.")}</p>
<p>Close this tab and try Weekly report again from the ranch.</p>`);
    tab.document.close();
    throw error;  // the ranch page still gives its normal error notification
  }
}

async function fillReport(app, tab) {
  const [hourly, animals, alerts, health] = await Promise.all([
    api("stats/hourly?hours=168"), api("stats/animals?hours=168"), api("alerts"), api("fleet/health").catch((e) => ({ error: e.message || "error" }))]);
  if (tab.closed) return;
  const st = app.state, now = st.ranch_time, from = now - 7 * 86400;
  const days = [];
  for (let i = 0; i < 7; i++) {
    const a = from + i * 86400, b = a + 86400;
    const hrs = hourly.hours.filter((x) => x.t >= a && x.t < b);
    days.push({ t: a, heard: hrs.some((x) => x.collars), warnings: hrs.reduce((s, x) => s + x.warnings, 0), pulses: hrs.reduce((s, x) => s + x.pulses, 0),
      escapes: hrs.reduce((s, x) => s + x.escapes, 0) });
  }
  const sum = (k) => animals.reduce((s, x) => s + x[k], 0);
  const devices = st.collars.filter((c) => !c.retired);
  const collars = devices.filter((c) => !c.spare);
  const learned = { learned: 0, learned_before: 0, learning: 0, too_few: 0 };
  for (const c of collars) learned[c.learning?.status ?? "too_few"] += 1;
  const raised = alerts.filter((a) => a.t >= from);
  const byType = {};
  for (const a of raised) byType[a.type] = (byType[a.type] ?? 0) + 1;
  const pulsed = animals.filter((a) => a.pulses).sort((a, b) => b.pulses - a.pulses).slice(0, 8);
  const readings = health.collars ?? [];
  const low = readings.filter((c) => (c.batt ?? 100) < 30 || (c.days_left ?? 99) < 14);
  const uncertain = devices.filter((c) => {
    const reading = readings.find((r) => r.id === c.id);
    return !reading || reading.batt == null || reading.last_rx == null || reading.stale_since != null;
  });
  const batterySummary = health.error ? `Couldn't check collar health (${esc(health.error)}).` :
    (low.map((c) => `${esc(c.name)} (${c.batt ?? "?"} %${c.days_left != null ? `, ~${Math.round(c.days_left)} d left` : ""})`).join(", ") ||
      (devices.length ? "No low-battery flags in the received readings." : "No active collars to check.")) +
    (uncertain.length ? ` Battery information missing or stale for ${uncertain.length} ${uncertain.length === 1 ? "collar" : "collars"}.` : "");
  const fence = st.fence?.current;
  const paddocks = (st.paddocks ?? []).map((p) => `${esc(p.name)}: ${p.herd_here ? "herd in" : p.left ?
    `rested ${Math.round((now - p.left) / 86400)} d` : "not grazed yet"}`);
  const row = (cells, tag = "td") => `<tr>${cells.map((c) => `<${tag}>${c}</${tag}>`).join("")}</tr>`;
  const html = `<!doctype html><meta charset="utf-8"><title>Ranch report</title>
<style>body{font-family:system-ui,sans-serif;max-width:720px;margin:24px auto;padding:0 16px;color:#17211a}
h1{font-size:22px;margin:0}h2{font-size:16px;margin:20px 0 6px;border-bottom:1px solid #ccc}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:4px 6px;text-align:left;border-bottom:1px solid #eee}
.muted{color:#5d6a60;font-size:13px}.tiles{display:flex;gap:12px;flex-wrap:wrap}.tiles div{border:1px solid #ddd;border-radius:8px;padding:8px 12px}
.tiles b{display:block;font-size:20px}@media print{button{display:none}}</style>
<button id="print-report">Print or save as PDF</button>
<h1>Ranch report: the week to ${esc(when(now))}</h1>
<div class="muted">Fencecraft · ${collars.length} collared animal${collars.length === 1 ? "" : "s"} · fence ${esc(fence?.name ?? fence?.version ?? "none")}</div>
<h2>The week</h2><div class="tiles"><div><b>${sum("warnings")}</b>warnings</div><div><b>${sum("pulses")}</b>pulses</div>
<div><b>${sum("escapes")}</b>escapes</div><div><b>${(sum("distance_m") / 1609.344 / Math.max(collars.length, 1) / Math.max(1, days.filter((d) => d.heard).length)).toFixed(1)} mi</b>walked a cow a day</div>
<div><b>${raised.length}</b>alerts</div></div>
<h2>Day by day</h2><table>${row(["Day", "Warnings", "Pulses", "Escapes"], "th")}${days.map((d) =>
    row([esc(when(d.t).replace(/,? \d+:\d+.*$/, "")), d.warnings, d.pulses, d.escapes])).join("")}</table>
<h2>Has the herd learned the fence?</h2><p>${learned.learned} learned · ${learned.learned_before} learned before (no warnings this week) ·
${learned.learning} still learning · ${learned.too_few} too few warnings to tell. <span class="muted">${esc(LEARNED_HELP)}</span></p>
${pulsed.length ? `<h2>Pulsed most</h2><table>${row(["Animal", "Warnings", "Pulses"], "th")}${pulsed.map((a) =>
    row([esc(a.name), a.warnings, a.pulses])).join("")}</table>` : ""}
<h2>Alerts</h2><p>${Object.entries(byType).map(([k, n]) => `${esc(ALERT_TITLES[k] ?? k)} ×${n}`).join(" · ") || "None."}</p>
<h2>Collars to look at</h2><p>${batterySummary}</p>
${paddocks.length ? `<h2>Paddocks</h2><p>${paddocks.join(" · ")}</p>` : ""}
<p class="muted">Counts come from collar reports; distance is point to point between reports and skips stretches with no GPS fix, so it reads low.</p>`;
  tab.document.open();
  tab.document.write(html);
  tab.document.close();
  tab.document.getElementById("print-report").addEventListener("click", () => tab.print());
}
