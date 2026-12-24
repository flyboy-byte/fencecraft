// The alerts, herd and "more" tabs, and the animal sheet over the map.
import { ALERT_TITLES, FLAG, KINDS, LEARNED_HELP, ago, distance, miles, api, attentionReason, activeAnimal, hasRecentPosition, insideCount, choose, downloadRanchFile, h, icon, kind, fenceModeLabel, offFenceStatus, pulseAvailability, sandboxPage, toast, session, canManage, viewOnly, when, whenExact } from "./ui.js";
import { bars } from "./chart.js";
import { weeklyReport } from "./report.js";
import { moveFenceLabel, movePositionLabel, moveSummary, needsMoveCheck } from "./move.js";

const battery = (c) => c.batt === null ? "🔋 –" : `🔋${c.batt} %${c.flags & FLAG.charging ? " ⚡" : ""}`;

// "Since you last looked" (A6): what happened on the ranch since this phone last opened Alerts, in ranch time.
const LOOKED_KEY = `fencecraft-looked-${sandboxPage ? "mine" : "ranch"}`;
function lookedFrom(app) {
  const now = app.state.ranch_time;
  if (app.lookedFrom === undefined) {
    let t = null;
    try { t = Number(localStorage.getItem(LOOKED_KEY)) || null; } catch { /* private mode */ }
    app.lookedFrom = t && t < now ? t : now - 86400;  // first visit, or the sandbox was reset: the last day
  }
  try { localStorage.setItem(LOOKED_KEY, String(now)); } catch { /* private mode */ }
  return app.lookedFrom;
}

function summaryCard(app, animals, from) {
  const now = app.state.ranch_time;
  const sum = (k) => animals.reduce((n, a) => n + a[k], 0);
  const pulsed = animals.filter((a) => a.pulses > 0).sort((a, b) => b.pulses - a.pulses);
  const low = animals.filter((a) => a.batt_min !== null && a.batt_min < 20);
  const collars = app.state.collars.filter(activeAnimal);
  const count = (k) => collars.filter((c) => kind(c, now, app.state.report_interval_min) === k).length;
  const out = count("out"), quiet = count("quiet"), known = insideCount(collars, now, app.state.report_interval_min);
  const all = known.total > 0 && known.inside === known.total;
  const cow = (a, extra) => h("button", { class: "link", onclick: () => app.show(a.id) }, `${a.name}${extra}`);
  const line = (text, ...kids) => h("div", {}, text, ...kids);
  const fence = app.state.fence;
  const tile = (n, label) => h("div", { class: "tile" }, h("b", {}, n), h("span", {}, n === 1 ? label.replace(/s$/, "") : label));
  return h("section", { class: "card digest" },
    h("div", { class: "eyebrow" }, `Since you last looked · ${ago(from, now).replace(/ ago$/, "")}`),
    h("div", { class: "tiles" }, tile(sum("warnings"), "warnings"), tile(sum("pulses"), "pulses"),
      tile(sum("escapes"), "escapes"), tile((sum("distance_m") / 1609.344 / Math.max(collars.length, 1)).toFixed(1), "mi / cow")),
    pulsed.length > 0 && h("div", { class: "digest-row" }, h("span", { class: "muted" }, "Pulsed most"),
      h("div", { class: "chips" }, pulsed.slice(0, 8).map((a) => h("button", { onclick: () => app.show(a.id) },
        a.name, h("span", { class: "n" }, `×${a.pulses}`))))),
    low.length > 0 && h("div", { class: "digest-row" }, h("span", { class: "muted" }, "Battery under 20 %"),
      h("div", { class: "chips" }, low.slice(0, 8).map((a) => h("button", { onclick: () => app.show(a.id) },
        a.name, h("span", { class: "n" }, `${a.batt_min} %`))))),
    h("div", { class: `digest-now ${out ? "bad" : all ? "ok" : "warn"}` },
      h("span", {}, !known.total ? "No animals on fence" : out || quiet ? `Now ${out} outside, ${quiet} not heard` : all ? `Now all ${known.total} inside and heard`
        : `Now ${known.inside} of ${known.total} known to be inside`),
      fence?.current ? h("span", { class: "muted" }, `Fence: ${fence.current.name ?? fence.current.version}`) : ""));
}

// Red for the ones that mean an animal or the whole system is at risk now; amber for the rest.
const SEVERE = new Set(["escape", "escape_at_line", "outside_fence", "stim_fault", "misfire", "many_pulses", "base_offline", "radio_offline",
  "herd_silent", "overtemp"]);
const ALERT_ICON = { escape: "out", escape_at_line: "out", outside_fence: "out", low_battery: "battery", collar_silent: "signal", gps_lost: "signal", base_offline: "ranch", radio_offline: "ranch",
  herd_silent: "herd", move_waiting: "herd", rotation_waiting: "fence", fence_behind: "fence", behind_line: "fence" };

// Many alerts of one kind (a herd walking out gives one per cow): one group, newest three shown, the rest a tap away.
function groupedAlerts(app, open, row) {
  const byType = new Map();
  for (const a of open) byType.set(a.type, [...(byType.get(a.type) ?? []), a]);
  app.alertsOpen ??= new Set();
  return [...byType].map(([type, items]) => {
    const all = items.length <= 4 || app.alertsOpen.has(type);
    return h("div", { class: "list" },
      items.length > 1 && h("div", { class: "list-head" }, h("b", {}, ALERT_TITLES[type] ?? type),
        h("span", { class: "tag" }, items.length)),
      (all ? items : items.slice(0, 3)).map((a) => row(a, items.length > 1)),
      !all && h("button", { class: "item more", onclick: () => { app.alertsOpen.add(type); app.refresh(true); } },
        `Show all ${items.length}`));
  });
}

// Where each alert stands for the phone (Codex #76); "off" (no phone push set up) and "sent" say nothing.
const PHONE = { muted: " · not sent to phones (switched off)", unsent: " · cleared before it reached phones", failed: " · couldn't reach phones", retrying: " · sending to phones…" };

export async function alertsView(app) {
  const from = lookedFrom(app);
  const hours = Math.min(Math.max((app.state.ranch_time - from) / 3600, 1), 744);
  const [list, animals] = await Promise.all([api("alerts"), api(`stats/animals?hours=${hours.toFixed(2)}`).catch(() => null)]);
  const open = list.filter((a) => !a.cleared && !a.acked);
  const now = app.state.ranch_time;
  const row = (a, grouped = false) => {
    const done = a.cleared || a.acked;
    const tone = done ? "" : SEVERE.has(a.type) ? "bad" : "warn";
    return h("div", { class: `item alert${done ? " done" : ""}` },
      h("span", { class: `lead tag ${tone}` }, icon(ALERT_ICON[a.type] ?? "alerts")),
      h("span", { class: "title" }, grouped ? a.message : ALERT_TITLES[a.type] ?? a.type),
      h("span", { class: "sub" }, `${grouped ? "" : `${a.message} · `}${ago(a.t, now)}${a.cleared ? " · resolved" : a.acked ? " · seen" : ""}${PHONE[a.phone] ?? ""}`),
      h("span", { class: "end" },
        a.collar_id !== null && h("button", { class: "ghost", "aria-label": `Show ${a.message} on the map`,
          onclick: () => app.show(a.collar_id) }, "Map"),
        !viewOnly() && !done && h("button", { onclick: async () => {
          await api(`alerts/${a.id}/ack`, {});
          app.refresh(true);
        } }, "Seen")));
  };
  const rest = list.filter((a) => a.cleared || a.acked);
  return [
    animals && summaryCard(app, animals, from),
    h("h2", {}, open.length ? `${open.length} to look at` : "Nothing needs you"),
    ...groupedAlerts(app, open, row),
    rest.length > 0 && h("h2", {}, "Earlier"),
    rest.length > 0 && h("div", { class: "list" }, rest.slice(0, 50).map((a) => row(a))),
  ];
}

// Has she learned the fence? (engine/learning.py; the rule's words are LEARNED_HELP in ui.js.)
const LEARN = { learned: ["Learned the fence", "#3c8a3c"], learned_before: ["Learned (no warnings this week)", "#6f9f6f"],
  learning: ["Still learning", "#d08a1e"], too_few: ["Too few warnings to tell", "#8a8a8a"] };

// Training week (PLAN B1, engine/training.py): settle on sound only, then full cues; who has met the sound and the pulse.
function trainingCard(app) {
  const tr = app.state.training, now = app.state.ranch_time;
  const go = (path, ask) => async () => {
    if (ask && !confirm(ask)) return;
    try { await api(path, {}); app.refresh(true); } catch (e) { toast(e.message); }
  };
  if (!tr || tr.state !== "running") {
    const last = tr && h("p", { class: "muted small" }, `${tr.state === "done" ? "Last training finished" : "Last training stopped"} `
      + `${when(tr.ended)}: ${tr.heard} of ${tr.total} heard the sound, ${tr.felt} felt a pulse.`);
    if (!canManage()) return last ? h("section", { class: "card" }, h("div", { class: "eyebrow" }, "Training week"), last) : null;
    return h("section", { class: "card training" },
      h("div", { class: "row", style: "margin:0" }, h("div", { class: "grow" }, h("div", { class: "eyebrow" }, "New herd?"),
        h("h2", { class: "card-title" }, "Training week")),
      h("button", { disabled: app.snapshotStale || app.sandboxWaiting(), onclick: go("training/start", "Start a training week? The first day starts after collars confirm sound-only mode. "
        + "Use a small paddock with a real fence behind the virtual one.") },
      "Start")),
      h("p", { class: "muted small" }, "Seven days: a day of sound only, then each cow meets the pulse and learns to turn "
        + "on the sound. The app tracks who has heard and felt it."),
      last);
  }
  const priorDays = tr.phases.slice(0, tr.phase).reduce((days, phase) => days + phase.days, 0);
  const phaseDay = tr.phase_started == null ? 1 : Math.max(1, Math.floor((now - tr.phase_started) / 86400) + 1);
  const day = priorDays + Math.min(phaseDay, tr.phases[tr.phase]?.days ?? 1);
  const ph = tr.phases[tr.phase] ?? tr.phases.at(-1);
  const controlsLocked = app.snapshotStale || app.sandboxWaiting();
  const behind = tr.cows.filter((c) => !c.heard || (tr.phase > 0 && !c.felt));
  // Per cow, since full cues began: counts, not a ranking (Codex #75: reports don't say how each warning ended).
  const cued = tr.cows.filter((c) => c.cue_warnings > 0 || c.cue_warnings_unsure > 0 || (tr.phase > 0 && c.pulses > 0));
  const meter = (n, label) => h("div", { class: "meter" }, h("div", { class: "row", style: "margin:0" },
    h("span", { class: "grow" }, label), h("b", {}, `${n} of ${tr.total}`)),
  h("div", { class: "bar" }, h("i", { style: `flex:${n};background:var(--accent)` }), h("i", { style: `flex:${tr.total - n}` })));
  return h("section", { class: "card training" },
    h("div", { class: "row", style: "margin:0" }, h("div", { class: "grow" },
      h("div", { class: "eyebrow" }, tr.delivery_pending ? "Training" : `Training · day ${day} of 7`),
      h("h2", { class: "card-title" }, tr.delivery_pending ? "Waiting for collars" : ph.name[0].toUpperCase() + ph.name.slice(1))),
    canManage() && h("button", { class: "small ghost bad", disabled: controlsLocked, onclick: go("training/stop", "Stop training? The previous training setting will be sent again.") }, "Stop")),
    h("ol", { class: "phases" }, tr.phases.map((p, i) => h("li", { class: i < tr.phase ? "done" : i === tr.phase ? "now" : "" },
      h("span", {}, p.name), h("small", {}, `${p.days} d`)))),
    tr.delivery_pending ? [
      h("p", { class: "muted small" }, `The ${ph.name} clock starts when all enrolled collars confirm. Individual collars can apply the setting sooner.`),
      tr.pending_collars.length > 0 && h("div", { class: "chips" },
        tr.pending_collars.map((c) => h("button", { onclick: () => app.show(c.id) }, c.name))),
    ] : h("p", { class: "muted small" }, ph.what + (tr.phase_end ? ` · next phase ${when(tr.phase_end)}` : "")),
    meter(tr.heard, "Heard the sound"),
    meter(tr.felt, tr.phase === 0 ? "Felt a pulse (from day 2)" : "Felt a pulse"),
    behind.length > 0 && tr.phase > 0 && h("div", { class: "digest-row" }, h("span", { class: "muted" }, "Still to meet both"),
      h("div", { class: "chips" }, behind.slice(0, 12).map((c) => h("button", { onclick: () => app.show(c.id) }, c.name,
        h("span", { class: "n" }, !c.heard ? "no sound" : "no pulse"))))),
    cued.length > 0 && h("details", {}, h("summary", {}, "Warnings and pulses, cow by cow"),
      h("p", { class: "muted small" }, "Counts each collar has reported since full cues began (from when the last collar "
        + "confirmed them). Reports don't link a warning to how it ended, so these are counts, not proof she turned back. "
        + "\"Uncertain interval\": the report also covers sound-only time, or time when another collar was on her."),
      h("div", { class: "chips" }, cued.map((c) => h("button", { onclick: () => app.show(c.id) }, c.name,
        h("span", { class: "n" }, `${c.cue_warnings} warned, ${c.pulses} pulsed`
          + (c.cue_warnings_unsure ? `, ${c.cue_warnings_unsure} in uncertain intervals` : "")))))));
}

// Groups with their own fence (A4). Choosing members: tap animals in the list, then Save.
function groupsCard(app) {
  const groups = app.state.groups ?? [];
  const ge = app.groupEdit;
  if (ge) {
    return h("div", { class: "card" },
      h("b", {}, `Choose the animals in ${ge.name}`), h("div", { class: "muted" }, `${ge.chosen.size} chosen · tap animals below`),
      h("div", { class: "row" },
        h("button", { class: "primary", onclick: async () => {
          try { await api(`groups/${ge.id}`, { collars: [...ge.chosen] }); app.groupEdit = null; toast("Group saved");
            app.refresh(true); } catch (e) { toast(e.message); } } }, "Save"),
        h("button", { onclick: () => { app.groupEdit = null; app.refresh(true); } }, "Cancel")));
  }
  const fenceName = (v) => (app.state.fence?.own ?? []).find((f) => f.version === v)?.name;
  return h("div", { class: "card" },
    h("div", { class: "row", style: "margin:0" }, h("b", { class: "grow" }, "Groups"),
      canManage() && h("button", { onclick: async () => {
        const name = prompt("Name for the group (e.g. Heifers, Sick pen)");
        if (!name?.trim()) return;
        try {
          const g = await api("groups", { name: name.trim().slice(0, 40) });
          app.groupEdit = { id: g.id, name: g.name, chosen: new Set() };
          app.refresh(true);
        } catch (e) { toast(e.message); }
      } }, "+ New group")),
    !groups.length && h("div", { class: "muted" }, "Split the herd so a group can graze its own paddock: heifers, a sick pen, bulls."),
    ...groups.map((g) => h("div", { class: "row" },
      h("span", { class: "dot", style: `background:${g.color}` }),
      h("span", { class: "grow" }, h("b", {}, g.name), h("span", { class: "muted" },
        ` · ${g.count} animal${g.count === 1 ? "" : "s"} · ${g.fence_version ? fenceName(g.fence_version) ?? `fence ${g.fence_version}` : "on the herd fence"}`)),
      canManage() && h("button", { onclick: () => {
        app.groupEdit = { id: g.id, name: g.name,
          chosen: new Set(app.state.collars.filter((c) => c.group_id === g.id).map((c) => c.id)) };
        app.refresh(true);
      } }, "Animals"),
      canManage() && h("button", { onclick: async () => {
        if (!confirm(`Delete ${g.name}? Its animals go back on the herd fence.`)) return;
        try { await api(`groups/${g.id}`, undefined, "DELETE"); app.refresh(true); } catch (e) { toast(e.message); }
      } }, "Delete"))),
    groups.length > 0 && h("div", { class: "muted" }, "Put a group in a paddock from the Fence tab. Move herd moves the cows not in a group; groups stay on their own fence."));
}

// A fence by its name, as the rancher made it (audit 2026-12-02: the cow sheet showed a bare version number).
function fenceLabel(f, v) {
  if (!v) return "none";
  const named = [f?.current, f?.next, ...(f?.own ?? [])].find((x) => x?.version === v);
  return named ? named.name || "herd fence" : `fence ${v}`;
}

function currentMove(state) {
  return state.move?.state === "running" ? state.move : null;
}

function herdMoveCard(app, plan, count, showChecks) {
  if (!plan) return null;
  return h("section", {class: "card herd-move"},
    h("h2", {class: "card-title"}, `Move to ${plan.name}`),
    h("p", {class: "muted small"}, app.snapshotStale || app.sandboxWaiting() ? "Last known move" : moveSummary(plan)),
    h("div", {class: "row"},
      h("button", {onclick: () => app.setTab("fence")}, "Open move"),
      plan.stage !== "opening" && h("button", {"aria-pressed": String(showChecks), onclick: () => {
        app.moveFilter = !showChecks;
        app.herdFilter = app.learnFilter = app.filter = "";
        app.refresh(true);
      }}, showChecks ? "Show all cattle" : `Cows to check (${count})`)));
}

function cowMoveCard(app, c) {
  const plan = currentMove(app.state);
  if (!plan) return null;
  const cow = plan.cows.find((entry) => entry.id === c.id);
  const progress = !cow ? "Outside this move's roster" : plan.stage === "opening" ? moveSummary(plan)
    : [movePositionLabel(cow), moveFenceLabel(plan, cow)].filter(Boolean).join(" · ");
  return h("section", {class: "card herd-move"},
    h("h2", {class: "card-title"}, `Move to ${plan.name}`),
    h("p", {class: "muted small"}, progress),
    h("button", {onclick: () => app.setTab("fence")}, "Open move"));
}

// Check against the operator's list, including IDs the engine has never seen.
export function checkIds(text) {
  const parts = text.trim().split(/[\s,]+/);
  const ids = parts.map(Number);
  if (ids.length > 100 || parts.some((x, i) => !/^\d+$/.test(x) || ids[i] < 1 || ids[i] >= 0xffffffff))
    throw new Error("Enter up to 100 numeric collar IDs separated by spaces or commas.");
  if (new Set(ids).size !== ids.length) throw new Error("Each collar ID must be different.");
  return ids;
}

export function checkCollars(state, ids, since) {
  const now = state.ranch_time;
  const fresh = t => Number.isFinite(t) && t > since && t <= now && now - t <= 180 * (state.report_interval_min || 10);
  const herd = new Map(state.collars.map(c => [c.id, c]));
  return ids.map(id => {
    const c = herd.get(id);
    if (!c) return {id, note: "Never heard. Check ID, power and radio setup."};
    if (c.retired || c.spare) return {id, note: c.retired ? "Retired" : "Assigned as a spare"};
    const heard = fresh(c.last_rx);
    const report = heard && fresh(c.last_status);
    const fix = report && c.last_fix === c.last_status && Boolean(c.flags & FLAG.gps)
      && Number.isFinite(c.lat) && Number.isFinite(c.lon);
    const target = c.own_fence ?? state.fence?.current?.version;
    const off = c.fence_off_at != null;
    const matched = report && !off && !!target && c.fence_running === target;
    const note = !heard ? "Waiting for radio contact" : !report ? "Heard. Waiting for a status report"
      : !fix ? "Status received. Waiting for GPS" : off ? "Taken off fencing"
      : !target ? "GPS received. No active fence assigned"
      : !matched ? "Waiting for fence " + target : "Reporting fence " + target;
    return {id, name: c.name, heard, report, fix, matched, note, batt: report ? c.batt : null,
      rssi: heard ? c.rssi : null, version: report ? c.fence_running : null};
  });
}

export function collarCheck(app) {
  const dialog = h("dialog", {class: "choose", "aria-label": "Check collars"});
  const entry = h("input", {placeholder: "1001 1002 1003 1004 1005", "aria-label": "Expected collar IDs",
    autocomplete: "off", style: {width: "100%", boxSizing: "border-box"}});
  const output = h("div", {});
  const message = h("p", {role: "status"});
  let ids, since, last;
  const update = () => {
    if (!ids) return;
    const s = app.state;
    if (app.snapshotStale || !s || !app.snapshotAt || Date.now() - app.snapshotAt > 20000) {
      message.textContent = "Updates paused. Reconnect for current reports.";
      output.replaceChildren();
      last = null;
      return;
    }
    if (s.ranch_time < since) {
      message.textContent = "Ranch clock changed. Start a new check.";
      output.replaceChildren();
      ids = null;
      return;
    }
    if (last === s) return;
    last = s;
    const results = checkCollars(s, ids, since);
    const count = key => results.filter(x => x[key]).length + "/" + ids.length;
    const b = s.base;
    message.textContent = count("report") + " reporting · " + count("fix") + " GPS · " + count("matched") + " on current fence";
    const next = s.fence?.next;
    const delivery = s.fence?.delivery;
    const upcoming = next && delivery?.version === next.version;
    output.replaceChildren(
      (!b?.online || !b.radio_connected || s.bases?.some(x => x.downlink_ok === false)) ?
        h("p", {class: "warn"}, "Check base connectivity, radio and fence updates.") : "",
      next ? h("div", {class: "card"},
        h("b", {}, "Scheduled fence " + next.version),
        h("p", {}, upcoming ? "Whole herd target · " + delivery.stored + " stored · " + delivery.running
          + " running · " + delivery.waiting + " waiting" : "Check delivery before the scheduled change."),
        upcoming && h("button", {onclick: () => {
          dialog.close();
          app.openDelivery(next.version);
        }}, "See delivery by collar")) : "",
      ...results.map(x => h("div", {class: "card"},
        h("b", {}, "#" + x.id + (x.name && x.name !== "#" + x.id ? " · " + x.name : "")),
        h("div", {class: x.matched && x.fix ? "" : "warn"}, x.note),
        h("div", {class: "small muted"}, [x.batt != null && x.batt + "% battery", x.rssi != null && x.rssi + " dBm",
          x.version != null && "Fence " + x.version].filter(Boolean).join(" · ")))));
  };
  const begin = () => {
    try {
      if (app.snapshotStale || !app.state || !app.snapshotAt || Date.now() - app.snapshotAt > 20000)
        throw new Error("Reconnect to start a check.");
      ids = checkIds(entry.value);
      since = app.state.ranch_time;
      last = null;
      update();
    } catch (e) { ids = null; output.replaceChildren(); message.textContent = e.message; }
  };
  entry.oninput = () => { ids = null; message.textContent = ""; output.replaceChildren(); };
  dialog.append(h("h2", {}, "Check collars"), h("p", {}, "Enter the IDs on the collars. Only new reports after you start count."),
    entry, h("div", {class: "row"}, h("button", {onclick: begin}, "Start check"),
      h("button", {onclick: () => dialog.close()}, "Close")),
    h("p", {class: "muted small"}, "Allow up to three report intervals. This checks communication only. It sends no commands and cannot verify containment."),
    message, output);
  const timer = setInterval(update, 1000);
  dialog.onclose = () => { clearInterval(timer); dialog.remove(); };
  document.body.append(dialog);
  dialog.showModal();
}

function positionLabel(c, now, interval) {
  if (c.last_fix == null) return "No position received";
  const age = ago(c.last_fix, now);
  return hasRecentPosition(c, now, interval) ? age : `Last known ${age}`;
}

function reportedSpeed(c, now, interval) {
  if (c.speed == null || c.last_fix !== c.last_status || !hasRecentPosition(c, now, interval)) return "Unavailable";
  return `${(c.speed * 2.237).toFixed(1)} mph`;
}

const COW_DRILLS = [
  ["gps_off", "Block GPS for 1 h"], ["reset", "Restart collar"],
  ["collar_off", "Drop collar"], ["refit", "Refit collar"],
  ["dead", "Collar dies"], ["spare", "Fit a spare collar"],
];

function cowSimulationCard(app, c) {
  if (!sandboxPage || c.retired) return null;
  const data = app.movement, behavior = data?.cows?.[c.id];
  const recent = (data?.drills_recent ?? []).findLast((drill) => drill.collar_id === c.id);
  if (!behavior && recent?.kind === "spare") {  // O59: the cow wears the spare now; say which, until it's moved over
    return h("section", {class: "card cow-simulation"}, h("h2", {class: "card-title"}, "Simulated cow"),
      h("p", {}, `${recent.what} · ${when(recent.t)}`));
  }
  if (!behavior) return null;
  const waiting = (data.drills_pending ?? []).filter((drill) => drill.collar_id === c.id);
  const stale = app.snapshotStale || app.sandboxWaiting();
  const queue = async (kind, button) => {
    if (app.snapshotStale || app.sandboxWaiting() || app.drillInFlight) return;
    app.drillInFlight = true;
    button.disabled = true;
    try {
      await api("sandbox/drill", {kind, collar_id: c.id});
      toast(`Drill queued for ${c.name}`);
      await app.refresh(true);
    } catch (error) {
      toast(error.message);
    } finally {
      app.drillInFlight = false;
      button.disabled = false;
    }
  };
  return h("section", {class: "card cow-simulation"},
    h("h2", {class: "card-title"}, "Simulated cow"),
    h("p", {}, `${behavior[0].replaceAll("_", " ")} · ${behavior[1]}`),
    h("p", {class: "muted small"}, `${stale ? "Last snapshot" : "Model snapshot"} ${when(data.ranch_time)}`),
    waiting.length > 0 && h("p", {role: "status"}, `${waiting.length} drill${waiting.length === 1 ? "" : "s"} queued`),
    recent && h("p", {class: recent.applied ? "muted small" : "warn"}, `${recent.what} · ${when(recent.t)}`),
    !viewOnly() && h("details", {open: app.openCowDrills === c.id, ontoggle: (e) => {
      if (e.target.isConnected) app.openCowDrills = e.target.open ? c.id : null;
    }}, h("summary", {}, "Try a collar drill"),
    h("div", {class: "row"}, COW_DRILLS.map(([kind, label]) => h("button", {
      disabled: stale || waiting.some((drill) => drill.kind === kind),
      onclick: (e) => queue(kind, e.currentTarget),
    }, label)))));
}

// Keep battery checks independent of the primary status. An outside or silent collar may also need a swap.
export function needsBatteryCheck(c) {
  return !c.retired && !c.spare && (Boolean(c.flags & FLAG.lowBatt)
    || (Number.isFinite(c.batt) && c.batt >= 0 && c.batt < 20));
}

export function herdView(app, simulationCard = null) {
  const batteryRound = app.herdFilter === "battery";
  const { collars, ranch_time: now, report_interval_min: interval, fence } = app.state;
  const order = { out: 0, attention: 1, quiet: 2, gps: 3, nofence: 3, status: 3, stale: 3, unknown: 3, cued: 4, ok: 5, off: 6 };
  const move = currentMove(app.state);
  const moveChecks = new Set(move?.cows.filter((cow) => needsMoveCheck(move, cow)).map((cow) => cow.id));
  const showChecks = Boolean(app.moveFilter && move && move.stage !== "opening");
  const showTools = !showChecks && !batteryRound;
  const rows = collars.filter(activeAnimal)
    .map((c) => ({ ...c, k: kind(c, now, interval) }))
    .filter((c) => app.herdFilter === "position" ? !hasRecentPosition(c, now, interval)
      : batteryRound ? needsBatteryCheck(c) : !app.herdFilter || c.k === app.herdFilter)
    .filter((c) => !app.learnFilter || c.learning?.status === app.learnFilter)
    .filter((c) => !showChecks || moveChecks.has(c.id))
    .sort((a, b) => (batteryRound ? (a.batt ?? 101) - (b.batt ?? 101) : 0)
      || order[a.k] - order[b.k] || a.name.localeCompare(b.name, undefined, { numeric: true }));
  // A cow with a fence of her own is measured against that one.
  const behind = (c) => fence?.current && c.fence_running !== (c.own_fence ?? fence.current.version);
  const retired = collars.filter((c) => c.retired);
  const spares = collars.filter((c) => !c.retired && c.spare);
  const live = collars.filter(activeAnimal);
  const lowCount = live.filter(needsBatteryCheck).length;
  const overdue = live.filter((c) => !hasRecentPosition(c, now, interval)).length;
  const kinds = live.reduce((m, c) => { const k = kind(c, now, interval); m[k] = (m[k] ?? 0) + 1; return m; }, {});
  const chip = (on, label, n, onclick, color) => h("button", { class: on ? "on" : "", onclick },
    color && h("span", { class: "dot", style: `background:${color}` }), label, h("span", { class: "n" }, n));
  const statusChips = ["out", "attention", "quiet", "cued", "gps", "nofence", "status", "stale", "unknown", "off", "ok"].filter((k) => kinds[k])
    .map((k) => chip(app.herdFilter === k, KINDS[k].label, kinds[k], () => app.openHerd(app.herdFilter === k ? "" : k), KINDS[k].color));
  const learnChips = Object.entries(LEARN).map(([key, [label, color]]) => [key, label, color,
    live.filter((c) => c.learning?.status === key).length]).filter(([, , , n]) => n > 0)
    .map(([key, label, color, n]) => chip(app.learnFilter === key, label, n, () => {
      app.learnFilter = app.learnFilter === key ? "" : key; app.refresh(true); }, color));
  const tone = { out: "bad", attention: "check", cued: "warn", ok: "ok" };
  const list = h("div", { class: "list" }, rows.map((c) => {
    const group = c.group_id && (app.state.groups ?? []).find((g) => g.id === c.group_id);
    const chosen = app.groupEdit?.chosen.has(c.id);
    const checkBattery = batteryRound && c.k === "ok";
    return h("button", { class: `item${chosen ? " on" : ""}`, "aria-pressed": app.groupEdit ? String(chosen) : null,
      onclick: () => {
        const ge = app.groupEdit;
        if (!ge) return app.show(c.id);
        if (ge.chosen.has(c.id)) ge.chosen.delete(c.id); else ge.chosen.add(c.id);
        app.refresh(true);
      } },
    app.groupEdit ? h("span", { class: `lead pick${chosen ? " on" : ""}` }, chosen ? "✓" : "")
      : h("span", { class: "lead status", style: `--c:${KINDS[c.k].color}` }),
    h("span", { class: "title" }, c.name, c.tag && h("span", { class: "muted" }, ` · ${c.tag}`),
      group && h("span", { class: "group", style: `--g:${group.color}` }, group.name)),
    h("span", { class: "sub" }, [battery(c), !hasRecentPosition(c, now, interval) && positionLabel(c, now, interval),
      c.pulses_24h ? `${c.pulses_24h} pulse${c.pulses_24h === 1 ? "" : "s"} today` : c.warnings_24h ? `${c.warnings_24h} warning${c.warnings_24h === 1 ? "" : "s"} today` : "",
      c.learning?.status === "learning" ? "still learning" : "", behind(c) && "old fence",
      moveChecks.has(c.id) && "move needs a check", ago(c.last_rx, now),
      // Sandbox only: what the simulated cow is really doing (#99). Not something a collar can know.
      app.movement?.cows?.[c.id] && `sim: ${app.movement.cows[c.id][0].replaceAll("_", " ")}`]
      .filter(Boolean).join(" · ")),
    h("span", { class: "end" }, h("span", { class: `tag ${checkBattery ? "check" : tone[c.k] ?? ""}` }, checkBattery ? "Battery" : c.k === "off" ? fenceModeLabel(c) : KINDS[c.k].label), icon("chev", "chev")));
  }));
  const empty = h("p", {class: "muted"});
  function filterRows() {
    // Search the loaded snapshot without replacing the focused input or waiting for the network.
    const want = app.filter.toLowerCase();
    let shown = 0;
    rows.forEach((c, index) => {
      const matches = `${c.name} ${c.tag ?? ""} ${c.id}`.toLowerCase().includes(want);
      list.children[index].hidden = !matches;
      if (matches) shown++;
    });
    list.hidden = shown === 0;
    empty.hidden = shown > 0;
    empty.textContent = showChecks && !moveChecks.size ? "No cows need a move check."
      : showChecks || app.herdFilter || app.filter || app.learnFilter ? "No animals match." : "No collars heard yet.";
  }
  filterRows();
  return [
    herdMoveCard(app, move, moveChecks.size, showChecks),
    !showChecks && !app.groupEdit && h("button", {class: "small", onclick: () => collarCheck(app)}, "Check collars"),
    h("div", { class: "row" }, h("input", { class: "grow", type: "search", placeholder: "Find an animal",
      "aria-label": "Find an animal", value: app.filter, oninput: (e) => {
        app.filter = e.target.value;
        filterRows();
      } })),
    h("div", { class: "chips", role: "toolbar", "aria-label": "Filter the herd" },
      chip(!app.herdFilter && !app.learnFilter && !showChecks, "All", live.length, () => { app.learnFilter = ""; app.openHerd(""); }),
      (lowCount > 0 || batteryRound) && chip(batteryRound, "Low battery", lowCount, () => {
        app.learnFilter = "";
        app.openHerd(batteryRound ? "" : "battery");
      }),
      statusChips, (overdue > 0 || app.herdFilter === "position") && chip(app.herdFilter === "position",
        "No recent position", overdue, () => app.openHerd(app.herdFilter === "position" ? "" : "position")),
      learnChips.length > 0 && h("span", { class: "chips-gap" }), learnChips),
    batteryRound && h("p", { class: "muted" }, "Last reading below 20% or a low battery flag. Check the time last heard. Unknown readings with a flag appear last."),
    showTools && simulationCard,
    showTools && trainingCard(app),
    showTools && groupsCard(app),
    showTools && chuteCard(app),
    empty, list,
    showTools && spares.length > 0 && h("h2", {}, "Spares"),
    showTools && spares.length > 0 && h("div", { class: "list" }, spares.map((c) => h("button", { class: "item", onclick: () => app.show(c.id) },
      h("span", { class: "lead status", style: "--c:var(--faint)" }), h("span", { class: "title" }, c.name),
      h("span", { class: "sub" }, `spare · heard ${ago(c.last_rx, now)}`)))),
    showTools && retired.length > 0 && h("h2", {}, "Retired"),
    showTools && retired.length > 0 && h("div", { class: "list" }, retired.map((c) => h("button", { class: "item", onclick: () => app.show(c.id) },
      h("span", { class: "lead status", style: "--c:var(--faint)" }), h("span", { class: "title" }, c.name), h("span", { class: "sub" }, leftLabel(c))))),
  ];
}

// B5 (Monil audit): a cow outside gets a short what-to-do, from how the collar behaves. Two different cases, and the
// card must say which (2026-12-10: it said "stays quiet" for both, but an escaped cow is guided home, #112):
// state 3 she went out through the fence; state 4 the fence switched on while she was already outside.
function escapeCard(app, c) {
  const seen = c.last_fix ? ago(c.last_fix, c.ranch_time) : "never";
  const switched = c.state === 4;
  const collar = switched
    ? "The fence switched on while she was outside. Her collar sounds (never pulses) while she walks further out, and "
      + "goes quiet the moment she turns back or stops; after 30 minutes it stops helping. Walking her in costs her nothing."
    : "Her collar helps while she is out: it sounds while she walks further out, goes quiet the moment she turns back "
      + "or stops, and may pulse (a few times an escape, only after the sound). After 30 minutes out it stops "
      + "helping. If you walk her in, expect it to cue her if she heads the wrong way.";
  return h("section", { class: "card escape" },
    h("div", { class: "eyebrow bad" }, switched ? "Outside the new fence" : "Outside the fence"),
    h("ol", { class: "todo" },
      h("li", {}, h("b", {}, "Find her. "), `Last position ${seen}; the track on the map shows where she went out.`),
      h("li", {}, h("b", {}, "Check that stretch. "), "Water or feed on the far side, a gap, a gate left open, "
        + "the herd moved off without her."),
      h("li", {}, h("b", {}, "Walk her back in. "), collar),
      h("li", {}, h("b", {}, "If she keeps going out, "), "move the fence to include what she is after, or take her ",
        h("b", {}, "Off fence"), " below until you can deal with her.")));
}

function pulseCard(app, c) {
  const [state, why, todo] = pulseAvailability(c, app.state.ranch_time, app.state.report_interval_min || 10);
  return h("div", { class: "card" }, h("b", {}, `Pulse: ${state.toLowerCase()}`),
    h("div", { class: "muted" }, [why, todo].filter(Boolean).join(". ")));
}

// Off fence / Back on (#106): before the trailer, the barn or the vet. Her collar drops its fence at her next report
// and goes quiet (no sound, no pulse) but keeps reporting where she is. Back on gives her the fence she'd have had.
// A spare on the shelf (audit #123 F1): off fence, quiet and outside the herd until Swap collar puts it on a cow.
// Offered only for a collar with no name, tag or group; the engine refuses one with any animal record.
function spareCard(app, c) {
  const set = (v) => async () => {
    try { await api(`collars/${c.id}`, { spare: v }); toast(v ? "Marked as a spare" : "Not a spare: it joins the herd");
      app.refresh(true); animalSheet(app, c.id); }
    catch (e) { toast(e.message); }
  };
  return h("div", { class: "card" },
    h("div", { class: "row", style: "margin:0" },
      h("div", { class: "grow" }, h("b", {}, c.spare ? "Spare on the shelf" : "Blank collar"),
        h("div", { class: "muted" }, c.spare ? "Kept off fence and out of the herd until you put it on a cow with Swap collar."
          : "On the shelf, not on a cow? Mark it as a spare so it stays quiet and out of the herd.")),
      canManage() && h("button", { onclick: set(!c.spare) }, c.spare ? "Not a spare" : "Mark as spare")));
}

function offFenceCard(app, c) {
  const off = c.fence_off_at != null, st = offFenceStatus(c);
  const set = (v) => async () => {
    try { await api(`collars/${c.id}`, { off_fence: v }); toast(v ? "Off fence: her collar goes quiet at its next "
      + "report" : "Back on: her fence goes out at her next report"); app.refresh(true); animalSheet(app, c.id); }
    catch (e) { toast(e.message); }
  };
  return h("div", { class: "card" },
    h("div", { class: "row", style: "margin:0" },
      h("div", { class: "grow" }, h("b", {}, { off: "Off fence", going_off: "Taking her off fence",
        going_on: "Putting her back on", on: "On the fence" }[st]),
        h("div", { class: "muted" }, {
          off: `Off fence since ${when(c.fence_off_at)}. No sound, no pulse; still reporting where she is.`,
          going_off: c.last_status >= c.fence_off_at && (c.flags & FLAG.offUnsaved)
            ? "Her collar couldn't save Off fence. A restart can bring the fence back. Waiting for a saved confirmation."
            : `Waiting for her collar (sent ${when(c.fence_off_at)}). Until it hears, her old fence still cues her.`,
          going_on: `Waiting for her collar to run her fence (sent ${when(c.fence_on_at)}).`,
          on: "Trailer, barn or vet? Take her off first so her collar stays quiet.",
        }[st])),
      canManage() && h("button", { onclick: set(!off) }, off ? "Back on" : "Off fence")));
}

// Sandbox only (E4): what this collar is really doing, straight from the simulator, next to what the app heard over
// the radio. A real ranch can't see this; it shows what the app is working from.
// The collar's own cue state, in collar words (STATES describes the animal).
const CUE_NAMES = ["Quiet, inside its fence", "Sounding a warning", "Pulsing", "Escaped (stopped cueing)",
  "Outside a new fence (not cued)", "Safe mode (no cues)"];
const FAULT_NAMES = { gps_off: "GPS blocked", pulse_fault: "pulse board broken", muddy_panel: "muddy panel",
  failing_battery: "battery failing", dead: "collar dead (no reports)" };
export function collarTruth(truth, id) {
  const t = truth?.collars?.[id];
  if (!t) return null;
  const line = t.margin_m >= 0 ? `${distance(t.margin_m)} inside its line` : `${distance(-t.margin_m)} past its line`;
  return h("div", { class: "card" },
    h("b", {}, "Inside the collar right now"),
    h("div", { class: "muted" }, "Straight from the simulator. The app only knows what the collar last reported."),
    h("div", {}, [t.on_cow ? null : "Off her cow, lying in the grass",
      `${CUE_NAMES[t.state] ?? "–"}${t.sound && t.state !== 1 ? ", sounding" : ""}`, `battery ${t.battery} %`,
      t.gps ? "GPS on" : "GPS asleep", t.fence ? `fence ${t.fence}, ${line}` : "no fence",
      `${distance(t.base_m)} from the base${truth.base_off ? " (base unplugged)" : ""}`,
      `${t.warnings} warnings, ${t.pulses} pulses since the collar started`,
      ...t.faults.map((f) => `fault: ${FAULT_NAMES[f] ?? f}`)].filter(Boolean).join(" · ")),
    t.power && h("div", {}, `Cell totals: ${t.power.used_mah} mAh used · ${t.power.solar_mah} mAh solar`
      + (t.power.leak_ma > 0 ? ` · ${t.power.leak_ma} mA extra drain` : "")),
    t.power && h("div", { class: "muted" }, "Cell totals survive simulator restarts."));
}

const TRACKS = [[6, "6 h"], [24, "1 day"], [72, "3 days"], [168, "1 week"], [744, "31 days"]];

// The pulses of the animal on the sheet, as last loaded: the map's taps look them up here.
let sheetShocks = [];
const fenceCache = new Map();

const shockMarks = (app) => app.map.shocks(sheetShocks.map((p) => ({ ...p, big: p.t === app.shock })));

// One shock: mark it, say when, and draw the fence that was in force then.
export async function showShock(app, key) {
  const p = sheetShocks[key];
  if (!p) return;
  app.shock = p.t;
  shockMarks(app);
  for (const row of app.sheet.querySelectorAll(".shock")) row.classList.toggle("on", Number(row.dataset.t) === p.t);
  if (p.lat === null) { app.map.note(null); toast("The collar had no position for that one"); }
  else {
    app.map.note([p.lon, p.lat], `Shocked ${whenExact(p.t)}`);
    app.map.reveal([p.lon, p.lat], app.sheet.offsetHeight, 17);
  }
  let fence = null;
  if (p.fence !== null) {
    const key = `${p.fence}`;
    try {
      if (!fenceCache.has(key)) fenceCache.set(key, await api(`fences/${p.fence}`));
      fence = fenceCache.get(key);
    } catch { /* the mark still shows */ }
  }
  if (app.shock === p.t) app.map.thenFence(fence);
}

function learnCard(l, now) {
  if (!l) return null;
  const [label, color] = LEARN[l.status];
  return h("div", { class: "card" },
    h("div", { class: "row", style: "margin:0" }, h("span", { class: "dot", style: `background:${color}` }), h("b", {}, label)),
    h("div", { class: "muted" }, `7 days: ${l.warnings_7d} warnings, ${l.pulses_7d} pulses, ${l.answered_7d} turned back on ` +
      `the sound alone · 30 days: ${l.warnings_30d ?? 0} warnings · last warning ${l.last_warning_at ? ago(l.last_warning_at, now) : "none"} · ` +
      `last pulse ${l.last_pulse ? ago(l.last_pulse, now) : "none in 30 days"}`),
    h("div", { class: "muted" }, LEARNED_HELP));
}

const dayName = (t) => { const d = new Date(t * 1000);
  return `${d.toLocaleDateString(undefined, { weekday: "short", timeZone: "UTC" })} ${d.getUTCDate()}`; };

// The last 14 ranch days: warnings with pulses on top (learning), and distance walked. A tap shows that day's track.
function dayCharts(app, id, days) {
  const pick = (i) => {
    const t = days[i].t;
    app.trackDay = app.trackDay === t ? null : t;
    app.shock = null;
    app.map.note(null);
    app.map.thenFence(null);
    animalSheet(app, id);
  };
  const walked = (m) => m === null ? "not enough positions to tell distance" : `${miles(m)} walked`;
  const picked = days.findIndex((d) => d.t === app.trackDay);
  return h("div", { class: "card" },
    h("b", {}, "Last 14 days"),
    bars(days.map((d) => ({ t: d.t, v: d.warnings, dot: d.pulses,
      tip: [`${d.warnings} warnings, ${d.pulses} pulses`, walked(d.m)] })),
    { label: "Warnings per day, pulses in red", format: dayName, onpick: pick, picked }),
    h("div", { class: "muted" }, "Warnings per day; a red dot counts that day's pulses. Fewer dots as warnings go on = learning."),
    bars(days.map((d) => ({ t: d.t, v: d.m === null ? 0 : +(d.m / 1609.344).toFixed(2),
      tip: [walked(d.m), `${d.fixes} positions`] })),
    { label: "Miles walked per day", format: dayName, onpick: pick, picked }),
    h("div", { class: "muted" }, app.trackDay ? `Showing ${dayName(app.trackDay)} on the map; tap it again for the usual track.`
      : "Miles walked per day (straight lines between positions; a day with too few positions shows none). "
        + "Tap a day to see its track."));
}

// The animal record (A11): ear tag, class, born, notes. Edited in place.
const CLASSES = ["", "cow", "heifer", "steer", "bull", "calf", "other"];
function recordCard(app, c) {
  const has = c.tag || c.animal_class || c.born || c.notes;
  if (app.editRecord !== c.id) {
    if (!has && viewOnly()) return null;
    const age = c.born ? (() => {
      const months = Math.floor((c.ranch_time * 1000 - Date.parse(c.born)) / (30.44 * 86400000));
      return months >= 24 ? `${Math.floor(months / 12)} yr` : `${Math.max(0, months)} mo`;
    })() : null;
    return h("div", { class: "card" },
      h("div", { class: "row", style: "margin:0" }, h("b", { class: "grow" }, "Record"),
        !viewOnly() && h("button", { onclick: () => { app.editRecord = c.id; animalSheet(app, c.id); } },
          has ? "Edit" : "Add tag and notes")),
      has && h("div", {}, [c.tag && `Tag ${c.tag}`, c.animal_class, c.born && `born ${c.born} (${age})`]
        .filter(Boolean).join(" · ")),
      c.notes && h("div", { class: "muted", style: "white-space:pre-wrap" }, c.notes));
  }
  const field = (label, el) => h("label", { class: "field" }, label, el);
  const form = h("form", { class: "card", onsubmit: async (e) => {
    e.preventDefault();
    const d = new FormData(e.target);
    try {
      await api(`collars/${c.id}`, { tag: d.get("tag"), animal_class: d.get("cls"), born: d.get("born"),
        notes: d.get("notes") });
      app.editRecord = null;
      toast("Saved");
      animalSheet(app, c.id);
    } catch (err) { toast(err.message); }
  } },
    field("Ear tag", h("input", { name: "tag", maxlength: 20, value: c.tag ?? "" })),
    field("Class", h("select", { name: "cls" }, CLASSES.map((k) => h("option", { value: k, selected: k === (c.animal_class ?? "") }, k || "–")))),
    field("Born", h("input", { name: "born", type: "date", value: c.born ?? "" })),
    field("Notes", h("textarea", { name: "notes", maxlength: 500, rows: 3 }, c.notes ?? "")),
    h("div", { class: "row" }, h("button", { class: "primary" }, "Save"),
      h("button", { type: "button", onclick: () => { app.editRecord = null; animalSheet(app, c.id); } }, "Cancel")));
  return form;
}

// "1,050 ft NE of you" (A13): from the phone's position, if the rancher has tapped locate in the last 10 minutes.
function fromMe(app, c) {
  const me = app.map.me;
  if (!me || Date.now() - me.t > 600000 || c.lat === null) return null;
  const k = 111320 * Math.cos(me.lat * Math.PI / 180);
  const dx = (c.lon - me.lon) * k, dy = (c.lat - me.lat) * 111320;
  const m = Math.hypot(dx, dy);
  const dir = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][Math.round(((Math.atan2(dx, dy) * 180 / Math.PI + 360) % 360) / 45) % 8];
  return h("div", {}, h("b", {}, distance(m)),
    ` ${dir} of you`, h("span", { class: "muted" }, " (her last position)"));
}

export async function animalSheet(app, id) {
  if (app.trackDayFor !== id) { app.trackDay = null; app.trackDayFor = id; }
  const hours = app.trackDay ? 24 : app.trackHours;
  const trackUrl = app.trackDay ? `collars/${id}/track?hours=24&end=${app.trackDay + 86400}`
    : `collars/${id}/track?hours=${hours}`;
  const [c, track, days] = await Promise.all([api(`collars/${id}`), api(trackUrl),
    api(`collars/${id}/days?days=14`).catch(() => null)]);
  if (app.selected !== id) return;
  app.map.track(track.points);
  sheetShocks = track.pulses.map((p, key) => ({ ...p, key }));
  shockMarks(app);
  const span = app.trackDay ? `on ${dayName(app.trackDay)}` : `last ${TRACKS.find(([v]) => v === hours)?.[1] ?? `${hours} h`}`;
  const k = kind(c, c.ranch_time, app.state.report_interval_min);
  const mode = ["gps", "nofence", "status", "stale", "unknown"].includes(k) ? KINDS[k].label : fenceModeLabel(c);
  const attention = attentionReason(c, c.ranch_time, app.state.report_interval_min);
  const tile = (v, label) => h("div", { class: "tile" }, h("b", {}, String(v)), h("span", {}, label));
  app.sheet.replaceChildren(...[
    h("div", { class: "sheet-head" },
      h("span", { class: "lead status", style: `--c:${KINDS[k].color}` }),
      h("div", { class: "who" }, h("h2", {}, c.name),
        h("div", { class: "muted" }, `${k === "quiet" ? "Last known: " : ""}${mode} · heard ${
          ago(c.last_rx, c.ranch_time)}`),
        attention && h("div", { class: "warn" }, `Check collar: ${attention}`)),
      !viewOnly() && h("button", { class: "ghost", onclick: async () => {
        const name = prompt("Name for this animal", c.name);
        if (name?.trim()) { await api(`collars/${id}`, { name: name.trim().slice(0, 40) }); app.refresh(true); }
      } }, "Rename"),
      h("button", { class: "close", "aria-label": "Close", onclick: () => app.select(null) }, "✕")),
    h("div", { class: "stats" },
      h("div", {}, h("b", {}, c.batt === null ? "–" : `${c.batt}%`, c.flags & FLAG.charging ? h("span", { class: "charging", title: "charging" }, "⚡") : ""),
        h("span", {}, "battery")),
      h("div", {}, h("b", {}, String(c.last24h.warnings)), h("span", {}, "warnings 24 h")),
      h("div", {}, h("b", { class: c.last24h.pulses ? "bad" : "" }, String(c.last24h.pulses)), h("span", {}, "pulses 24 h"))),
    h("div", { class: "kv" }, h("span", { class: "muted" }, "Fence running"), h("b", {}, fenceLabel(app.state.fence, c.fence_running),
      c.fence_seen_at ? h("span", { class: "muted nowrap" }, ` · confirmed ${ago(c.fence_seen_at, app.state.ranch_time)}`) : null),
      h("span", { class: "muted" }, "Position"), h("span", {}, positionLabel(c, c.ranch_time, app.state.report_interval_min)),
      h("span", { class: "muted" }, "Reported speed"), h("span", {},
        app.snapshotStale || app.sandboxWaiting() ? "Unavailable" : reportedSpeed(c, c.ranch_time, app.state.report_interval_min)),
      h("span", { class: "muted" }, "Collar firmware"), h("span", {},
        c.firmware == null ? "not reported yet (next restart)" : c.firmware === 0 ? "an early build" : `build ${c.firmware}`)),
    cowMoveCard(app, c),
    k === "out" && escapeCard(app, c),
    pulseCard(app, c),
    c.spare || (c.name === `#${c.id}` && !c.tag && c.group_id == null && c.fence_off_at == null) ? spareCard(app, c) : null,
    !c.spare && offFenceCard(app, c),
    cowSimulationCard(app, c),
    sandboxPage && collarTruth(app.movement?.truth, id),
    fromMe(app, c),
    recordCard(app, c),
    !c.retired && !c.spare && fitCard(app, c),
    learnCard(app.state.collars.find((x) => x.id === id)?.learning, c.ranch_time),
    days && dayCharts(app, id, days.days),
    h("div", { class: "row" }, "Track and shocks:", ...TRACKS.map(([v, t]) =>
      h("button", { class: !app.trackDay && v === hours ? "on" : "", onclick: () => {
        app.trackHours = v;
        app.trackDay = null;
        app.shock = null;
        app.map.note(null);
        app.map.thenFence(null);
        animalSheet(app, id);
      } }, t))),
    h("div", { class: "row" }, h("b", { class: "grow" },
      `${sheetShocks.length || "No"} shock${sheetShocks.length === 1 ? "" : "s"}, ${span}`),
    !app.trackDay && h("button", { onclick: () => app.playback.open({ hours, collar: id,
      at: sheetShocks.find((p) => p.t === app.shock)?.t ?? null }) }, "Play back")),
    sheetShocks.length > 0 && h("div", { class: "muted" },
      "Tap one to see where. The dashed pink line is the fence at that time."),
    h("ul", { class: "plain" }, [...sheetShocks].reverse().map((p) => h("li", {}, h("button", {
      class: `shock${p.t === app.shock ? " on" : ""}`, "data-t": p.t, onclick: () => showShock(app, p.key),
    }, whenExact(p.t), p.lat === null && " · no position")))),
    h("h2", {}, "Latest events"),
    h("ul", { class: "plain" }, c.events.slice(0, 12).map((e) =>
      h("li", {}, h("span", { class: "muted" }, `${when(e.t)} `), e.name.toLowerCase().replaceAll("_", " ")))),
    // Spare collars (Codex #74): her record moves to the spare; earlier collars stay one tap away.
    h("h2", {}, "Collar"),
    c.replaced_by && h("div", { class: "row" }, h("span", { class: "grow muted" }, `This cow now wears collar #${c.replaced_by}.`),
      h("button", { onclick: () => app.show(c.replaced_by) }, "Open")),
    c.earlier_collars?.length > 0 && h("div", { class: "row" }, h("span", { class: "grow muted" },
      `Earlier collar${c.earlier_collars.length > 1 ? "s" : ""}: ${c.earlier_collars.map((x) => `#${x.id}`).join(", ")}`),
    h("button", { onclick: () => app.show(c.earlier_collars[0].id) }, "Its history")),
    canManage() && !c.replaced_by && sparePicker(app, c, id),
    c.retired && !c.replaced_by && h("p", { class: "muted" }, leftLabel(c)),
    canManage() && !c.replaced_by && h("button", { onclick: async () => {
      let body = { retired: false };
      if (!c.retired) {
        const left = await retireDialog(c, app.state.ranch_time);
        if (!left) return;
        body = { retired: true, retired_reason: left.reason, retired_on: left.day };
      }
      try {
        await api(`collars/${id}`, body);
        app.select(null);
        app.refresh(true);
      } catch (e) { toast(e.message); }
    } }, c.retired ? "Bring back" : "Retire collar"),
  ].filter(Boolean));  // null/false parts (visitor-only buttons, empty cards) aren't text
  app.sheet.hidden = false;
}

// Spare collars (O57, O59): tap the button, then tap the spare from a list of collars heard with no cow on record.
function sparePicker(app, c, id) {
  const open = app.spares?.for === id ? app.spares : null;
  const toggle = async () => {
    if (open) app.spares = null;
    else try { app.spares = { for: id, list: await api("spares") }; } catch (e) { toast(e.message); return; }
    await animalSheet(app, id);
    if (app.spares) document.querySelector(".spare-picker .card")?.scrollIntoView({ block: "nearest" });
  };
  const put = async (spare) => {
    if (!confirm(`Put collar #${spare} on ${c.name}? Her name, tag, notes, group and fence move to it, and #${id} is retired.`)) return;
    try {
      await api(`collars/${id}/replace`, { spare_id: spare });
      app.spares = null;
      toast(`${c.name} now wears collar #${spare}. It shows as waiting until it reports with her fence.`);
      app.show(spare);
      app.refresh(true);
    } catch (e) { toast(e.message); }
  };
  return h("div", { class: "spare-picker" },
    h("button", { "aria-expanded": String(Boolean(open)), onclick: toggle }, open ? "Cancel spare collar" : "Put a spare collar on her"),
    open && h("div", { class: "card" },
      h("div", { class: "muted small" }, "Switch the spare on near the base; it shows here once heard, newest first. "
        + `Unnamed cows' collars are listed too. Tap the spare to move ${c.name} onto it.`),
      open.list.length === 0 ? h("p", { class: "muted" }, "No spare heard yet. Try again after its first report.")
        : h("div", { class: "list" }, open.list.map((s, k) => h("button", { class: "item", onclick: () => put(s.id) },
          h("span", { class: "title" }, `#${s.id}`, k === 0 && open.list.length > 1
            ? h("span", { class: "muted" }, " · newest") : null),
          h("span", { class: "sub" }, s.last_rx ? `heard ${when(s.last_rx)}` : "not heard yet"))))));
}

// Collar health (A8): worst first. Battery trend over 3 days; signal from the base's last frame (RSSI dBm, SNR dB).
function healthTable(app, hl) {
  const now = hl.ranch_time;
  const score = (c) => (c.last_rx && now - c.last_rx < 3600 ? 0 : 1000) + (c.days_left !== null ? 500 / c.days_left : 0)
    + (c.batt !== null ? 100 - c.batt : 50) + (c.snr !== null && c.snr < -5 ? 30 : 0);
  const rows = [...hl.collars].sort((a, b) => score(b) - score(a));
  const trend = (c) => c.per_day === null ? "" : `${c.per_day > 0 ? "+" : ""}${c.per_day.toFixed(1)} % a day`;
  const left = (c) => (c.days_left === null ? (c.per_day === null ? "too soon" : "holding") : `${Math.round(c.days_left)} days left`)
    + (c.stale_since != null ? ` (as of ${ago(c.stale_since, now)})` : "");
  // As a word. "Weak" is the old test (under -5 dB SNR); "fair" is within about 15 dB of the receiver's limit at SF9, 500 kHz.
  const signal = (c) => c.rssi === null ? "" : c.snr !== null && c.snr < -5 ? "weak signal" : c.rssi < -105 ? "fair signal" : "good signal";
  const tone = (c) => c.days_left !== null && c.days_left < 14 ? "bad" : c.days_left !== null && c.days_left < 30 ? "warn"
    : c.per_day === null ? "" : "ok";
  const shown = app.healthAll ? rows : rows.slice(0, 5);
  return h("div", {},
    h("div", { class: "list" }, shown.map((c) => h("button", { class: "item", onclick: () => app.show(c.id) },
      h("span", { class: "lead status", style: `--c:var(--${tone(c) || "quiet"})` }),
      h("span", { class: "title" }, c.name, h("span", { class: "muted" }, ` · ${battery(c)}`)),
      h("span", { class: "sub" }, [trend(c), signal(c), `heard ${ago(c.last_rx, now)}`].filter(Boolean).join(" · ")),
      h("span", { class: "end" }, h("span", { class: `tag ${tone(c)}` }, left(c))))),
    rows.length > 5 && !app.healthAll && h("button", { class: "item more", onclick: () => { app.healthAll = true; app.refresh(true); } },
      `Show all ${rows.length}`)),
    h("div", { class: "muted note" }, "Worst first. The tag says how long the battery lasts at the rate of the last 3 days, solar "
      + "included. It needs a full day of reports."));
}

// Build from a short list of typed fields. Never copy a raw snapshot, station ID or error message.
export function supportSummary(app) {
  const { state: s, snapshotAt: at } = app;
  const count = n => Number.isSafeInteger(n) && n >= 0 ? n : "?";
  const flag = v => v === true ? "yes" : v === false ? "no" : "unknown";
  const date = new Date(at);
  const lines = [
    "Fencecraft · " + (app.sandbox ? "simulation" : "ranch") + (app.snapshotStale ? " · saved snapshot" : ""),
    "Phone received data: " + (at && Number.isFinite(date.valueOf()) ? date.toISOString() : "unknown"),
    `Open alerts: ${count(s.alerts_open)} · Report interval: ${count(s.report_interval_min)} min`,
  ];
  for (const [i, b] of (s.bases || (s.base ? [s.base] : [])).entries()) {
    lines.push(`Base ${i + 1} · online: ${flag(b.online)} · last heard: ${count(b.seen_s_ago)} s ago`,
      `Radio at last contact: ${flag(b.radio_connected)} · fence sync: ${flag(b.downlink_ok)}`,
      `Queued: ${count(b.backlog)} · dropped: ${count(b.dropped)}`);
  }
  const d = s.fence?.delivery;
  if (d) lines.push(`Latest herd fence · running: ${count(d.running)} · stored: ${count(d.stored)} · waiting: ${count(d.waiting)}`);
  lines.push("Move in progress: " + (s.move?.state === "running" ? "yes" : "no"));
  return lines.join("\n");
}

export function showSupport(app) {
  const dialog = h("dialog", { class: "choose", "aria-label": "Support summary" });
  const summary = h("textarea", { readOnly: true, rows: 10, style: { width: "100%", boxSizing: "border-box" },
    "aria-label": "Summary text", value: supportSummary(app) });
  const status = h("p", { role: "status" });
  dialog.append(h("h2", {}, "Support summary"),
    h("p", {}, "Review before sharing. This snapshot includes counts and time. Names and locations are left out. Nothing is sent."),
    summary, status, h("button", { onclick: async () => {
      try {
        await navigator.clipboard.writeText(summary.value);
        status.textContent = "Copied to clipboard.";
      } catch {
        summary.focus();
        summary.select();
        status.textContent = "Text selected. Use your phone’s Copy command.";
      }
    } }, "Copy summary"), h("button", { onclick: () => dialog.close() }, "Close"));
  dialog.onclose = () => dialog.remove();
  document.body.append(dialog);
  dialog.showModal();
}

// A part of More that opens when asked for, and stays open when the screen redraws.
function fold(app, title, ...body) {
  app.moreOpen ??= new Set();
  return h("details", { class: "fold", open: app.moreOpen.has(title),
    ontoggle: (e) => { if (e.target.open) app.moreOpen.add(title); else app.moreOpen.delete(title); } },
  h("summary", {}, h("h2", {}, title), icon("chev", "chev")), ...body);
}

export async function moreView(app) {
  const hours = app.historyHours;
  const [hourly, animals, cfg, pushes, health] = await Promise.all([
    api(`stats/hourly?hours=${hours}`), api(`stats/animals?hours=${hours}`), api("config"), api("alerts/settings"),
    api("fleet/health").catch((e) => ({ error: e.message || "error" }))]);
  // Which alerts reach the phone. Every alert is still listed in the app; welfare ones can't be switched off.
  const alertForm = h("div", { class: "card prefs" },
    ...pushes.map((p) => h("label", { class: "field" }, p.locked ? `${p.title} (always)` : p.title,
      h("input", { type: "checkbox", checked: p.pushed, disabled: p.locked || !canManage(), onchange: async () => {
        const off = [...alertForm.querySelectorAll("input")].map((box, i) => [box, pushes[i]])
          .filter(([box, q]) => !box.checked && !q.locked).map(([, q]) => q.type);
        try { await api("alerts/settings", { off }); toast("Saved"); } catch (e) { toast(e.message); }
      } }))),
    h("div", { class: "muted" }, "Unticked alerts still show in the app; they just don't buzz your phone."));
  const total = (k) => hourly.hours.reduce((s, x) => s + x[k], 0);
  const warnings = bars(hourly.hours.map((x) => ({ t: x.t, v: x.collars ? x.warnings / x.collars : 0,
    tip: [`${x.collars ? (x.warnings / x.collars).toFixed(2) : 0} warnings per animal`,
      `${x.pulses} pulses, ${x.escapes} escapes`] })),
  { marks: hourly.fence_changes, label: "Warnings per animal per hour" });
  const pulses = bars(hourly.hours.map((x) => ({ t: x.t, v: x.pulses, tip: [`${x.pulses} pulses`] })),
    { marks: hourly.fence_changes, label: "Pulses per hour, whole herd" });
  const s = cfg.settings;
  const input = (key, label, min, max) => h("label", { class: "field" }, label,
    h("input", { type: "number", name: key, min, max, value: s[key], required: true }));
  const form = h("form", { class: "card", onsubmit: async (e) => {
    e.preventDefault();
    const d = new FormData(e.target);
    const body = Object.fromEntries(["audio_scale_s", "level", "report_interval_min", "fix_interval_min"]
      .map((k) => [k, +d.get(k)]));
    body.training = d.get("training") === "on";
    if (!confirm("Send these settings to every collar?")) return;
    try {
      await api("config", body);
      toast("Settings are on their way to the collars");
      document.activeElement.blur();
      app.refresh(true);
    } catch (err) { toast(err.message); }
  } },
    input("audio_scale_s", "Warning sound length (s)", 5, 20), input("level", "Pulse level", 0, 3),
    input("report_interval_min", "Report every (min)", 1, 60), input("fix_interval_min", "GPS fix every (min)", 1, 30),
    h("label", { class: "field" }, "Training: sound only, no pulse",
      h("input", { type: "checkbox", name: "training", checked: s.training })),
    h("div", { class: "muted" }, cfg.target ? `Version ${cfg.version}: ${cfg.stored} of ${cfg.target} collars have it`
      : "Collars are on their built-in settings"),
    h("button", { class: "primary", style: "margin-top:8px" }, "Send settings"));
  const exportLink = (path, text) => h("li", {}, h("a", {
    href: sandboxPage ? "#" : `/api/${path}`,
    onclick: sandboxPage ? async (event) => {
      event.preventDefault();
      try { await downloadRanchFile(path); } catch (e) { toast(e.message); }
    } : null,
  }, text));
  // Sandbox only (F4): break something on purpose and watch the app cope.
  const DRILLS = [["base_off", "Unplug the base radio (30 min)", "The top bar turns red; collars keep their fence "
    + "and store reports, which arrive when it's back."], ["gps_off", "Block one collar's GPS (1 h)", "No GPS alert "
    + "after a couple of reports; she keeps her last fence."], ["reset", "Reset one collar", "It reboots, waits for "
    + "GPS, then carries on."], ["pulse_fault", "Break one pulse board (2 h)", "Pulse board fault alert; her pulse "
    + "stays off (safe mode) until the collar is reset."], ["muddy_panel", "Cover one solar panel in mud (3 days)", "Her battery trend turns down "
    + "in More → Collar health; at low battery she goes to safe mode."], ["failing_battery", "Start one battery failing",
    "It leaks a little more each day. Over a few ranch days her battery trend sinks, then a low battery alert."], ["collar_off", "Break one collar strap",
    "The collar stays in the grass. After 30 ranch minutes without motion, the simulated collar sends a check-fit alert "
    + "when the radio can reach the base. Check the animal too."], ["refit", "Put the dropped collar back on", "She's on her fence again from her next report."],
    ["dead", "Kill one collar", "It stops for good: no more reports, no sound. After a few missed reports it "
    + "shows late, then a 'No report' alert. On her page, Try a collar drill → Fit a spare collar, then "
    + "Put a spare collar on her."]];
  const drills = sandboxPage && !viewOnly() && h("div", { class: "card" },
    h("b", {}, "Break something"), h("div", { class: "muted" }, "Real ranches have bad days. Try one and watch the "
      + "map, the top bar and Alerts."),
    ...DRILLS.map(([kind, label, then]) => h("div", { class: "row" }, h("button", { onclick: async () => {
      try { await api("sandbox/drill", { kind }); toast(`Drill queued. ${then}`); } catch (e) { toast(e.message); }
    } }, label))));
  return [
    drills,
    // First: a ranch whose alerts reach nobody is the one that needs them (it was 2,900 px down, 2026-12-24).
    h("h2", {}, "Phone alerts"), phonePushCard(app),
    h("div", { class: "section-head" }, h("h1", {}, "History"),
      h("div", { class: "seg", role: "group", "aria-label": "Time range" },
        ...[[24, "1 day"], [96, "4 days"], [336, "2 weeks"]].map(([v, t]) =>
          h("button", { class: v === hours ? "on" : "", "aria-pressed": String(v === hours),
            onclick: () => { app.historyHours = v; app.refresh(true); } }, t)))),
    h("div", { class: "tiles" }, ...[["warnings", "warnings"], ["pulses", "pulses"], ["escapes", "escapes"]]
      .map(([k, t]) => h("div", { class: "tile" }, h("b", {}, String(total(k))), h("span", {}, total(k) === 1 ? t.replace(/s$/, "") : t)))),
    h("section", { class: "card" }, h("div", { class: "eyebrow" }, "Warnings per animal, each hour"), warnings,
      h("div", { class: "muted note" }, "Dashed lines: a fence change. Watch the herd learn the new line.")),
    h("section", { class: "card" }, h("div", { class: "eyebrow" }, "Pulses, whole herd, each hour"), pulses),
    h("h2", {}, "By animal"),
    h("div", { class: "card table" }, h("table", {}, h("thead", {}, h("tr", {}, ["Animal", "Warn", "Pulse", "Esc", "Walked", "Batt"]
      .map((t) => h("th", {}, t)))),
    h("tbody", {}, (app.byAnimalAll ? animals : animals.slice(0, 10)).map((a) => h("tr", { onclick: () => app.show(a.id) }, h("td", {}, a.name),
      h("td", {}, String(a.warnings)), h("td", {}, String(a.pulses)), h("td", {}, String(a.escapes)),
      h("td", {}, miles(a.distance_m)),
      h("td", {}, a.batt_min === null ? "–" : `${a.batt_min} %`))))),
      animals.length > 10 && !app.byAnimalAll && h("button", { class: "ghost more-collars",
        onclick: () => { app.byAnimalAll = true; app.refresh(true); } }, `Show all ${animals.length}`)),
    h("div", { class: "muted note" }, "Distance is point to point between reports, so it reads low."),
    h("h2", {}, "Collar health"), health.error  // F19: a failed read is never an empty, healthy-looking list
      ? h("div", { class: "card muted" }, `Couldn't check collar health (${health.error}).`) : healthTable(app, health),
    canManage() && fold(app, "Collar settings", form),
    fold(app, `Which alerts buzz phones · ${pushes.filter((p) => p.pushed).length} of ${pushes.length}`, alertForm),
    fold(app, "Reports and downloads",
    h("div", { class: "row" }, h("button", { onclick: () => showSupport(app) }, "Review support summary")),
    h("div", { class: "row" }, h("button", { onclick: () => weeklyReport(app).catch((e) => toast(e.message)) },
      "Weekly report (print or PDF)")),
    h("div", { class: "row" }, h("button", { onclick: async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      try {
        const records = await api("paddocks?archived=true");
        if (!records.length) { toast("No archived paddocks yet"); return; }
        const chosen = await choose("Archived paddock records", "Read-only records retained after removal from the map.",
          records, (p) => [p.name, `${p.stays} recorded ${p.stays === 1 ? "stay" : "stays"}`]);
        if (chosen) await app.openPaddock(chosen.id);
      } catch (e) { toast(e.message); }
      finally { button.disabled = false; }
    } }, "Archived paddock records")),
    h("ul", { class: "plain exports" },
      exportLink("export/reports.csv?days=30", "Positions and health, 30 days (CSV)"),
      exportLink("export/events.csv", "Events, a year (CSV)"),
      exportLink("export/fences.geojson", "Fences (GeoJSON)"),
      exportLink("export/grazing.csv", "Grazing record: every stay in every paddock (CSV)"),
      exportLink("export/herd.csv", "Herd list: every animal's record, and why any left (CSV)"))),
    session.owner && !session.public && !sandboxPage && h("div", { class: "card" },
      h("div", { class: "row", style: "margin:0" }, h("b", { class: "grow" }, "Ranch access"), h("button", {onclick: manageMembers}, "Manage logins"))),
    session.role && !sandboxPage && h("p", {class: "muted"}, `Signed in as ${session.username} · ${session.role}`),
    canManage() && h("div", { class: "row" }, h("button", { onclick: () => importHerd(app) }, "Import a herd list (CSV)")),
    !sandboxPage && h("div", { class: "row" }, h("button", { onclick: async () => {
      try { localStorage.removeItem("fencecraft-last-ranch"); } catch { /* nothing kept */ }
      await api("logout", {}); location.reload(); } },
      "Log out"),
    session.owner && h("button", { class: "ghost bad", onclick: async () => {
      if (!confirm("Log out on every device, this one too? Use it if a phone with the ranch on it is lost. The password logs in again.")) return;
      try { localStorage.removeItem("fencecraft-last-ranch"); } catch { /* nothing kept */ }
      try { await api("logout/everywhere", {}); } catch (e) { toast(e.message); return; }
      location.reload(); } }, "Log out everywhere")),
  ];
}

// Why an animal left the herd (#141, OpenPasture parity): kept with her record and in the herd CSV.
const LEFT = [["sold", "Sold"], ["died", "Died"], ["culled", "Culled"], ["moved_off", "Moved off the ranch"],
  ["collar", "Collar taken out of use"]];

export function leftLabel(c) {
  if (c.replaced_by) return `moved to collar #${c.replaced_by}`;
  const why = { sold: "sold", died: "died", culled: "culled", moved_off: "moved off the ranch", collar: "collar out of use" }[c.retired_reason];
  const day = c.retired_on ? new Date(`${c.retired_on}T12:00:00Z`).toLocaleDateString([], { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }) : "";
  return why ? `${why}${day ? `, ${day}` : ""}` : "retired";
}

function retireDialog(c, now) {
  return new Promise((resolve) => {
    const today = new Date(now * 1000).toLocaleDateString("en-CA", { timeZone: "America/Denver" });  // YYYY-MM-DD
    let reason = null;
    const dialog = h("dialog", { class: "choose", "aria-label": `Retire ${c.name}` });
    const finish = (value) => { dialog.close(); dialog.remove(); resolve(value); };
    dialog.addEventListener("cancel", (e) => { e.preventDefault(); finish(null); });
    const day = h("input", { type: "date", value: today, max: today, "aria-label": "Date" });
    const go = h("button", { class: "primary", disabled: true, onclick: () => finish({ reason, day: day.value || today }) }, "Retire");
    const buttons = LEFT.map(([key, label]) => h("button", { class: "item", "aria-pressed": "false", onclick: (e) => {
      reason = key;
      buttons.forEach((b) => b.setAttribute("aria-pressed", String(b === e.currentTarget)));
      buttons.forEach((b) => b.classList.toggle("on", b === e.currentTarget));
      go.disabled = false;
    } }, h("span", { class: "title" }, label)));
    dialog.append(h("h2", {}, `Retire ${c.name}`),
      h("p", { class: "muted small" }, "Her collar stops getting fences and alerts. Her record and history stay, with why she left."),
      h("div", { class: "list" }, buttons),
      h("label", { class: "row", style: "margin:0 0 12px" }, h("span", { class: "grow" }, "Date"), day),
      h("div", { class: "row", style: "justify-content:flex-end;margin:0" }, h("button", { onclick: () => finish(null) }, "Cancel"), go));
    document.body.append(dialog);
    dialog.showModal();
  });
}

// A ranch's own herd list (#141): rows matched to collars by number; a blank cell leaves that field alone. The engine
// says what each row would change; nothing is saved until Import, and then every row or none.
function importHerd(app) {
  const input = h("input", { type: "file", accept: ".csv,.txt,text/csv", hidden: true });
  input.addEventListener("change", async () => {
    const file = input.files?.[0];
    input.remove();
    if (!file) return;
    let p;
    try { p = await api("herd/import/preview", file); } catch (e) { toast(e.message); return; }
    const good = p.rows.filter((r) => !r.errors.length && Object.keys(r.changes).length);
    const dialog = h("dialog", { class: "choose import", "aria-label": "Import a herd list" });
    const finish = () => { dialog.close(); dialog.remove(); };
    dialog.addEventListener("cancel", (e) => { e.preventDefault(); finish(); });
    const NAMES = { name: "name", tag: "tag", class: "class", born: "born", notes: "notes" };
    const line = (r) => h("div", { class: `item imp${r.errors.length ? " off" : ""}` },
      h("div", { class: "title" }, r.collar != null ? `Collar #${r.collar}` : `Line ${r.line}`,
        h("span", { class: "muted" }, ` · line ${r.line}`)),
      ...Object.entries(r.changes).map(([f, [was, now]]) => h("div", { class: "sub" },
        `${NAMES[f]}: ${was ? `${was} → ` : ""}${now}`)),
      !r.errors.length && !Object.keys(r.changes).length && h("div", { class: "sub muted" }, "no change"),
      ...r.notes.map((n) => h("div", { class: "sub warn" }, n)),
      ...r.errors.map((e) => h("div", { class: "sub bad" }, e)));
    const go = h("button", { class: "primary", disabled: !good.length || p.errors > 0 }, good.length === 1
      ? "Update 1 animal" : `Update ${good.length} animals`);
    go.addEventListener("click", async () => {
      go.disabled = true;
      try {
        await api("herd/import", { rows: good.map((r) => ({ collar: r.collar, ...r.values })) });
        finish();
        toast(good.length === 1 ? "1 animal updated" : `${good.length} animals updated`);
        app.refresh(true);
      } catch (e) { toast(e.message); go.disabled = false; }
    });
    const cols = Object.entries(p.columns).map(([f, header]) => f === header.toLowerCase() ? f : `${f} ("${header}")`).join(", ");
    dialog.append(h("h2", {}, `${p.rows.length} ${p.rows.length === 1 ? "row" : "rows"} in ${file.name}`),
      h("p", { class: "muted small" }, `Read as: ${cols}. ${p.changed} to change, ${p.unchanged} unchanged`
        + (p.errors ? `, ${p.errors} with a problem: fix ${p.errors === 1 ? "it" : "them"} in the file and import again.` : ".")),
      h("div", { class: "list" }, [...p.rows].sort((a, b) => b.errors.length - a.errors.length).map(line)),
      h("div", { class: "row", style: "justify-content:flex-end;margin:0" }, h("button", { onclick: finish }, "Cancel"), go));
    document.body.append(dialog);
    dialog.showModal();
  });
  document.body.append(input);
  input.click();
}

// Chute day records (#141): collar fit checks. A collar is due when its last check is older than the ranch's interval.
const DAY = 86400;
const fitDue = (c, now, days) => c.fit_checked == null || now - c.fit_checked >= days * DAY;

function chuteCard(app) {
  const now = app.state.ranch_time, days = app.state.fit_check_days ?? 30;
  const animals = app.state.collars.filter(activeAnimal);
  if (!animals.length) return null;
  const due = animals.filter((c) => fitDue(c, now, days));
  return h("div", { class: "card" },
    h("div", { class: "row", style: "margin:0" }, h("b", { class: "grow" }, "Collar fit checks"),
      !viewOnly() && h("button", { onclick: () => chuteDay(app, animals, due) }, "Record a chute day")),
    h("div", { class: due.length ? "warn" : "muted" }, due.length
      ? `${due.length} of ${animals.length} due: not checked in the last ${days} days`
      : `All ${animals.length} checked in the last ${days} days`),
    canManage() && h("div", { class: "row muted", style: "margin-bottom:0" }, "Check every",
      h("input", { type: "number", min: 1, max: 365, value: days, style: "width:4.5em", "aria-label": "Days between fit checks",
        onchange: async (e) => {
          try { await api("chute/settings", { fit_check_days: +e.target.value }); toast("Saved"); app.refresh(true); }
          catch (err) { toast(err.message); }
        } }), "days"));
}

function chuteDay(app, animals, due) {
  const now = app.state.ranch_time;
  const today = new Date(now * 1000).toLocaleDateString("en-CA", { timeZone: "America/Denver" });
  const chosen = new Set(due.map((c) => c.id));
  const dialog = h("dialog", { class: "choose import", "aria-label": "Record a chute day" });
  const finish = () => { dialog.close(); dialog.remove(); };
  dialog.addEventListener("cancel", (e) => { e.preventDefault(); finish(); });
  const day = h("input", { type: "date", value: today, max: today, "aria-label": "Date" });
  const notes = h("input", { type: "text", maxlength: 300, placeholder: "Notes (optional): loosened two, one rubbing", "aria-label": "Notes" });
  const go = h("button", { class: "primary" });
  const count = () => { go.textContent = `Save ${chosen.size} fit check${chosen.size === 1 ? "" : "s"}`; go.disabled = !chosen.size; };
  const boxes = [];
  const row = (c) => {
    const box = h("input", { type: "checkbox", checked: chosen.has(c.id), "aria-label": c.name,
      onchange: (e) => { if (e.target.checked) chosen.add(c.id); else chosen.delete(c.id); count(); } });
    boxes.push([c.id, box]);
    return h("label", { class: "item imp" }, h("span", { class: "lead" }, box),
      h("span", { class: "title" }, c.name, c.tag && h("span", { class: "muted" }, ` · ${c.tag}`)),
      h("span", { class: "sub" }, c.fit_checked == null ? "never checked" : `checked ${ago(c.fit_checked, now)}`));
  };
  const all = (on) => { boxes.forEach(([id, b]) => { b.checked = on; if (on) chosen.add(id); else chosen.delete(id); }); count(); };
  go.addEventListener("click", async () => {
    go.disabled = true;
    try {
      await api("fit-checks", { collars: [...chosen], checked_on: day.value || today, notes: notes.value });
      finish(); toast(`${chosen.size} fit check${chosen.size === 1 ? "" : "s"} saved`); app.refresh(true);
    } catch (e) { toast(e.message); count(); }
  });
  const order = [...animals].sort((a, b) => (fitDue(b, now, app.state.fit_check_days ?? 30) - fitDue(a, now, app.state.fit_check_days ?? 30))
    || a.name.localeCompare(b.name, undefined, { numeric: true }));
  dialog.append(h("h2", {}, "Record a chute day"),
    h("p", { class: "muted small" }, "Tick the collars you checked for fit. The ones due are ticked already."),
    h("div", { class: "row", style: "margin:0 0 8px" }, h("button", { onclick: () => all(true) }, "All"), h("button", { onclick: () => all(false) }, "None")),
    h("div", { class: "list" }, order.map(row)),
    h("label", { class: "row", style: "margin:0 0 8px" }, h("span", { class: "grow" }, "Date"), day),
    h("div", { class: "row", style: "margin:0 0 12px" }, notes),
    h("div", { class: "row", style: "justify-content:flex-end;margin:0" }, h("button", { onclick: finish }, "Cancel"), go));
  count();
  document.body.append(dialog);
  dialog.showModal();
}

function fitCard(app, c) {
  const now = app.state.ranch_time, days = app.state.fit_check_days ?? 30;
  const due = fitDue(c, now, days);
  const left = c.fit_checked == null ? null : Math.ceil((c.fit_checked + days * DAY - now) / DAY);
  return h("div", { class: "card" },
    h("div", { class: "row", style: "margin:0" }, h("b", { class: "grow" }, "Collar fit"),
      !viewOnly() && h("button", { onclick: async () => {
        const note = prompt("Fit checked today. A note? (optional)", "");
        if (note === null) return;
        try { await api("fit-checks", { collars: [c.id], notes: note }); toast("Fit check saved"); animalSheet(app, c.id); app.refresh(true); }
        catch (e) { toast(e.message); }
      } }, "Checked today")),
    h("div", { class: due ? "warn" : "muted" }, c.fit_checked == null ? "Never checked."
      : `Checked ${ago(c.fit_checked, now)}. ${due ? "Due now." : `Next in ${left} day${left === 1 ? "" : "s"}.`}`));
}

// Phone alerts by web push (#141): this phone subscribes to the ranch's alerts; no account or extra app. The live
// ranch's owner only. The id of this phone's subscription is kept in the browser to tell it apart from the others.
const PUSH_ID = "fencecraft-push-id";
const pushKey = (b64) => {
  const raw = atob((b64 + "=".repeat((4 - (b64.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(raw, (ch) => ch.charCodeAt(0));
};

function phonePushCard(app) {
  const card = h("div", { class: "card" }, h("div", { class: "muted" }, "Checking this phone…"));
  const say = (...parts) => card.replaceChildren(...parts.filter(Boolean));
  if (sandboxPage) { say(h("div", { class: "muted" }, "Phone alerts work on your own ranch, not in this practice ranch.")); return card; }
  if (!canManage()) { say(h("div", { class: "muted" }, "The ranch owner can turn on alerts for their phone here.")); return card; }
  if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
    const ios = /iPhone|iPad/.test(navigator.userAgent);
    say(h("div", { class: "muted" }, ios ? "On an iPhone, add Fencecraft to the Home Screen first (Share → Add to Home Screen), "
      + "open it from there, then turn alerts on here." : "This browser can't show alerts from a web app."));
    return card;
  }
  (async () => {
    let view;
    try { view = await api("push"); } catch (e) { say(h("div", { class: "muted" }, e.message)); return; }
    const reg = await navigator.serviceWorker.ready;
    const sub = await reg.pushManager.getSubscription();
    let mine = null;
    try { mine = Number(localStorage.getItem(PUSH_ID)) || null; } catch { /* nothing kept */ }
    const here = sub && view.phones.find((p) => p.id === mine);
    const others = view.phones.filter((p) => p !== here);
    const turnOn = async (button) => {
      button.disabled = true;
      try {
        if (await Notification.requestPermission() !== "granted") { toast("Alerts are blocked for this site in the phone's settings"); return; }
        const s = sub ?? await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: pushKey(view.public_key) });
        const label = (prompt("Name this phone", /Android/.test(navigator.userAgent) ? "Android phone"
          : /iPhone/.test(navigator.userAgent) ? "iPhone" : "This browser") ?? "").trim() || "A phone";
        const { id } = await api("push/subscriptions", { ...s.toJSON(), label });
        try { localStorage.setItem(PUSH_ID, String(id)); } catch { /* still works this visit */ }
        const t = await api(`push/subscriptions/${id}/test`, {});
        toast(t.ok ? "Alerts on: a test is on its way" : `Saved, but the test didn't go: ${t.detail}`);
      } catch (e) { toast(e.message); } finally { phonePushCard.redraw(); }
    };
    say(
      h("div", { class: "row", style: "margin:0" }, h("b", { class: "grow" }, "This phone"),
        here ? h("span", { class: "tag ok" }, "alerts on") : h("span", { class: "tag" }, "off")),
      here && here.last_error && h("div", { class: "warn" }, `Last try failed: ${here.last_error}`),
      h("div", { class: "row" },
        !here && h("button", { class: "primary", onclick: (e) => turnOn(e.currentTarget) }, "Turn on alerts for this phone"),
        here && h("button", { onclick: async () => {
          try { const t = await api(`push/subscriptions/${here.id}/test`, {}); toast(t.ok ? "Test sent" : t.detail); }
          catch (e) { toast(e.message); }
        } }, "Send a test"),
        here && h("button", { onclick: async () => {
          try { await sub.unsubscribe(); await api(`push/subscriptions/${here.id}`, undefined, "DELETE"); toast("Alerts off for this phone"); }
          catch (e) { toast(e.message); } finally { phonePushCard.redraw(); }
        } }, "Turn off")),
      others.length > 0 && h("div", { class: "muted small" }, "Other phones getting alerts:"),
      others.length > 0 && h("div", { class: "list" }, others.map((p) => h("div", { class: "item" },
        h("span", { class: "title" }, p.label), h("span", { class: "sub" },
          p.last_error ? `last try failed: ${p.last_error}` : p.last_ok ? `last alert ${when(p.last_ok)}` : `added ${when(p.created)}`),
        h("span", { class: "end" }, h("button", { onclick: async () => {
          if (!confirm(`Stop alerts to ${p.label}?`)) return;
          try { await api(`push/subscriptions/${p.id}`, undefined, "DELETE"); } catch (e) { toast(e.message); }
          phonePushCard.redraw();
        } }, "Remove"))))),
      h("div", { class: "muted small" }, "Alerts show like a text, straight from this app. They hold names and counts, never "
        + "where an animal is, and go through your phone's own push service (Google, Apple or Mozilla), which can't read them."
        + (view.ntfy ? " ntfy alerts keep going too." : "")));
  })();
  phonePushCard.redraw = () => card.replaceWith(phonePushCard(app));
  return card;
}

// Use only the existing snapshot. No extra animal records are stored on the phone.
export function savedHerd(state, at, initial = "") {
  const rows = state.collars.filter(c => !c.retired && !c.spare)
    .sort((a, b) => a.name.localeCompare(b.name, undefined, {numeric: true}));
  const results = h("div");
  const search = h("input", {type: "search", value: initial, placeholder: "Name, tag or collar number",
    "aria-label": "Search saved herd", style: "width:100%"});
  const render = () => {
    const q = search.value.trim().toLowerCase();
    const shown = rows.filter(c => [c.name, c.tag, c.id].some(v => String(v ?? "").toLowerCase().includes(q)));
    results.replaceChildren(...shown.map(c => {
      const position = c.last_fix && Number.isFinite(c.lat) && Number.isFinite(c.lon)
        ? c.lat.toFixed(5) + ", " + c.lon.toFixed(5) + " · " + when(c.last_fix) : "No saved position";
      const charge = c.batt == null ? "Battery unknown" : c.batt + "% battery";
      const fence = c.fence_running ? "Fence " + c.fence_running :
        offFenceStatus(c) === "off" ? "Off fence" : "No confirmed fence";
      return h("section", {class: "card"},
        h("b", {}, c.name, c.tag && " · " + c.tag),
        h("div", {class: "muted small"}, "Collar " + c.id + " · " + charge + " · " + fence),
        h("p", {}, position),
        h("div", {class: "muted small"}, c.last_rx ? "Last contact " + when(c.last_rx) : "No saved contact"));
    }));
    if (!shown.length) results.append(h("p", {}, rows.length ? "No animals match." : "No animals in this snapshot."));
  };
  search.oninput = render;
  render();
  return h("section", {id: "saved-herd"}, h("h2", {}, "Last known herd"),
    h("p", {class: "muted"}, "Saved " + new Date(at).toLocaleString() + ". Read only. Positions may be out of date."),
    search, results);
}

// Private installation only. Keep the password outside the refreshing More panel.
async function manageMembers() {
  const dialog = h("dialog", { class: "choose", "aria-label": "Ranch logins" });
  const message = h("p", { role: "status" });
  const list = h("div", { class: "list" });
  const submit = h("button", { class: "primary" }, "Add login");
  const form = h("form", { onsubmit: async (e) => {
    e.preventDefault();
    submit.disabled = true;
    try {
      const added = await api("members", Object.fromEntries(new FormData(form)));
      form.reset();
      list.append(row(added));
      message.textContent = `Added ${added.username}.`;
    } catch (err) { message.textContent = err.message; }
    finally { submit.disabled = false; }
  } },
  h("label", { class: "field" }, "Username", h("input", { name: "username", required: true,
    autocomplete: "off", maxlength: 40, pattern: "[A-Za-z0-9][A-Za-z0-9_.\\-]{0,39}", autocapitalize: "none" })),
  h("label", { class: "field" }, "Access", h("select", { name: "role" },
    h("option", {value: "viewer"}, "Viewer"), h("option", {value: "hand"}, "Hand"))),
  h("label", { class: "field" }, "New password", h("input", { name: "password", type: "password",
    autocomplete: "new-password", minlength: 15, maxlength: 200, required: true })),
  h("p", {class: "muted"}, "Use at least 15 characters. Give the password to this person privately."), submit);

  function row(person) {
    const item = h("div", {class: "row"}, h("span", {class: "grow", style: "overflow-wrap:anywhere"},
      `${person.username} · ${person.role}`), h("button", {class: "small ghost bad", onclick: async () => {
        if (!confirm(`Remove ${person.username} and sign them out on all devices?`)) return;
        try {
          await api(`members/${person.id}`, undefined, "DELETE");
          item.remove();
          message.textContent = `Removed ${person.username}.`;
        } catch (err) { message.textContent = err.message; }
      }}, "Remove"));
    return item;
  }

  dialog.append(h("h2", {}, "Ranch logins"),
    h("p", {}, "Viewers can read and export ranch data. Hands can also record checks, update records, acknowledge alerts and move the herd between adjoining saved paddocks."),
    list, form, message, h("button", {onclick: () => dialog.close()}, "Close"));
  dialog.onclose = () => dialog.remove();
  document.body.append(dialog);
  dialog.showModal();
  submit.disabled = true;
  try { list.replaceChildren(...(await api("members")).map(row)); submit.disabled = false; }
  catch (err) { message.textContent = err.message; }
}
