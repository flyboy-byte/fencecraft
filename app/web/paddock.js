// The paddock page (2026-12-01, owner: "nail down paddocks way more"): opens over the map from a paddock's name chip
// or the Fence tab's list. Size, where it is in the rotation, every stay, notes, and what you can do with it.
import { api, downloadRanchFile, h, paddockSize, sandboxPage, toast, viewOnly, when } from "./ui.js";

const D = 86400;
const days = (s) => s < D ? `${Math.max(1, Math.round(s / 3600))} h` : `${Math.round(s / D)} d`;

// One line under the paddock's name, on the map chip and in lists.
export function paddockChip(p, now) {
  if (p.archived) return "archived";
  if (p.status === "herd") return `herd in · ${days(now - (p.since ?? now))}`;
  if (p.status === "never") return "not grazed yet";
  const rested = now - p.left;
  return p.status === "ready" ? `ready · rested ${days(rested)}` : `resting ${days(rested)} of ${p.rest_ready_d} d`;
}

const STATUS = { herd: ["The herd is here", "#17663a"], ready: ["Rested and ready", "#2f9e5c"],
  resting: ["Resting", "#d08a1e"], never: ["Not grazed yet", "#6b8fb3"] };

// Water marks inside the outline (ray casting in lon/lat: fine at paddock size).
function inside([x, y], ring) {
  let n = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) n = !n;
  }
  return n;
}

// O51: the saved lanes from this paddock (orange on the map), each with a delete.
function laneRows(app, p) {
  const names = new Map((app.state.paddocks ?? []).map((x) => [x.id, x.name]));
  const mine = (app.state.lanes ?? []).filter((l) => l.from_id === p.id || l.to_id === p.id);
  if (!mine.length) return [];
  return [h("h2", {}, "Lanes"), h("ul", { class: "plain" }, mine.map((l) => {
    const other = l.from_id === p.id ? l.to_id : l.from_id;
    return h("li", { class: "row" }, h("span", { class: "grow" }, `To ${names.get(other) ?? "a paddock"}`),
      !viewOnly() && h("button", { class: "small ghost bad", onclick: async () => {
        if (!confirm(`Delete the lane between ${p.name} and ${names.get(other)}? A rotation step between them will wait for a new one.`)) return;
        try { await api(`lanes/${l.from_id}/${l.to_id}`, undefined, "DELETE"); toast("Lane deleted"); await app.refresh(true); paddockSheet(app, p.id); }
        catch (e) { toast(e.message); }
      } }, "Delete"));
  }))];
}

export async function paddockSheet(app, id) {
  const p = await api(`paddocks/${id}`);
  if (app.paddock !== id) return;
  const now = p.ranch_time;
  const [label, color] = p.archived ? ["Archived", "#7d847f"] : STATUS[p.status];
  const water = (app.state.marks ?? []).filter((m) => m.kind === "water" && inside([m.lon, m.lat], p.rings[0]));
  const grazedDays = p.grazed_s_90d / D;
  const acres = p.size ? p.size.area_m2 / 4046.86 : null;
  const stat = (v, t, bad = false) => h("div", {}, h("b", { class: bad ? "warn" : "" }, String(v)), h("span", {}, t));
  const pct = !p.archived && p.status === "resting" ? Math.min(100, (now - p.left) / D / p.rest_ready_d * 100) : null;
  const fence = app.fence;
  const moving = Boolean(fence.herdMove.running);
  const act = (text, fn, primary = false) => h("button", { class: primary ? "primary" : "", onclick: fn }, text);
  const notes = h("textarea", { rows: 3, maxlength: 1000, placeholder: "Water, gates, weeds, wet spots…",
    disabled: viewOnly() || p.archived }, p.notes ?? "");
  app.sheet.replaceChildren(...[
    h("div", { class: "sheet-head" },
      h("span", { class: "lead status", style: `--c:${color}` }),
      h("div", { class: "who" }, h("h2", {}, p.name),
        h("div", { style: `color:${color};font-weight:600;font-size:13.5px` },
          p.archived || p.status === "never" ? label : `${label} · ${paddockChip(p, now)}`)),
      h("span", {}),
      h("button", { class: "close", "aria-label": "Close", onclick: () => app.openPaddock(null) }, "✕")),
    p.archived && h("p", {class: "muted"}, "Archived: retained for grazing records, not available for new plans. Dotted gray outline on the map."),
    pct !== null && h("div", { class: "bar", style: "margin:12px 0 0" },
      h("i", { style: `flex:${pct};background:${color}` }), h("i", { style: `flex:${100 - pct}` })),
    h("div", { class: "stats four" },
      stat(acres !== null ? acres.toFixed(acres < 10 ? 1 : 0) : "–", "acres"),
      stat(water.length || "none", "water", !water.length),
      stat(grazedDays < 1 ? grazedDays.toFixed(1) : Math.round(grazedDays), "days grazed"),
      stat(p.stays, p.stays === 1 ? "stay" : "stays")),
    p.size && h("div", { class: "muted" }, paddockSize(p.size)),
    !water.length && h("div", { class: "warn" }, "No water mark inside: cattle here need water within reach."),
    !viewOnly() && !p.archived && h("div", { class: "actions" },
      p.status !== "herd" && act("Move herd here", () => { app.openPaddock(null); app.setTab("fence"); fence.herdMove.start(p); },
        true),
      act("Strip graze", () => { app.openPaddock(null); app.setTab("fence"); fence.stripDraft = { paddock: p, heading: "N",
        step: 50, every: 24 }; app.refresh(true); }),
      (app.state.groups ?? []).length > 0 && act("Put a group here", () => fence.putGroup(p)),
      act("Split in two", () => {
        app.splitting = { id: p.id, name: p.name, pts: [] };
        app.sheet.replaceChildren(h("div", { class: "row", style: "margin:0" },
          h("b", { class: "grow" }, `Split ${p.name}: tap two points on the line to cut along (it runs right across)`),
          h("button", { onclick: () => { app.splitting = null; app.map.note(null); paddockSheet(app, p.id); } }, "Cancel")));
      }),
      act("Edit shape", () => { app.openPaddock(null); app.setTab("fence");
        fence.start(structuredClone(p.rings), p.zone_width_m, { mode: "paddock", paddock: p, name: p.name }); })),
    moving && h("div", { class: "muted" }, "A move is under way: new moves wait until it ends."),
    ...(!p.archived ? laneRows(app, p) : []),
    h("h2", {}, "Notes"), notes,
    !viewOnly() && !p.archived && h("button", { onclick: async () => {
      try { await api(`paddocks/${id}/notes`, { notes: notes.value }); toast("Notes saved"); }
      catch (e) { toast(e.message); }
    } }, "Save notes"),
    h("h2", {}, "Every stay"),
    !p.history.length && h("p", { class: "muted" }, "The herd hasn't been here since Fencecraft started keeping track."),
    p.history.length > 0 && h("div", { class: "card table" }, h("table", {}, h("thead", {}, h("tr", {}, ["In", "Out", "Days", "Warn", "Pulse"].map((t) => h("th", {}, t)))),
      h("tbody", {}, p.history.map((st) => h("tr", {}, h("td", {}, when(st.start)),
        h("td", {}, st.end === null ? "still here" : when(st.end)), h("td", {}, (st.s / D).toFixed(1)),
        h("td", {}, String(st.warnings)), h("td", {}, String(st.pulses))))))),
    p.history.length > 0 && h("div", { class: "muted" }, "Warnings and pulses are the whole herd's during the stay."),
    p.history.length > 0 && h("a", { href: sandboxPage ? "#" : `/api/export/grazing.csv?paddock=${p.id}`,
      onclick: sandboxPage ? async (event) => { event.preventDefault();
        try { await downloadRanchFile(`export/grazing.csv?paddock=${p.id}`); } catch (e) { toast(e.message); } } : null },
    "Download this paddock's grazing record (CSV)"),
  ].filter(Boolean));
  app.sheet.hidden = false;
  return p;
}
