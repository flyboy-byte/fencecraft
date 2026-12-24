// Small helpers: DOM building (text is never parsed as HTML), the API, and how times and states read.
export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs ?? {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (k === "style") el.style.cssText = v;
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v);
  }
  el.append(...children.flat(3).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

export class ApiError extends Error {
  constructor(status, body) {
    super(body?.errors?.join("; ") || body?.detail?.toString() || `error ${status}`);
    this.status = status;
    this.body = body;
  }
}

export let onLoggedOut = () => {};
// From /api/me: on a public demo a 401 means "owner only", not "your login ran out".
export const sandboxPage = location.pathname === "/mine";
export const session = { public: false, owner: false, edits: 0, sandbox: false };
export const viewOnly = () => !sandboxPage && (session.role === "viewer" || (session.public && session.sandbox && !session.owner));
export const canManage = () => !viewOnly() && (sandboxPage || !session.role);
export const setLoggedOut = (f) => { onLoggedOut = f; };

function ranchRequest(path, opts = {}) {
  const headers = new Headers(opts.headers);
  if (sandboxPage) headers.set("X-Ranch", "mine");
  return fetch(`/api/${path}`, {credentials: "same-origin", ...opts, headers});
}

const READ_TIMEOUT_MS = 12_000;

export async function api(path, body, method = body === undefined ? "GET" : "POST") {
  const opts = {method};
  if (body instanceof Blob) {  // a file sent as it is (paddock import)
    opts.headers = {"Content-Type": "application/octet-stream"};
    opts.body = body;
  } else if (body !== undefined) {
    opts.headers = {"Content-Type": "application/json"};
    opts.body = JSON.stringify(body);
  }
  // A slow read can be replaced by the next refresh. Writes may already have reached the ranch.
  const read = method === "GET" ? new AbortController() : null;
  const deadline = read && setTimeout(() => read.abort(), READ_TIMEOUT_MS);
  if (read) opts.signal = read.signal;
  let r, data;
  try {
    r = await ranchRequest(path, opts);
    data = speakFeet(await r.json().catch((error) => {
      if (read?.signal.aborted) throw error;
      return null;
    }));
  } catch (error) {
    if (read?.signal.aborted) throw new Error("Ranch data took too long to load");
    throw error;
  } finally {
    clearTimeout(deadline);
  }
  if (r.status === 401 && path !== "login") {
    if (session.public) throw new ApiError(401, { detail: "Only the ranch owner can change this" });
    onLoggedOut();
  }
  if (!r.ok) throw new ApiError(r.status, data);
  return data;
}

export async function downloadRanchFile(path) {
  const response = await ranchRequest(path);
  if (!response.ok) throw new Error("Could not download ranch data");
  const url = URL.createObjectURL(await response.blob());
  const link = h("a", {href: url, download: path.split("?")[0].split("/").at(-1)});
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

let toastTimer;
export function toast(text) {
  const t = document.getElementById("toast");
  t.textContent = text;
  t.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.remove("show"), 4000);
}

// A list to tap instead of a numbered prompt (phones). Resolves with the picked item, or null on Cancel or Escape.
export function choose(title, note, items, label) {
  return new Promise((resolve) => {
    const dialog = h("dialog", { class: "choose", "aria-label": title });
    const done = (value) => { dialog.close(); dialog.remove(); resolve(value); };
    dialog.addEventListener("cancel", (e) => { e.preventDefault(); done(null); });
    dialog.append(h("h2", {}, title), note && h("p", { class: "muted small" }, note),
      h("div", { class: "list" }, items.map((it) => {
        const [main, sub] = label(it);
        return h("button", { class: "item", onclick: () => done(it) },
          h("span", { class: "title" }, main), sub && h("span", { class: "sub" }, sub));
      })),
      h("div", { class: "row", style: "justify-content:flex-end;margin:0" }, h("button", { onclick: () => done(null) }, "Cancel")));
    document.body.append(dialog);
    dialog.showModal();
  });
}

// A sandbox runs on its own clock (decision #91): its times read "Day 3, 7:15 AM" in ranch time, never a calendar date,
// so fast-forward doesn't land in the future. The live ranch is real time and keeps real dates.
// Every preset ranch is in Mountain time (eastern New Mexico, northern Colorado).
const RANCH_ZONE = "America/Denver";
let dayOne = null; // ranch time of the sandbox's first moment; null on the live ranch
export function setDayOne(t) { dayOne = t ?? null; }

function ranchDay(t) {
  const date = (x) => {
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone: RANCH_ZONE, year: "numeric",
      month: "numeric", day: "numeric" }).formatToParts(new Date(x * 1000)).map((q) => [q.type, q.value]));
    return Date.UTC(+p.year, p.month - 1, +p.day);
  };
  return Math.round((date(t) - date(dayOne)) / 86400000) + 1;
}

function ranchClock(t, options) {
  return `Day ${ranchDay(t)}, ${new Date(t * 1000).toLocaleTimeString([], { timeZone: RANCH_ZONE, ...options })}`;
}

// The one time format (F5): "Day 3, 7:33 AM" in a sandbox, "Wed, Dec 3, 7:33 AM" on the live ranch. No seconds.
export const when = (t) => dayOne !== null ? ranchClock(t, { hour: "numeric", minute: "2-digit" })
  : new Date(t * 1000).toLocaleString([], { weekday: "short", month: "short", day: "numeric", hour: "numeric",
    minute: "2-digit" });

// A date with no time: "Jun 29", or "Day 12" on a sandbox's own clock.
export const whenDate = (t) => dayOne !== null ? `Day ${ranchDay(t)}`
  : new Date(t * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric" });

// To the second: for pinning down when something happened.
export const whenExact = (t) => dayOne !== null ? ranchClock(t, { hour: "numeric", minute: "2-digit", second: "2-digit" })
  : new Date(t * 1000).toLocaleString([], {
    weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", second: "2-digit",
  });

// A chart's time axis: day and hour.
export const whenAxis = (t) => dayOne !== null ? `Day ${ranchDay(t)} ${new Date(t * 1000).toLocaleTimeString([],
  { timeZone: RANCH_ZONE, hour: "numeric" })}` : new Date(t * 1000).toLocaleString([], { weekday: "short", hour: "2-digit" });

// A paddock's size as a grazier says it: acres, then feet of fence for a small one and miles for a big one.
// Ranchers here measure in feet and miles (paddocks were already in acres): metres stay inside the engine.
export const miles = (m) => `${(m / 1609.344).toFixed(m < 16093 ? 1 : 0)} mi`;
export function distance(m) {
  const feet = m * 3.280839895;
  if (feet >= 2640) return miles(m);
  return `${(feet < 100 ? Math.round(feet) : Math.round(feet / 10) * 10).toLocaleString("en-US")} ft`;
}

// The engine writes its checks, warnings and alerts in metres. They are turned into feet once, as they arrive.
export const inFeet = (text) => text.replace(/(\d[\d,]*(?:\.\d+)?) m\b(?![²\w/])/g, (_, n) => distance(+n.replaceAll(",", "")));
const SPOKEN = new Set(["message", "detail", "errors", "warnings", "problems", "save_problem", "reason"]);
export function speakFeet(data) {
  if (!data || typeof data !== "object") return data;
  for (const [k, v] of Object.entries(data)) {
    if (SPOKEN.has(k) && typeof v === "string") data[k] = inFeet(v);
    else if (SPOKEN.has(k) && Array.isArray(v)) data[k] = v.map((x) => typeof x === "string" ? inFeet(x) : speakFeet(x));
    else if (v && typeof v === "object") speakFeet(v);
  }
  return data;
}

export function paddockSize(size) {
  if (!size) return null;
  const acres = size.area_m2 / 4046.8564224;
  const feet = size.length_m * 3.280839895;
  const area = acres.toLocaleString([], { maximumFractionDigits: acres < 10 ? 2 : acres < 100 ? 1 : 0 });
  const length = feet < 2640 ? `${(Math.round(feet / 10) * 10).toLocaleString()} ft`
    : `${(size.length_m / 1609.344).toFixed(2)} mi`;
  return `${area} acres · ${length} of fence`;
}

export function fenceReadiness(fence, now) {
  if (!fence) return null;
  const delivery = fence.delivery;
  const pending = Boolean(fence.next && fence.next.active_from > now);
  const target = fence.next ?? fence.current;
  const remaining = pending ? delivery.waiting : delivery.target - delivery.running;
  const label = delivery.target === 0 ? "No collars reporting" : remaining === 0 ?
    (pending ? "Ready to switch" : "All collars active") :
    pending ? `${remaining} waiting for fence` : `${remaining} not confirmed active`;
  return {
    delivery, pending, remaining, label, target,
    name: target?.name || `Fence ${delivery.version}`,
    time: pending ? when(target.active_from) : null,
  };
}

export function ago(t, now) {
  if (!t) return "never";
  const s = Math.max(0, now - t);
  if (s < 90) return "just now";
  if (s < 5400) return `${Math.round(s / 60)} min ago`;
  if (s < 172800) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} d ago`;
}

export const STATES = ["Inside, quiet", "Hearing a warning", "Pulse", "Escaped", "Outside new fence", "Safe mode"];
export const FLAG = { gps: 1, inside: 2, training: 4, stimFault: 8, pending: 16, charging: 32, lowBatt: 64, pulseSpent: 128, offUnsaved: 256 };

export function hasRecentPosition(c, now, interval) {
  return c.last_fix != null && now - c.last_fix <= 180 * (interval || 10);
}

// A radio event can refresh last_rx without updating either the position or the fence.
function containmentGap(c, now, interval) {
  if (!c.last_status) return "status";
  if (!c.fence_running) return "nofence";
  if (c.lat == null || c.lon == null || !(c.flags & FLAG.gps)) return "gps";
  if (!hasRecentPosition(c, now, interval) || c.last_fix !== c.last_status) return "stale";
  if (!(c.flags & FLAG.inside)) return "unknown";
  return null;
}

// How an animal should stand out. Order matters: the worst thing wins.
export function kind(c, now, interval) {
  if (c.retired) return "quiet";
  if (!c.last_rx || now - c.last_rx > Math.max(35, 3 * interval + 5) * 60) return "quiet";
  // Cue states first (F9, Codex #59 R1): a cow sent "off fence" whose collar hasn't heard yet can still be sounding.
  if (c.state === 3 || c.state === 4) return "out";
  if (c.state === 1 || c.state === 2) return "cued";
  if (c.fence_off_at != null) return "off";  // #106: taken off fencing on purpose (trailer, barn, vet)
  if (c.flags & (FLAG.stimFault | FLAG.lowBatt)) return "attention";
  // Safe mode with no fix is usually a collar that just started (a restart or a sandbox waking) and is finding
  // satellites. Not a fault: the "No GPS" alert fires if it lasts.
  if (c.state === 5 && !(c.flags & FLAG.gps)) return "gps";
  if (c.state === 5 && !c.fence_running) return "nofence";  // a new collar: its first fence is on the way
  if (c.state === 5) return "attention";
  return containmentGap(c, now, interval) ?? "ok";
}

export const activeAnimal = (c) => !c.retired && !c.spare;

export function insideCount(collars, now, interval) {
  let total = 0, inside = 0, waiting = 0;
  for (const c of collars) {
    if (!activeAnimal(c)) continue;
    const k = kind(c, now, interval);
    if (k === "off") continue;
    total++;
    // A warning or pulse still takes priority on the cow card, even without a recent fix.
    if (k === "ok" || (k === "cued" && !containmentGap(c, now, interval))) inside++;
    else if (!["out", "attention", "quiet"].includes(k)) waiting++;
  }
  return { total, inside, waiting };
}
// The firmware's own cut-offs (limits.hpp): no pulses under BATT_PULSE_MIN; after a low-battery stop, back at BATT_BACK.
const BATT_PULSE_MIN = 15, BATT_BACK = 13;

// Why a collar is marked "Check collar", in a few words; "" when it isn't.
export function attentionReason(c, now, interval) {
  if (kind(c, now, interval) !== "attention") return "";
  if (c.flags & FLAG.stimFault) return "pulse circuit fault";
  if (c.state === 5) return c.flags & FLAG.lowBatt ? "battery too low to fence her" : "safe mode, not fencing her";
  return c.batt !== null && c.batt < BATT_PULSE_MIN ? "low battery, sound only" : "low battery";
}
// Whether her collar could pulse right now, from what it last reported (F11). Returns [state, why, what to do].
export function pulseAvailability(c, now, interval) {
  if (!c.last_status) return ["Unknown", "waiting for first status", "Check the base and her collar."];
  if (now - c.last_status > Math.max(35, 3 * interval + 5) * 60)
    return ["Unknown", `no status since ${ago(c.last_status, now)}`, "Check the base and her collar."];
  if (offFenceStatus(c) === "off") return ["Off", "off fence", "Back on when she returns."];
  if (c.fence_off_at != null && !c.fence_running) {
    if (c.flags & FLAG.offUnsaved) return ["Unconfirmed", "off fence isn't saved: a restart can bring her fence back",
      "Wait for her collar to confirm the saved change."];
    return ["Unknown", "waiting for off-fence confirmation", "Wait for a report after the request."];
  }
  if (c.flags & FLAG.stimFault) return ["Paused", "pulse circuit fault", "Take the collar in for service."];
  if (c.flags & FLAG.training) return ["Paused", "training mode: sound only", "Turn training off when she has learned."];
  if (!c.fence_running) return ["Paused", "no fence on her collar", "Send the herd a fence."];
  if (!(c.flags & FLAG.gps)) return ["Paused", "no good GPS fix", "Wait; if it lasts, check the collar."];
  if (c.state === 5 && c.flags & FLAG.lowBatt) return ["Paused", "battery too low: no sound or pulse, so the fence isn't holding her",
    `Charge or swap the collar. It starts again at ${BATT_BACK} %.`];
  if (c.state === 5) return ["Paused", "safe mode: no sound or pulse", "Check her collar."];
  if (c.batt !== null && c.batt < BATT_PULSE_MIN) return ["Paused", `battery under ${BATT_PULSE_MIN} %: sound only`, "Charge or swap soon."];
  if (c.flags & FLAG.lowBatt) return ["Limited", c.batt === null
    ? "last known battery was low; current reading unavailable" : "battery low", "Charge or swap soon."];
  if (c.flags & FLAG.pulseSpent) return ["Limited", "daily pulse limit used up: sound only", "It frees over 24 h. See why she pushes the line."];
  return ["Available", "as of her last report", ""];
}

// Off fence / Back on as her collar has it (F9): the app's button only asks; her next report confirms.
// off: a report after the request shows no fence. on: a report after Back on shows a fence running.
export function offFenceStatus(c) {
  if (c.fence_off_at != null) {
    // #102: her collar dropped the fence but couldn't save that yet; a reboot would bring it back, so not "off" yet.
    return c.last_status != null && c.last_status >= c.fence_off_at && !c.fence_running && !(c.flags & FLAG.offUnsaved)
      ? "off" : "going_off";
  }
  if (c.fence_on_at != null && (c.last_status == null || c.last_status < c.fence_on_at || !c.fence_running)) return "going_on";
  return "on";
}

// The same confirmation rule in summary surfaces as in the Off fence control.
export function fenceModeLabel(c) {
  if (c.state >= 1 && c.state <= 4) return STATES[c.state];
  const status = offFenceStatus(c);
  return { off: "Off fence", going_off: "Taking her off fence", going_on: "Putting her back on" }[status]
    ?? STATES[c.state] ?? "–";
}

// The learning rule in one place (F10; engine/learning.py), for the cow card and the weekly report.
export const LEARNED_HELP = "Learned: at least 20 warnings in 30 days, and this week pulses on no more than 1 in 10 of "
  + "her warnings. Counted from reports.";

export const KINDS = {
  ok: { label: "OK", color: "#1e8f4e" }, cued: { label: "Cued", color: "#e0a100" },
  out: { label: "Outside", color: "#d63b2f" }, attention: { label: "Check collar", color: "#8a4fd3" },
  quiet: { label: "Not heard", color: "#7d847f" }, gps: { label: "Waiting for GPS", color: "#6b8fb3" },
  status: { label: "Waiting for first status", color: "#6b8fb3" },
  stale: { label: "Position out of date", color: "#6b8fb3" },
  unknown: { label: "Inside unconfirmed", color: "#6b8fb3" },
  nofence: { label: "Waiting for fence", color: "#6b8fb3" },
  off: { label: "Off fence", color: "#a8a29a" },
};
export const ALERT_TITLES = {
  escape: "Escaped", escape_at_line: "Cues stopped at the line", base_dropped: "Base dropped old reports", outside_fence: "Outside the new fence", stim_fault: "Pulse board fault", misfire: "Misfire",
  collar_off: "Check collar fit", overtemp: "Too hot", low_battery: "Low battery", gps_lost: "No GPS",
  many_pulses: "Many pulses", collar_silent: "Not heard", base_offline: "Base station offline",
  radio_offline: "Base radio unplugged", herd_silent: "No collar heard", fence_behind: "Fence not on every collar",
  move_waiting: "Not everyone has moved", behind_line: "Behind the moving line", not_moving: "Hasn't moved", rotation_waiting: "Rotation needs you",
};

// Line icons, 24-unit grid, drawn in currentColor (design.md). One place so every screen uses the same set.
const ICONS = {
  map: "M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2Z M9 4v14 M15 6v14",
  fence: "M3 9h18 M3 15h18 M6 5v15 M12 5v15 M18 5v15",
  alerts: "M6 16v-5a6 6 0 1 1 12 0v5l2 2H4l2-2Z M10 20.5a2 2 0 0 0 4 0",
  herd: "M15 19v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1 M9 10.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7Z M21 19v-1a4 4 0 0 0-3-3.9 M15.5 3.6a3.5 3.5 0 0 1 0 6.8",
  more: "M4 20V11 M9.3 20V4 M14.6 20v-6 M20 20V8",
  ranch: "M4 7h9 M17 7h3 M4 17h3 M11 17h9 M15 9a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z M9 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4Z",
  history: "M3.5 12a8.5 8.5 0 1 0 2.5-6L3.5 8.5 M3.5 3.5v5h5 M12 7.5V12l3 2",
  layers: "m12 3 9 5-9 5-9-5 9-5Z M3 12.5l9 5 9-5 M3 17l9 5 9-5",
  fit: "M4 9V4h5 M20 9V4h-5 M4 15v5h5 M20 15v5h-5",
  chev: "m9 6 6 6-6 6",
  out: "M14 4h6v6 M20 4l-8 8 M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5",
  battery: "M3 8h15v8H3z M21 11v2 M6 11v2",
  signal: "M5 12a10 10 0 0 1 14 0 M8.5 15.5a5 5 0 0 1 7 0 M12 19h.01",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z M12 11v5 M12 7.5v.5",
};
export function icon(name, cls = "") {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "2");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  if (cls) svg.setAttribute("class", cls);
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", ICONS[name]);
  svg.append(path);
  return svg;
}
