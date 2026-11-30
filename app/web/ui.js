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

export const when = (t) => new Date(t * 1000).toLocaleString([], {
  month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
});

// To the second: for pinning down when something happened.
export const whenExact = (t) => new Date(t * 1000).toLocaleString([], {
  weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", second: "2-digit",
});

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

export const STATES = ["Grazing inside", "Hearing a warning", "Pulse", "Escaped", "Outside new fence", "Safe mode"];
export const FLAG = { gps: 1, inside: 2, training: 4, stimFault: 8, pending: 16, charging: 32, lowBatt: 64 };

// How an animal should stand out. Order matters: the worst thing wins.
export function kind(c, now, interval) {
  if (c.retired) return "quiet";
  if (!c.last_rx || now - c.last_rx > Math.max(35, 3 * interval + 5) * 60) return "quiet";
  if (c.state === 3 || c.state === 4) return "out";
  if (c.state === 1 || c.state === 2) return "cued";
  if (c.state === 5 || (c.flags & (FLAG.stimFault | FLAG.lowBatt))) return "attention";
  return "ok";
}
export const KINDS = {
  ok: { label: "OK", color: "#1e8f4e" }, cued: { label: "Cued", color: "#e0a100" },
  out: { label: "Outside", color: "#d63b2f" }, attention: { label: "Check collar", color: "#8a4fd3" },
  quiet: { label: "Not heard", color: "#7d847f" },
};
export const ALERT_TITLES = {
  escape: "Escaped", outside_fence: "Outside the new fence", stim_fault: "Pulse board fault", misfire: "Misfire",
  collar_off: "Collar off", overtemp: "Too hot", low_battery: "Low battery", gps_lost: "No GPS",
  many_pulses: "Many pulses", collar_silent: "Not heard", base_offline: "Base station offline",
  radio_offline: "Base radio unplugged", herd_silent: "No collar heard", fence_behind: "Fence not on every collar",
  move_waiting: "Not everyone has moved",
};
