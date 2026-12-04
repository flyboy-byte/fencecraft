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
export const viewOnly = () => session.public && session.sandbox && !session.owner && !sandboxPage;
export const setLoggedOut = (f) => { onLoggedOut = f; };

function ranchRequest(path, opts = {}) {
  const headers = new Headers(opts.headers);
  if (sandboxPage) headers.set("X-Ranch", "mine");
  return fetch(`/api/${path}`, {credentials: "same-origin", ...opts, headers});
}

const READ_TIMEOUT_MS = 12_000;

export async function api(path, body, method = body === undefined ? "GET" : "POST") {
  const opts = {method};
  if (body !== undefined) {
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
    data = await r.json().catch((error) => {
      if (read?.signal.aborted) throw error;
      return null;
    });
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
export const FLAG = { gps: 1, inside: 2, training: 4, stimFault: 8, pending: 16, charging: 32, lowBatt: 64, pulseSpent: 128 };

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
  return "ok";
}
// Whether her collar could pulse right now, from what it last reported (F11). Returns [state, why, what to do].
export function pulseAvailability(c, now, interval) {
  if (!c.last_status || now - c.last_status > Math.max(35, 3 * interval + 5) * 60)
    return ["Unknown", `no status since ${ago(c.last_status, now)}`, "Check the base and her collar."];
  if (c.fence_off_at != null && !c.fence_running) return ["Off", "off fence", "Back on when she returns."];
  if (c.flags & FLAG.stimFault) return ["Paused", "pulse circuit fault", "Take the collar in for service."];
  if (c.flags & FLAG.training) return ["Paused", "training mode: sound only", "Turn training off when she has learned."];
  if (!c.fence_running) return ["Paused", "no fence on her collar", "Send the herd a fence."];
  if (!(c.flags & FLAG.gps)) return ["Paused", "no good GPS fix", "Wait; if it lasts, check the collar."];
  if (c.state === 5) return ["Paused", "safe mode", "Check her collar."];
  if (c.flags & FLAG.lowBatt) return ["Limited", "battery low", "Charge or swap soon."];
  if (c.flags & FLAG.pulseSpent) return ["Limited", "daily pulse limit used up: sound only", "It frees over 24 h. See why she pushes the line."];
  return ["Available", "as of her last report", ""];
}

// Off fence / Back on as her collar has it (F9): the app's button only asks; her next report confirms.
// off: a report after the request shows no fence. on: a report after Back on shows a fence running.
export function offFenceStatus(c) {
  if (c.fence_off_at != null) {
    return c.last_status != null && c.last_status >= c.fence_off_at && !c.fence_running ? "off" : "going_off";
  }
  if (c.fence_on_at != null && (c.last_status == null || c.last_status < c.fence_on_at || !c.fence_running)) return "going_on";
  return "on";
}

// The learning rule in one place (F10; engine/learning.py), for the cow card and the weekly report.
export const LEARNED_HELP = "Learned: at least 20 warnings in 30 days, and this week pulses on no more than 1 in 10 of "
  + "her warnings. Counted from reports.";

export const KINDS = {
  ok: { label: "OK", color: "#1e8f4e" }, cued: { label: "Cued", color: "#e0a100" },
  out: { label: "Outside", color: "#d63b2f" }, attention: { label: "Check collar", color: "#8a4fd3" },
  quiet: { label: "Not heard", color: "#7d847f" }, gps: { label: "Waiting for GPS", color: "#6b8fb3" },
  nofence: { label: "Waiting for fence", color: "#6b8fb3" },
  off: { label: "Off fence", color: "#a8a29a" },
};
export const ALERT_TITLES = {
  escape: "Escaped", outside_fence: "Outside the new fence", stim_fault: "Pulse board fault", misfire: "Misfire",
  collar_off: "Collar off", overtemp: "Too hot", low_battery: "Low battery", gps_lost: "No GPS",
  many_pulses: "Many pulses", collar_silent: "Not heard", base_offline: "Base station offline",
  radio_offline: "Base radio unplugged", herd_silent: "No collar heard", fence_behind: "Fence not on every collar",
  move_waiting: "Not everyone has moved", not_moving: "Hasn't moved", rotation_waiting: "Rotation needs you",
};
