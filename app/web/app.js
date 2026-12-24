import { KINDS, api, fenceReadiness, h, icon, activeAnimal, insideCount, kind, sandboxPage, session, setDayOne, setLoggedOut, toast, when } from "./ui.js";
import { openSandboxSettings } from "./sandbox-settings.js";
import { RanchMap } from "./map.js";
import { FenceTab } from "./fence.js";
import { moveSummary } from "./move.js";
import { markTitle } from "./marks.js";
import { Playback } from "./playback.js";
import { alertsView, animalSheet, herdView, savedHerd, moreView, showShock } from "./views.js";
import { paddockChip, paddockSheet } from "./paddock.js";
import { openSetup, setupProgress } from "./setup.js";

const $ = (id) => document.getElementById(id);
const REFRESH_MS = 5000;
const PRESETS = {
  demo: "Demo ranch", "nm-dry-cows": "New Mexico dry cows", "cper-yearlings": "Colorado yearlings",
  "big-rangeland": "Big rangeland", empty: "Empty ranch",
};
const PRESET_ABOUT = { // one line under the picker; cows and plan from sim/ranches/*.toml
  demo: "30 cattle on eastern New Mexico range: dry cows, pairs and yearlings. The fence moves forward once a day.",
  "nm-dry-cows": "40 dry cows in one 600 × 400 m pasture with a single trough.",
  "cper-yearlings": "40 yearling steers on 135 ha (about 330 acres) of Colorado shortgrass.",
  "big-rangeland": "80 mixed cattle on 300 ha (about 740 acres) with three troughs.",
  empty: "A bare map and no cattle. Draw your own pasture and plan the grazing.",
};
const SANDBOX_STATUS = {
  awaiting_runner: "Waiting for the simulator", running: "Running", paused: "Paused",
  sleeping: "Waking ranch", resting: "Resting · waking ranch", empty: "No cattle", fast_forwarding: "Fast-forwarding",
  finished: "This run has ended", resource_limited: "Waiting for server capacity", error: "Simulation stopped after an error. Try again keeps your herd and history.",
  queued: "Waiting for a free simulator. Other ranches are using them", retrying: "Simulation hit a problem. Retrying",
};
const presetOptions = (selected) => Object.entries(PRESETS).map(([id, label]) =>
  h("option", {value: id, selected: id === selected}, label));
const BACKGROUNDS = { aerial: "Aerial", osm: "Street map", none: "Plain" };
const savedBackground = () => {
  try { const v = localStorage.getItem("background"); return v in BACKGROUNDS ? v : "aerial"; } catch { return "aerial"; }
};

const app = {
  tab: "map", state: null, selected: null, filter: "", herdFilter: "", learnFilter: "", moveFilter: false, groupEdit: null, trackHours: 24, historyHours: 96,
  heatOn: false, background: savedBackground(), panel: $("panel"), sheet: $("sheet"), map: null, fence: null,

  async show(id) { // from a list: jump to the animal on the map
    this.setTab("map");
    await this.select(id, 16);
  },

  layout() { // after something over or beside the map appears or goes
    if (!this.state) return;
    this.brief();
    this.map.map.resize();
  },

  clearAnimal() { // what the animal sheet put on the map
    this.shock = null;
    this.sheet.hidden = true;
    this.map.track([]);
    this.map.shocks([]);
    this.map.thenFence(null);
    this.map.note(null);
  },

  // Splitting a paddock (#100): two taps on the map give the line; then names, then the engine cuts it.
  async splitTap(point) {
    const sp = this.splitting;
    sp.pts.push(point);
    this.map.set("draft", sp.pts.length === 2 ? [{ type: "Feature", properties: {},
      geometry: { type: "LineString", coordinates: sp.pts } }] : []);
    if (sp.pts.length === 1) { this.map.note(point, "Now tap a second point on the cut line"); return true; }
    this.map.note(null);
    // The engine's first piece is on the right of the line as drawn (paddocks.split); say which way that is.
    const [[x1, y1], [x2, y2]] = sp.pts, k = Math.cos(y1 * Math.PI / 180);
    const rx = (y2 - y1), ry = -(x2 - x1) * k;  // right-hand normal, in metres-ish
    const side = (sx, sy) => Math.abs(sx) > Math.abs(sy) ? (sx > 0 ? ["east", "E"] : ["west", "W"]) : (sy > 0 ? ["north", "N"] : ["south", "S"]);
    const [one, oneShort] = side(rx, ry), [two, twoShort] = side(-rx, -ry);
    const a = prompt(`Name for the ${one} piece`, `${sp.name} ${oneShort}`);
    const b = a && prompt(`Name for the ${two} piece`, `${sp.name} ${twoShort}`);
    this.splitting = null;
    this.map.set("draft", []);
    if (!a || !b) { toast("Split cancelled"); paddockSheet(this, sp.id); return true; }
    try {
      const out = await api(`paddocks/${sp.id}/split`, { line: sp.pts, names: [a.trim(), b.trim()] });
      toast(out.warnings.length ? `Split. ${out.warnings.join(". ")}` : "Split in two");
      await this.refresh(true);
      this.openPaddock(sp.id);
    } catch (e) { toast(e.message); paddockSheet(this, sp.id); }
    return true;
  },

  // The paddock page over the map (paddock.js); null closes it.
  async openPaddock(id) {
    this.paddock = id;
    this.map.archive(null);
    if (id === null) { this.sheet.hidden = true; this.layout(); return; }
    if (this.tab !== "map") this.setTab("map");
    if (this.selected !== null) { this.selected = null; this.clearAnimal(); this.draw(); }
    let p;
    try { p = await paddockSheet(this, id); } catch (e) { toast(e.message); return; }
    if (!p || this.paddock !== id) return;
    this.map.archive(p.archived ? p.rings : null);
    this.layout();
    const mid = (k) => p.rings[0].reduce((a, q) => a + q[k], 0) / p.rings[0].length;
    if (p && this.paddock === id) this.map.reveal([mid(0), mid(1)], this.sheet.offsetHeight, 15);
  },

  async select(id, zoom) {
    // In playback a tap on a cow follows her; a tap on bare ground keeps the view (there is a Whole herd button).
    if (this.playback?.active) return id === null ? undefined : this.playback.follow(id);
    if (id !== this.selected) this.clearAnimal();
    this.map.archive(null);
    this.paddock = null;  // a cow (or bare ground) replaces the paddock page
    this.selected = id;
    if (id === null) this.clearAnimal();
    this.layout();
    this.draw();
    if (id === null) return;
    try { await animalSheet(this, id); }
    catch (error) { if (this.selected === id) toast(error.message); return; }
    const c = this.state.collars.find((x) => x.id === id);
    if (c && c.lat !== null && this.selected === id) this.map.reveal([c.lon, c.lat], this.sheet.offsetHeight, zoom);
  },

  openHerd(kind) {
    this.herdFilter = kind;
    this.moveFilter = false;
    this.filter = "";
    this.setTab("herd");
  },

  openDelivery(version) {
    this.setTab("fence");
    this.fence.openDelivery(version);
  },

  setTab(tab) {
    if (this.tab === "fence" && tab !== "fence") {
      if (this.fence.draft) this.fence.stop();
      this.fence.herdMove.stop();
      this.fence.marks.cancel();
      this.map.note(null);
    }
    if (tab !== "map") this.playback?.close();
    this.tab = tab;
    for (const b of document.querySelectorAll("nav button")) b.classList.toggle("on", b.dataset.tab === tab);
    const mapShown = tab === "map" || tab === "fence";
    $("mapwrap").hidden = !mapShown;
    this.panel.hidden = tab === "map";
    $("app").classList.toggle("split", tab === "fence");
    if (this.state) this.brief();
    if (tab !== "map") this.map.archive(null);
    if (tab !== "map") { this.selected = null; this.paddock = null; this.clearAnimal(); }
    this.panel.replaceChildren();
    if (tab === "herd" && this.snapshotStale && this.state) {
      this.panel.append(savedHerd(this.state, this.snapshotAt, this.filter));
    }
    this.panel.scrollTop = 0;
    this.map.map.resize();
    this.refresh(true);
  },

  draw() {
    const s = this.state;
    if (!s || this.playback?.active) return; // playback owns the map
    const groupColor = new Map((s.groups ?? []).map((g) => [g.id, g.color]));
    const animals = s.collars.filter(activeAnimal)  // a shelf spare is not a cow (audit #123 F1)
      .map((c) => ({ ...c, color: KINDS[kind(c, s.ranch_time, s.report_interval_min)].color,
        groupColor: groupColor.get(c.group_id) }));
    const groupOf = new Map(s.collars.map((c) => [c.id, c.group_id]));
    this.map.groupFences((s.fence?.own ?? []).map((f) => ({ rings: f.rings,
      color: groupColor.get(groupOf.get(f.collars[0])) })).filter((f) => f.color));
    this.map.land(s.land);
    const landButton = document.getElementById("show-land");
    if (landButton) landButton.hidden = !s.land;
    this.map.fences(s.fence?.current, s.fence?.next); // first: the opening view is the paddock, if there is one
    const move = s.move?.state === "running" ? s.move : null;
    const arrived = new Set(move?.cows.filter((c) => c.position === "across").map((c) => c.id));
    // Where the herd is going: the running move's paddock, or the one a move is being set up for.
    this.map.move(move?.destination ?? this.fence.herdMove.draft?.paddock.rings ?? null,
      animals.filter((c) => arrived.has(c.id)));
    this.map.guide(move?.mode === "guide" ? move.view ?? null : null);
    // Paddocks on the map everywhere (owner 2026-12-01: paddocks front and centre), named, tinted by rotation.
    // While drawing: outlines stay (corners snap to them), chips go (they'd catch the taps).
    this.map.paddocks((s.paddocks ?? []).map((p) => ({ ...p, chip: paddockChip(p, s.ranch_time) })),
      (id) => this.openPaddock(id), !this.fence.draft && !this.fence.herdMove.draft);
    this.map.lanes(s.lanes);
    this.drawMarks();
    this.map.animals(animals, this.selected);
    // While drawing a paddock the map buttons go: at phone width a corner tap landed on them (audit 2026-12-02).
    $("mapbar").hidden = Boolean(this.fence.draft);
  },

  drawMarks() {
    const pending = this.fence.marks.adding;
    const lines = (this.state?.barriers ?? []).map(b => b.line);
    if (pending?.start && pending.point) lines.push([pending.start, pending.point]);
    this.map.set("barriers", lines.map(coordinates => ({type: "Feature", properties: {},
      geometry: {type: "LineString", coordinates}})));
    this.map.marks(this.state?.marks ?? [], pending?.kind === "barrier"
      ? {kind: "other", point: pending.start} : pending);
  },

  sandboxWaiting() {
    return sandboxPage && this.sandbox?.preset !== "empty" && this.sandbox?.clock?.status !== "ready";
  },

  sandboxEnded() {
    return sandboxPage && this.sandbox?.state === "finished";
  },

  header() {
    const s = this.state, b = s.base;
    const stations = s.bases || [{...b, id: "base1"}];
    const ready = stations.filter((x) => x.online && x.radio_connected && x.downlink_ok !== false).length;
    const [text, cls] = this.snapshotStale ? ["Last known", "warn"] : this.sandbox?.clock?.status === "stale" ? ["Simulator disconnected", "bad"] :
      this.sandboxEnded() ? ["Run ended", "muted"] : this.sandboxWaiting() ? ["Simulator idle", "muted"] : stations.length > 1 && ready < stations.length
      ? [ready + "/" + stations.length + " bases ready", "bad"] : !b.online ? ["Base offline", "bad"] : !b.radio_connected ? ["Radio unplugged", "bad"]
      : stations.some(x => x.downlink_ok === false) ? ["Check fence link", "warn"]
      : b.backlog > 200 ? ["Catching up", "warn"] : [stations.length > 1 ? "Bases online" : "Base online", "ok"];
    $("base").onclick = () => {
      const dialog = h("dialog", {class: "choose", "aria-label": "Base stations"});
      dialog.append(h("h2", {}, "Base stations"), h("p", {class: "muted small"},
        this.snapshotStale ? "Saved snapshot. Reconnect to check current status." : "Status when opened. Reopen for an update."));
      for (const x of stations) {
        const age = x.seen_s_ago == null ? "Never heard" : "Heard " + Math.ceil(x.seen_s_ago / 60) + " min ago";
        const advice = !x.online ? "Check power and the internet link." : !x.radio_connected
          ? "Check the radio cable and power." : x.downlink_ok === false
          ? "Fence updates unconfirmed. " + ([401, 403].includes(x.downlink_http) ? "Check station credentials and collar assignments."
            : x.downlink_http === 200 ? "Check the size and format of the update." : "Check the connection to the server.")
          : x.backlog > 0 ? "Catching up. Wait for the queue to drain." : "Radio connected.";
        dialog.append(h("h3", {}, x.id), h("p", {}, age + ". " + advice),
          h("p", {class: "muted small"}, x.backlog + " queued · " + x.dropped + " dropped"));
      }
      dialog.append(h("button", {onclick: () => dialog.close()}, "Close"));
      dialog.onclose = () => dialog.remove();
      document.body.append(dialog);
      dialog.showModal();
    };
    $("base").textContent = text;
    $("base").className = `pill ${cls}`;
    $("summary").textContent = `${s.collars.filter(activeAnimal).length} head`;
    $("clock").textContent = when(s.ranch_time);
    $("badge").textContent = s.alerts_open;
    $("badge").hidden = !s.alerts_open;
  },

  brief() {
    const area = $("ranch-brief");
    // An open animal sheet or playback needs the room more.
    area.hidden = this.tab !== "map" || this.snapshotStale || this.selected !== null || this.paddock != null
      || Boolean(this.playback?.active);
    if (area.hidden) return;
    const {collars, ranch_time: now, report_interval_min: interval, fence, alerts_open: alerts} = this.state;
    const counts = {out: 0, attention: 0, quiet: 0};
    for (const collar of collars) {
      if (collar.retired || collar.spare) continue;
      const status = kind(collar, now, interval);
      if (Object.hasOwn(counts, status)) counts[status]++;
    }
    const known = insideCount(collars, now, interval);
    // One headline: the move under way, else where the herd is and what's next, else the fence.
    const main = (eyebrow, title, sub, onclick, bar = null) => h("button", {class: "brief-main", onclick,
      "aria-label": `${eyebrow}: ${title}`},
    h("span", {class: "eyebrow"}, eyebrow), h("strong", {}, title), sub && h("span", {class: "sub"}, sub),
    icon("chev", "chev"), bar);
    const walking = this.state.move?.state === "running" ? this.state.move : null;
    const readiness = fenceReadiness(fence, now);
    const home = (this.state.paddocks ?? []).find((p) => p.herd_here);
    const rot = this.state.rotation?.state === "running" ? this.state.rotation : null;
    const step = rot?.steps.find((x) => x.now), after = rot?.steps[rot.steps.indexOf(step) + 1] ?? (rot?.loop ? rot.steps[0] : null);
    // Under a day: hours ("4 h of 6 h"); else days ("day 3 of 7", "day 2 of 2.5").
    const stepAt = !step?.in ? null : step.days < 1
      ? `${Math.floor((now - step.in) / 3600)} h of ${Math.round(step.days * 24)} h`
      : `Day ${Math.floor((now - step.in) / 86400) + 1} of ${+step.days.toFixed(1)}`;
    let head;
    if (walking) {
      const done = walking.stage === "opening" ? 0 : walking.dest != null
        ? walking.cows.filter((c) => c.running === walking.dest && c.status_fresh).length
        : walking.cows.filter((c) => c.position === "across").length;
      head = main(`Moving to ${walking.name}`, this.sandboxEnded() ? "Run ended" : this.sandboxWaiting() ? "Waiting for the simulator" : moveSummary(walking),
        walking.stage === "opening" ? null : walking.reason, () => this.setTab("fence"),
        walking.total ? h("div", {class: "bar"}, h("i", {style: `flex:${done};background:var(--accent)`}),
          h("i", {style: `flex:${walking.total - done}`})) : null);
    } else if (home) {
      head = main("Herd in", home.name, rot && step?.paddock_id === home.id && stepAt
        ? `${stepAt}${after ? ` · then ${after.name}` : ""}` : paddockChip(home, now), () => this.openPaddock(home.id));
    } else if (readiness) {
      head = main(readiness.pending ? `Next fence · ${readiness.time}` : "Fence", readiness.name,
        this.sandboxWaiting() ? "Last known delivery" : readiness.label, () => this.openDelivery(readiness.delivery.version));
    } else {
      head = main("Fence", "No fence set", "Draw one on the Fence tab", () => this.setTab("fence"));
    }
    // A new ranch: the way from a plugged-in base to a fenced herd leads until there is one, then shrinks to a chip.
    const setup = walking ? null : setupProgress(this.state);
    if (setup && !setup.fenced) {
      head = main(`Set up your ranch · ${setup.done} of ${setup.steps.length} done`, `Next: ${setup.next.label}`, setup.next.help,
        () => openSetup(this), h("div", {class: "bar"}, h("i", {style: `flex:${setup.done};background:var(--accent)`}),
          h("i", {style: `flex:${setup.steps.length - setup.done}`})));
    }
    if (this.state.restored) {
      head = main("Restored from a backup", "Where is the herd now?", "Collars keep the fence they have. Nothing new is sent and no move runs until you send the herd a fence.",
        () => this.setTab("fence"));
    }
    // The fence is still reaching collars while the herd sits in a paddock: say so as a chip.
    const delivering = !walking && home && (readiness?.remaining || readiness?.pending);
    const chip = (cls, text, onclick) => h("button", {class: cls, onclick}, text);
    const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
    const chips = [
      counts.out && chip("bad", `${counts.out} outside`, () => this.openHerd("out")),
      counts.attention && chip("check", plural(counts.attention, "collar to check", "collars to check"), () => this.openHerd("attention")),
      counts.quiet && chip("quiet", `${counts.quiet} not heard`, () => this.openHerd("quiet")),
      known.waiting > 0 && chip("quiet", `${known.waiting} not located yet`, () => this.setTab("herd")),
      known.total > 0 && known.inside === known.total && chip("ok", `All ${known.total} inside`, () => this.setTab("herd")),
      delivering && chip("warn", readiness.label, () => this.openDelivery(readiness.delivery.version)),
      setup?.fenced && chip("quiet", `Set up: ${setup.next.label}`, () => openSetup(this)),
      alerts > 0 && chip("warn", plural(alerts, "alert", "alerts"), () => this.setTab("alerts")),
    ].filter(Boolean);
    const focused = area.contains(document.activeElement);
    const index = focused ? Array.from(area.querySelectorAll("button")).indexOf(document.activeElement) : -1;
    area.replaceChildren(head, ...(chips.length ? [h("div", {class: "brief-chips"}, chips)] : []));
    if (index >= 0) area.querySelectorAll("button")[index]?.focus({preventScroll: true});
  },

  mapbar() {
    const playing = Boolean(this.playback?.active);
    const bg = (key) => h("button", {class: this.background === key ? "on" : "", onclick: () => {
      this.background = key;
      try { localStorage.setItem("background", key); } catch { /* private window */ }
      this.map.basemap(key);
      this.mapbar();
    }}, BACKGROUNDS[key]);
    const sw = (on, label, set) => h("label", {class: "switch"}, label,
      h("button", {class: "toggle", role: "switch", "aria-checked": String(on), "aria-label": label, onclick: set}));
    const layers = this.layersOpen && h("div", {class: "layers glass", role: "dialog", "aria-label": "Map layers"},
      h("div", {class: "eyebrow"}, "Map"),
      h("div", {class: "seg"}, Object.keys(BACKGROUNDS).map(bg)),
      sw(this.heatOn, "Where they grazed, 24 h", () => { this.heatOn = !this.heatOn; this.mapbar(); this.heat(); }),
      this.state?.land && h("button", {id: "show-land", title: "Brown dashed outline: the simulator’s physical boundary",
        onclick: () => this.map.fit(this.state.land)}, "Show the land boundary"),
      h("div", {class: "eyebrow"}, "Collar dots"),
      h("div", {class: "legend"}, Object.values(KINDS).map((k) =>
        h("span", {}, h("span", {class: "dot", style: `background:${k.color}`}), k.label))),
      // F5: what the simulator overlay's marks mean, on the map while it's on (sandbox only).
      sandboxPage && this.showTruth && h("div", {class: "muted", style: "font-size:12px"},
        "◯ simulator's true position · ┄ app dot → true position · red line: radio unplugged"));
    $("mapbar").replaceChildren(
      h("button", {class: `fab glass${playing ? " on" : ""}`, onclick: () => {
        if (this.playback.active) this.playback.close();
        else this.playback.open();
      }}, icon("history"), "History"),
      h("button", {class: `fab glass${this.layersOpen ? " on" : ""}`, "aria-expanded": String(Boolean(this.layersOpen)),
        onclick: () => { this.layersOpen = !this.layersOpen; this.mapbar(); }}, icon("layers"), "Layers"),
      h("button", {class: "fab glass icon", "aria-label": "Show all", title: "Show all", onclick: () => {
        // The fence, every saved paddock and every cow heard (audit 2026-12-01: paddocks sat off screen).
        const f = this.state?.fence;
        const pts = [...((f?.current ?? f?.next)?.rings?.[0] ?? []),
          ...(this.state.paddocks ?? []).flatMap((p) => p.rings[0]),
          ...this.state.collars.filter((c) => c.lat !== null && !c.retired).map((c) => [c.lon, c.lat])];
        if (pts.length) this.map.fit(pts);
      }}, icon("fit")),
      ...(layers ? [layers] : []),
    );
  },

  async heat() {
    if (!this.heatOn) { this.map.heat(null); return; }
    try {
      const cells = await api("heatmap?hours=24");
      if (this.heatOn) this.map.heat(cells);
    } catch (error) {
      if (this.heatOn) toast(error.message);
    }
  },

  refresh(redraw = false) {
    if (this.refreshing) {
      this.redrawQueued ||= redraw;
      return this.refreshing;
    }
    this.refreshing = (async () => {
      try {
        do {
          this.redrawQueued = false;
          await this.refreshOnce(redraw);
          // Tab changes and completed edits need a fresh read. Timer ticks share the current one.
          redraw = true;
        } while (this.redrawQueued && !$("app").hidden);
      } finally {
        this.redrawQueued = false;
        this.refreshing = null;
      }
    })();
    return this.refreshing;
  },

  async refreshOnce(redraw) {
    let snapshotUpdated = false;
    try {
      if (sandboxPage) {
        try { this.sandbox = await api("sandbox"); setDayOne(this.sandbox.day_one); } catch (e) {
          if (e.status !== 404) throw e;
          showSandboxStart();
          return;
        }
        const clock = this.sandbox.clock;
        $("sandbox-status").textContent = clock?.status === "stale" ?
          `Simulator disconnected · last update ${when(clock.last_ranch_time)} (ranch time)` :
          this.sandbox.state === "finished" ? SANDBOX_STATUS.finished
            : `Your simulated ranch · ${SANDBOX_STATUS[this.sandbox.state] ?? this.sandbox.state}`;
        $("sandbox-restart").hidden = this.sandbox.state !== "finished";
        $("sandbox-resume").hidden = this.sandbox.state !== "error";
      }
      this.state = await api("state");
      this.snapshotAt = Date.now();
      saveLast(this.state, this.snapshotAt);
      const recoveredHerd = this.snapshotStale && this.tab === "herd" && this.panel.querySelector("#saved-herd");
      if (recoveredHerd) this.filter = recoveredHerd.querySelector("input").value;
      this.snapshotStale = false;
      $("ranch-connection").hidden = true;
      this.header();
      this.brief();
      this.draw();
      snapshotUpdated = true;
      if (sandboxPage && (this.tab === "ranch" || this.tab === "herd" || this.selected !== null || this.showTruth)) this.movement = await api("sandbox/movement");
      if (sandboxPage) this.map.truth(this.showTruth ? this.movement?.truth : null, this.state.collars ?? []);
      if (sandboxPage && this.tab === "ranch" && (redraw || !this.busy() && !$("sandbox-settings").open)) {
        this.panel.replaceChildren(ranchControls(this.sandbox));
      }
      if (this.tab === "fence") {
        this.fence.render();
        this.fence.refreshDelivery();
      }
      else if (this.tab === "herd") { if (recoveredHerd || redraw || !this.busy()) this.panel.replaceChildren(...herdView(this, sandboxPage && movementCard(this.movement)).filter(Boolean)); }
      else if (this.tab === "alerts" || (this.tab === "more" && redraw)) {
        // "More" holds a form and charts: only rebuild it when asked.
        const tab = this.tab;
        const parts = await (tab === "alerts" ? alertsView(this) : moreView(this));
        if (this.tab === tab) this.panel.replaceChildren(...parts.filter(Boolean));
      } else if (this.tab === "map" && this.paddock != null) {
        if (!this.splitting && !this.sheet.contains(document.activeElement)) await paddockSheet(this, this.paddock);  // not mid-notes or mid-split
      } else if (this.tab === "map" && this.selected !== null && this.editRecord !== this.selected) {
        await animalSheet(this, this.selected);  // not while her record is being edited: it would wipe the form
      }
    } catch (e) {
      if (e.status === 401) return;
      if (!snapshotUpdated && !this.state) {  // opened with no signal: show the last ranch this phone saw (A3)
        const last = loadLast();
        if (last) {
          this.state = last.state;
          this.snapshotAt = last.at;
          this.header();
          this.draw();
        }
      }
      if (!snapshotUpdated) {
        this.snapshotStale = true;
        if (this.tab === "herd" && this.state && !this.panel.querySelector("#saved-herd") && !this.groupEdit) {
          this.panel.replaceChildren(savedHerd(this.state, this.snapshotAt, this.filter));
        }
        if (this.tab === "fence" && (this.fence.herdMove.running || this.fence.herdMove.draft)) this.fence.render();
        $("base").textContent = "No connection";
        $("base").className = "pill bad";
        $("ranch-brief").hidden = true;
        const notice = $("ranch-connection");
        const received = this.snapshotAt && new Date(this.snapshotAt).toLocaleString([], {
          weekday: "short", hour: "numeric", minute: "2-digit",
        });
        const age = this.snapshotAt && Math.round((Date.now() - this.snapshotAt) / 60000);
        const message = received ? `No signal · showing the ranch as of ${received}${age >= 2 ? ` (${age < 120 ? `${age} min`
          : `${Math.round(age / 60)} h`} ago)` : ""} · Reconnecting…` : "Waiting for ranch data…";
        if (notice.textContent !== message) notice.textContent = message;
        notice.hidden = false;
      }
      if (redraw) toast(e.message);
    }
  },

  busy() { return this.panel.contains(document.activeElement) && document.activeElement.matches("input, select"); },
};

// A3: the last ranch this phone saw, so the app opens with no signal (labelled with its age). Per page; cleared at
// log out. Storage can be missing or full: then the app just waits for data as before.
const LAST_KEY = `fencecraft-last-${sandboxPage ? "mine" : "ranch"}`;
function saveLast(state, at) {
  if (!sandboxPage && !session.public && !session.owner) {
    try { localStorage.removeItem(LAST_KEY); } catch { /* private mode */ }
    return;
  }
  try { localStorage.setItem(LAST_KEY, JSON.stringify({ at, state })); } catch { /* private mode or full */ }
}
function loadLast() {
  try { return JSON.parse(localStorage.getItem(LAST_KEY) || "null"); } catch { return null; }
}

const WORDS = {
  lie: "Lying", lie_chew: "Lying and chewing", stand: "Standing", stand_chew: "Standing and chewing",
  graze: "Grazing", walk: "Walking", drink: "Drinking",
  water: "Water", shade: "Shade", herd: "Herd", forage: "Fresh forage", calf: "Calf",
};
const labelFor = (key) => WORDS[key] ?? key.replaceAll("_", " ").replace(/^./, (text) => text.toUpperCase());

function movementCard(data) {
  if (!data) return null;
  const list = (counts) => Object.entries(counts).map(([key, n]) => `${labelFor(key)} ${n}`).join(" · ");
  const recent = data.recent_minutes ? Object.entries(data.recent_activity).map(([key, n]) =>
    `${labelFor(key)} ${Math.round(100 * n / (data.animals * data.recent_minutes))}%`).join(" · ") : "";
  const top = Object.entries(data.activity).sort((x, y) => y[1] - x[1]).slice(0, 2);
  return h("section", {class: "card"},
    h("div", {class: "eyebrow"}, "Inside the simulator"),
    h("h2", {class: "card-title"}, "Herd movement"),
    h("div", {class: "stats"}, h("div", {}, h("b", {}, `${data.moving}/${data.animals}`), h("span", {}, "moving")),
      ...top.map(([key, n]) => h("div", {}, h("b", {}, String(n)), h("span", {}, labelFor(key).toLowerCase())))),
    Object.keys(data.destinations).length > 0 && h("p", {class: "small"}, h("span", {class: "muted"}, "Heading toward "),
      list(data.destinations)),
    recent && h("p", {class: "small"}, h("span", {class: "muted"}, `Last ${data.recent_minutes} min `), recent),
    data.why && Object.keys(data.why).length > 0 && h("p", {class: "small"}, h("span", {class: "muted"}, "Why "),
      Object.entries(data.why).map(([key, n]) => `${key} ${n}`).join(" · ")),
    data.truth && h("label", {class: "switch"}, "Show the simulator on the map",
      h("button", {class: "toggle", role: "switch", "aria-checked": String(Boolean(app.showTruth)),
        "aria-label": "Show the simulator on the map",
        onclick: () => { app.showTruth = !app.showTruth; app.mapbar(); app.refresh(true); }})),
    app.tab === "herd" && h("button", {class: "ghost", onclick: () => {
      app.setTab("fence");
      app.fence.marks.start("water");
      app.panel.querySelector(".marks")?.scrollIntoView({block: "start"});
    }}, "Add a trial trough"),
    h("p", {class: "muted small"}, app.showTruth ? "Rings: where each collar really is (amber sounding, pink pulsing, "
      + "brown dropped). Dashed: from the app's dot to her, and radio lines from the base mast (red: unplugged)."
      : `${data.collars_reporting} collars have reported. Simulator view at ${when(data.ranch_time)}; the map uses collar reports.`));
}

// What each speed means on the ranch's own clock (#91). 240x is about what the server sustains for one 30-cow ranch
// with a second one awake (measured 2026-11-30: 410x on one core, before the engine's share).
const SPEEDS = [[1, "1× (real time)"], [10, "10× (an hour in 6 min)"], [60, "60× (an hour a minute)"],
  [120, "120× (a day in 12 min)"], [240, "240× (a day in 6 min)"]];

function ranchControls(ranch) {
  const change = async (body) => {
    try {
      await api("sandbox/clock", body);
      await app.refresh(true);
    } catch (e) { toast(e.message); }
  };
  const preset = h("select", {"aria-label": "Starting ranch"}, presetOptions(ranch.preset));
  const action = async (label, run) => {
    if (!confirm(label)) return;
    try { await run(); location.reload(); } catch (e) { toast(e.message); }
  };
  const canSkip = ranch.clock?.status === "ready" && ["running", "paused", "fast_forwarding"].includes(ranch.state);
  const speedNote = SPEEDS.find(([n]) => n === ranch.speed)?.[1].match(/\((.*)\)/)?.[1] ?? "";
  const status = ranch.skip_to != null ? ["warn", "Fast-forwarding"] : ranch.paused ? ["", "Paused"] : ["ok", "Running"];
  return h("section", {},
    h("section", {class: "card clock"},
      h("div", {class: "row", style: "margin:0"}, h("span", {class: "eyebrow grow"}, PRESETS[ranch.preset]),
        h("span", {class: `tag ${status[0]}`}, status[1])),
      h("div", {class: "time"}, app.state ? when(app.state.ranch_time) : "–"),
      h("div", {class: "clock-row"},
        h("button", {class: "primary play", onclick: () => change({paused: !ranch.paused})}, ranch.paused ? "Resume" : "Pause"),
        h("div", {class: "seg", role: "radiogroup", "aria-label": "Simulation speed"}, SPEEDS.map(([n]) =>
          h("button", {class: n === ranch.speed ? "on" : "", role: "radio", "aria-checked": String(n === ranch.speed),
            onclick: () => change({speed: n})}, `${n}×`)))),
      speedNote && h("div", {class: "muted small"}, `At ${ranch.speed}×: ${speedNote}`),
      h("div", {class: "eyebrow", style: "margin-top:12px"}, "Skip ahead"),
      h("div", {class: "chips", style: "margin:4px 0 0"},
        [1, 6, 24].map((hours) => h("button", {disabled: !canSkip || ranch.skip_to != null, "aria-label": `Fast-forward ${hours} h`,
          onclick: () => change({skip_s: hours * 3600})}, `+${hours} h`)),
        ranch.skip_to != null && h("button", {onclick: () => change({skip_s: 0})}, "Stop fast-forward")),
      ranch.skip_to != null && h("p", {class: "muted small"}, `Advancing to ${when(ranch.skip_to)}`)),
    movementCard(app.movement),
    h("div", {class: "list"}, h("button", {class: "item", onclick: () => openSandboxSettings(PRESETS[ranch.preset]),
      "aria-label": "Advanced settings"},
    h("span", {class: "lead tag", style: "width:36px;height:36px;border-radius:11px"}, icon("ranch")),
    h("span", {class: "title"}, "Simulation settings"),
    h("span", {class: "sub"}, "Herd, pasture, GPS, radio and more"),
    h("span", {class: "end"}, icon("chev", "chev")))),
    session.demo_research && h("section", {class: "card"},
      h("h2", {class: "card-title"}, "Research sharing"),
      h("label", {class: "row"}, h("input", {type: "checkbox", checked: ranch.research_opt_in, onchange: async (event) => {
        const field = event.target;
        field.disabled = true;
        try {
          await api("sandbox/research", {research_opt_in: field.checked});
          await app.refresh(true);
        } catch (error) {
          field.checked = !field.checked;
          toast(error.message);
        } finally { field.disabled = false; }
      }}), "Share simulator measurements"),
      h("p", {class: "muted"}, "Shares modeled herd summaries and action counts. Turning this off stops future collection. The server keeps summaries for 90 days. Private research archives may keep them longer.")),
    h("section", {class: "card danger"},
      h("h2", {class: "card-title"}, "Start over"),
      h("p", {class: "muted small"}, `This browser owns this ranch. Each visit keeps it 14 more days (now until ${new Date(ranch.expires_at).toLocaleDateString()}).`),
      h("div", {class: "row"}, preset,
        h("button", {onclick: () => action("Reset this ranch and clear its data?",
          () => api("sandbox/reset", {preset: preset.value}))}, "Reset")),
      h("button", {class: "ghost bad", onclick: () => action("Delete this sandbox?",
        () => api("sandbox", undefined, "DELETE"))}, "Delete ranch")));
}

function showSandboxStart() {
  clearInterval(app.timer);
  app.timer = null;
  $("app").hidden = true;
  $("login").hidden = true;
  $("sandbox-start").hidden = false;
}
$("sandbox-resume").addEventListener("click", async (event) => {
  event.currentTarget.disabled = true;
  try {
    await api("sandbox/resume", {});
    toast("Restarting your ranch. It picks up where it stopped.");
    await app.refresh(true);
  } catch (e) { toast(e.message); }
  finally { event.currentTarget.disabled = false; }
});
$("sandbox-restart").addEventListener("click", async () => {
  if (!confirm("Start a fresh run? This ranch's herd, fences and history are cleared.")) return;
  try {
    await api("sandbox/reset", {preset: app.sandbox.preset});
    location.reload();
  } catch (e) { toast(e.message); }
});
$("sandbox-preset").replaceChildren(...presetOptions("demo"));
const aboutPreset = () => { $("sandbox-about").textContent = PRESET_ABOUT[$("sandbox-preset").value]; };
$("sandbox-preset").addEventListener("change", aboutPreset);
aboutPreset();
$("sandbox-start").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button");
  button.disabled = true;
  $("sandbox-error").textContent = "";
  try {
    await api("sandbox", {preset: $("sandbox-preset").value, research_opt_in: $("sandbox-research-opt-in").checked});
    location.reload();
  } catch (e) {
    $("sandbox-error").textContent = e.message;
    button.disabled = false;
  }
});

function showUnavailable() {
  $("app").hidden = true;
  $("sandbox-start").hidden = true;
  $("login").hidden = true;
  $("ranch-unavailable").hidden = false;
}
$("retry-ranch").addEventListener("click", () => location.reload());

function showLogin() {
  clearInterval(app.timer);
  app.timer = null;
  $("app").hidden = true;
  if (!sandboxPage) {
    try { localStorage.removeItem(LAST_KEY); } catch { /* private mode */ }
    document.querySelectorAll("dialog[open]").forEach((d) => d.close());
  }
  $("login").hidden = false;
}

async function whoAmI() {
  try { Object.assign(session, {role: null, username: null}, await api("me")); } catch { /* an older engine: owner-only */ }
  $("demo").hidden = sandboxPage || !(session.public && !session.owner);
  $("make-ranch").hidden = !session.sandbox;
  $("help-draw").hidden = session.sandbox;
  $("help-mine").hidden = !session.sandbox;
  $("sandbox-research-choice").hidden = !session.demo_research;
  $("sandbox-banner").hidden = !sandboxPage;
  document.querySelector('[data-tab="ranch"]').hidden = !sandboxPage;
  try {  // first visit: explain the page once
    if (!sandboxPage && session.public && !session.owner && !localStorage.getItem("seen-help")) {
      localStorage.setItem("seen-help", "1");
      $("help").showModal();
    }
  } catch (e) { /* no storage: skip */ }
  $("back-to-demo").hidden = !session.public;
}

async function start() {
  await whoAmI();
  $("login").hidden = true;
  $("sandbox-start").hidden = true;
  $("ranch-unavailable").hidden = true;
  $("app").hidden = false;
  if (!app.map) {
    app.map = new RanchMap("map", {
      onAnimal: (id) => { if (app.tab === "map") app.select(id); },
      onTap: (p) => (app.splitting ? app.splitTap(p) : app.tab === "fence" && app.fence.tap(p)),
      onMark: (id) => {
        const mark = app.state?.marks?.find((m) => m.id === id);
        if (mark && !app.playback.active) app.map.note([mark.lon, mark.lat], markTitle(mark));
      },
      onShock: (key) => {
        if (app.playback.active) app.playback.tapShock(key);
        else if (app.tab === "map") showShock(app, key);
      },
    });
    app.playback = new Playback(app, $("playbar"));
    app.fence = new FenceTab(app);
    for (const b of document.querySelectorAll("nav button")) b.addEventListener("click", () => app.setTab(b.dataset.tab));
    app.mapbar();
  }
  // With no signal the map's background may never finish loading: don't wait on it for ever.
  await Promise.race([app.map.ready, new Promise((resolve) => setTimeout(resolve, 5000))]);
  app.map.basemap(app.background);
  // A tapped phone alert opens the app at #alerts (sw.js, #141).
  if (location.hash === "#alerts") { app.tab = "alerts"; history.replaceState(null, "", location.pathname + location.search); }
  app.setTab(app.tab);
  let n = 0;
  app.timer ??= setInterval(() => {
    if (document.hidden) return;
    app.refresh();
    if (++n % 12 === 0 && app.heatOn) app.heat();
  }, REFRESH_MS);
}

setLoggedOut(showLogin);
$("login").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("login-error").textContent = "";
  try {
    await api("login", { username: $("username").value.trim(), password: $("password").value });
    $("password").value = "";
    if (app.map) location.reload();  // discard drafts and controls left by a previous role
    else start();
  } catch (err) {
    $("login-error").textContent = err.status === 401 ? "Check the username and password" : err.message;
  }
});
document.addEventListener("visibilitychange", () => { if (!document.hidden && app.timer) app.refresh(); });
window.addEventListener("hashchange", () => {
  if (location.hash === "#alerts" && app.timer) { history.replaceState(null, "", location.pathname + location.search); app.setTab("alerts"); }
});
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
$("owner-login").addEventListener("click", () => { $("help").close(); showLogin(); });
$("back-to-demo").addEventListener("click", () => start());
$("demo-help").addEventListener("click", () => $("help").showModal());
$("demo-feedback").addEventListener("click", () => { $("help").close(); $("feedback").showModal(); });
$("feedback-cancel").addEventListener("click", () => $("feedback").close());
$("feedback-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const body = Object.fromEntries(new FormData(form).entries());
  if (!Object.values(body).some((v) => v.trim())) { toast("Write something first"); return; }
  try {
    await api("feedback", body);
    form.reset();
    $("feedback").close();
    toast("Thanks! We read every one.");
  } catch (err) { toast(`Couldn't send: ${err.message}`); }
});
if (sandboxPage) {
  whoAmI().then(() => api("sandbox")).then(start, (error) => {
    if (error.status === 404) showSandboxStart();
    else if (!error.status && loadLast()) start();  // no signal: open with the last ranch this phone saw (A3)
    else showUnavailable();
  });
} else {
  whoAmI().then(() => api("state")).then(start, (error) => {
    if (error.status === 401) showLogin();
    else if (!error.status && loadLast()) start();  // no signal: open with the last ranch this phone saw (A3)
    else showUnavailable();
  });
}
window.openPasture = app; // for poking at it from the console
