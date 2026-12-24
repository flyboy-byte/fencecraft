// The paddock page (2026-12-01, owner: "nail down paddocks way more"): opens over the map from a paddock's name chip
// or the Fence tab's list. Size, where it is in the rotation, every stay, notes, and what you can do with it.
import { api, downloadRanchFile, h, paddockSize, sandboxPage, toast, canManage, viewOnly, when } from "./ui.js";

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
      canManage() && h("button", { class: "small ghost bad", onclick: async () => {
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
      canManage() && act("Strip graze", () => { app.openPaddock(null); app.setTab("fence"); fence.stripDraft = { paddock: p, heading: "N",
        step: 50, every: 24 }; app.refresh(true); }),
      canManage() && (app.state.groups ?? []).length > 0 && act("Put a group here", () => fence.putGroup(p)),
      canManage() && act("Split in two", () => {
        app.splitting = { id: p.id, name: p.name, pts: [] };
        app.sheet.replaceChildren(h("div", { class: "row", style: "margin:0" },
          h("b", { class: "grow" }, `Split ${p.name}: tap two points on the line to cut along (it runs right across)`),
          h("button", { onclick: () => { app.splitting = null; app.map.note(null); paddockSheet(app, p.id); } }, "Cancel")));
      }),
      canManage() && act("Edit shape", () => { app.openPaddock(null); app.setTab("fence");
        fence.start(structuredClone(p.rings), p.zone_width_m, { mode: "paddock", paddock: p, name: p.name }); })),
    moving && h("div", { class: "muted" }, "A move is under way: new moves wait until it ends."),
    ...(!p.archived ? laneRows(app, p) : []),
    h("h2", {}, "Notes"), notes,
    !viewOnly() && !p.archived && h("button", { onclick: async () => {
      try { await api(`paddocks/${id}/notes`, { notes: notes.value }); toast("Notes saved"); }
      catch (e) { toast(e.message); }
    } }, "Save notes"),
    ...heightRows(app, p, id),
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

// Paddocks from a file (decision #141): a Google Earth KML/KMZ or GeoJSON. The engine reads and checks every polygon;
// here the owner picks which to keep and names them. Nothing is saved until "Import".
export function importPaddocks(app) {
  const input = h("input", { type: "file", accept: ".kml,.kmz,.geojson,.json,application/vnd.google-earth.kml+xml,application/vnd.google-earth.kmz,application/geo+json", hidden: true });
  input.addEventListener("change", async () => {
    const file = input.files?.[0];
    input.remove();
    if (!file) return;
    let preview;
    try { preview = await api("paddocks/import/preview", file); } catch (e) { toast(e.message); return; }
    const rows = preview.shapes.map((s) => ({ ...s, keep: !s.errors.length }));
    const dialog = h("dialog", { class: "choose import", "aria-label": "Import paddocks" });
    const done = () => { dialog.close(); dialog.remove(); };
    dialog.addEventListener("cancel", (e) => { e.preventDefault(); done(); });
    const go = h("button", { class: "primary" });
    const room = h("p", { class: "muted small" });
    const count = () => {
      const n = rows.filter((r) => r.keep).length;
      go.textContent = n === 1 ? "Import 1 paddock" : `Import ${n} paddocks`;
      go.disabled = n === 0 || n > preview.room || rows.some((r) => r.keep && !r.name.trim());
      room.textContent = n > preview.room ? `This ranch has room for ${preview.room} more paddocks: untick some.` : "";
    };
    const row = (r) => {
      const name = h("input", { type: "text", value: r.name, maxlength: 60, "aria-label": "Paddock name", disabled: Boolean(r.errors.length),
        oninput: (e) => { r.name = e.target.value; count(); } });
      const box = h("input", { type: "checkbox", checked: r.keep, disabled: Boolean(r.errors.length), "aria-label": `Import ${r.name}`,
        onchange: (e) => { r.keep = e.target.checked; count(); } });
      return h("div", { class: `item imp${r.errors.length ? " off" : ""}` },
        h("label", { class: "lead" }, box),
        h("div", { class: "title" }, name),
        h("div", { class: "sub" },
          r.size ? paddockSize(r.size) : "",
          r.file_name && r.file_name !== r.name ? ` · "${r.file_name}" in the file` : ""),
        ...r.notes.map((n) => h("div", { class: "sub" }, n)),
        ...r.warnings.map((w) => h("div", { class: "sub warn" }, w)),
        ...r.errors.map((e) => h("div", { class: "sub bad" }, `Can't import: ${e}`)));
    };
    go.addEventListener("click", async () => {
      go.disabled = true;
      const keep = rows.filter((r) => r.keep);
      try {
        await api("paddocks/import", { paddocks: keep.map((r) => ({ name: r.name.trim(), inclusion: r.inclusion, exclusions: r.exclusions })) });
        done();
        toast(keep.length === 1 ? `${keep[0].name.trim()} saved` : `${keep.length} paddocks saved`);
        app.refresh(true);
      } catch (e) { toast(e.message); count(); }
    });
    const bad = rows.filter((r) => r.errors.length).length;
    dialog.append(h("h2", {}, `${rows.length} ${rows.length === 1 ? "shape" : "shapes"} in ${file.name}`),
      h("p", { class: "muted small" }, "Each is checked like a drawn paddock and simplified to the corners a collar holds. "
        + "Nothing is sent to the collars." + (bad ? ` ${bad} can't be used as ${bad === 1 ? "it is" : "they are"}.` : "")),
      h("div", { class: "list" }, rows.map(row)), room,
      h("div", { class: "row", style: "justify-content:flex-end;margin:0" }, h("button", { onclick: done }, "Cancel"), go));
    count();
    document.body.append(dialog);
    dialog.showModal();
  });
  document.body.append(input);
  input.click();
}

// Grass heights (#141 chute day records): dated readings someone measured, before grazing and what was left after.
// Entered and shown in inches (Texas and New Mexico ranches), stored in cm.
const IN = 2.54;
const inches = (cm) => `${(cm / IN).toFixed(cm / IN < 10 ? 1 : 0)} in`;

function heightRows(app, p, id) {
  const now = app.state.ranch_time;
  const list = p.heights ?? [];
  const rows = [h("h2", {}, "Grass height")];
  if (!list.length) rows.push(h("p", { class: "muted" }, p.archived ? "No readings were kept." : "No readings yet."));
  else rows.push(h("div", { class: "list" }, list.map((x) => h("div", { class: "item" },
    h("span", { class: "title" }, inches(x.height_cm), x.residual_cm != null && h("span", { class: "muted" }, ` · ${inches(x.residual_cm)} left`)),
    h("span", { class: "sub" }, [when(x.measured_at), x.notes].filter(Boolean).join(" · ")),
    canManage() && !p.archived && h("span", { class: "end" }, h("button", { class: "ghost", "aria-label": "Delete this reading",
      onclick: async () => {
        if (!confirm(`Delete the ${inches(x.height_cm)} reading?`)) return;
        try { await api(`paddocks/${id}/heights/${x.id}`, undefined, "DELETE"); paddockSheet(app, id); } catch (e) { toast(e.message); }
      } }, "✕"))))));
  if (!viewOnly() && !p.archived) {
    const today = new Date(now * 1000).toLocaleDateString("en-CA", { timeZone: "America/Denver" });
    const tall = h("input", { type: "number", min: 0.1, max: 118, step: 0.5, inputmode: "decimal", placeholder: "inches", style: "width:6em", "aria-label": "Grass height, inches" });
    const left = h("input", { type: "number", min: 0, max: 118, step: 0.5, inputmode: "decimal", placeholder: "left", style: "width:6em", "aria-label": "Left after grazing, inches (optional)" });
    const day = h("input", { type: "date", value: today, max: today, "aria-label": "Measured on" });
    rows.push(h("div", { class: "row wrap" }, tall, left, day,
      h("button", { onclick: async () => {
        if (!(+tall.value > 0)) { toast("Enter the grass height in inches"); return; }
        try {
          await api(`paddocks/${id}/heights`, { height_cm: +tall.value * IN,
            residual_cm: left.value === "" ? null : +left.value * IN, measured_on: day.value || today });
          toast("Height saved"); paddockSheet(app, id);
        } catch (e) { toast(e.message); }
      } }, "Save height")),
      h("div", { class: "muted small" }, "Height before grazing, and what was left after if you measured it."));
  }
  return rows;
}
