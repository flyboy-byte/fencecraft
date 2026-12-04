// Move herd: walk the herd from the paddock it is in to a saved one (decision #90), drawing a lane only when the two
// don't touch, then watch it go (server/engine/moves.py does the moving).
import { api, h, paddockSize, toast, viewOnly, when } from "./ui.js";

// Negative: at that hour of the ranch's clock (A7: ranchers move at first light or in the evening cool).
const STARTS = [[0, "as soon as every collar has it"], [-6, "at 6 AM"], [-18, "at 6 PM"], [7200, "in 2 hours"],
  [43200, "in 12 hours"], [86400, "in a day"]];
// Seconds from `now` to the next `hour`:00 in Mountain time (every preset ranch's zone, ui.js RANCH_ZONE).
function untilHour(now, hour) {
  const parts = Object.fromEntries(new Intl.DateTimeFormat("en-US", { timeZone: "America/Denver", hourCycle: "h23",
    hour: "numeric", minute: "numeric", second: "numeric" }).formatToParts(new Date(now * 1000)).map((q) => [q.type, +q.value]));
  const into = parts.hour * 3600 + parts.minute * 60 + parts.second;
  return ((hour * 3600 - into) % 86400 + 86400) % 86400 || 86400;
}
const SHARES = [[0.9, "9 in 10 are across"], [0.66, "2 in 3 are across"], [1, "everyone is across"]];
const ENDED = { complete: "Finished", cancelled: "Cancelled", stopped: "Stopped" };
const RECENT_S = 86400; // how long a finished move stays on the Fence tab
const NEEDS_LANE = "draw a lane";

export class MoveHerd {
  constructor(app, tab) {
    this.app = app;
    this.tab = tab;
    this.draft = null; // while one is being set up
    this.listOpen = false;
  }

  get running() { return this.app.state?.move?.state === "running" ? this.app.state.move : null; }

  // ---- watching ----
  card() {
    const plan = this.app.state?.move;
    if (this.running) return this.progress(this.running);
    if (!plan || this.app.state.ranch_time - plan.ended >= RECENT_S) return null;
    return h("section", { class: "card move" },
      h("p", {}, h("b", {}, `${ENDED[plan.state]}: move to ${plan.name}`)),
      plan.reason && h("p", { class: "muted" }, plan.reason));
  }

  progress(plan) {
    const closing = plan.dest !== null;
    const part = (n, color) => n > 0 && h("i", { style: `flex:${n};background:${color}` });
    const togo = plan.cows.filter((c) => c.where === "waiting" || c.where === "unknown");
    const counts = [closing && `${plan.closed} given the new paddock, ${plan.running_new ?? 0} running it`,
      plan.waiting && `${plan.waiting} still to go`, plan.unknown && `${plan.unknown} without a recent position`]
      .filter(Boolean).join(" · ");
    return h("section", { class: "card move" },
      h("h2", {}, `${plan.mode === "guide" ? "Guiding" : "Moving"} to ${plan.name}`),
      plan.mode === "guide" && plan.stage !== "opening" && plan.view && h("div", { class: "muted" },
        "On the map: arrows run from each cow to where she could be when the next fence lands (red: walking back at "
        + "the line). Thick purple: the back of the fence now; dashed: where it could close to next"
        + (plan.view.zone_m > plan.zone_width_m ? `. Warning zone widened to ${plan.view.zone_m} m for the cows walking back.` : ".")),
      plan.mode === "guide" && plan.stage !== "opening" && h("div", {},
        h("b", {}, `Back of the fence closed in ${Math.round(plan.back_m - plan.start_m)} of `
          + `${Math.round(plan.dest_m - plan.start_m)} m`), ` · ${plan.steps} step${plan.steps === 1 ? "" : "s"}`,
        h("div", { class: "bar", style: "margin:6px 0" },
          h("i", { style: `flex:${Math.max(0, plan.back_m - plan.start_m)};background:#6a1b9a` }),
          h("i", { style: `flex:${Math.max(1, plan.dest_m - plan.back_m)};background:var(--line)` }))),
      plan.stage === "opening" ? h("p", {}, `The fence opens ${when(plan.begin)}`) : [
        h("p", {}, h("b", { role: "status" }, `${plan.across} of ${plan.total} across`)),
        h("div", { class: "bar" }, part(plan.closed, "var(--ok)"), part(plan.across - plan.closed, "var(--series)"),
          part(plan.waiting, "var(--warn)"), part(plan.unknown, "#7d847f")),
        counts && h("p", {}, counts)],
      h("p", { class: "muted" }, this.app.sandboxWaiting() ? "Simulator idle: the move waits with it." : plan.reason),
      plan.stage !== "opening" && togo.length > 0 && h("details", { open: this.listOpen,
        ontoggle: (e) => { this.listOpen = e.target.open; } },
      h("summary", {}, `Who is still to go (${togo.length})`),
      h("ul", { class: "plain" }, togo.map((c) => h("li", { class: "row" },
        h("span", { class: "grow" }, c.name, c.where === "unknown" && h("span", { class: "muted" }, " · not heard")),
        h("button", { onclick: () => this.app.show(c.id), "aria-label": `Show ${c.name} on map` }, "Map"))))),
      !viewOnly() && h("div", { class: "row" },
        h("button", { class: "grow", disabled: this.app.sandboxWaiting(), onclick: () => this.closeNow(plan) }, "Close now"),
        h("button", { class: "grow", disabled: this.app.sandboxWaiting(), onclick: () => this.cancel(plan) },
          "Cancel move")));
  }

  async closeNow(plan) {
    const loose = plan.loose_if_closed;
    if (!confirm("Give everyone the new paddock now?" + (loose ? ` ${loose} would be outside it, with no cues until `
      + "they walk in." : ""))) return;
    await this.act("move/close");
  }

  async cancel(plan) {
    const early = this.app.state.ranch_time < plan.begin - this.app.state.report_interval_min * 60;
    if (!confirm(early ? "Cancel the move? The old fence stays." : "Cancel the move? Everyone keeps the opened fence, "
      + "so nobody is left outside. Send a fence afterwards to close it.")) return;
    await this.act("move/cancel");
  }

  async act(path) {
    try { await api(path, {}); } catch (error) { toast(error.message); }
    this.app.refresh(true);
  }

  // ---- setting one up: the paddock is chosen, only the lane is drawn ----
  start(paddock) {
    this.tab.marks.cancel();
    this.draft = { paddock, lane: [], selected: null, history: [], delay: 0, share: 0.9, check: null, confirm: null,
      mode: "open", version: 6, report: 0 };
    this.app.map.fit(paddock.rings[0].concat(this.app.state?.fence?.current?.rings[0] ?? []));
    this.changed();
    this.app.panel.scrollTop = 0;
  }

  stop() {
    if (!this.draft) return;
    this.draft = null;
    clearTimeout(this.timer);
    this.app.map.draft(null);
    this.app.map.thenFence(null);
    this.app.draw();
    this.tab.render();
  }

  get needsLane() { return Boolean(this.draft?.check?.errors?.some((e) => e.includes(NEEDS_LANE))); }

  // A tap on the map adds a corner to the lane.
  tap(point) {
    const d = this.draft;
    if (d.selected) { d.selected = null; this.redraw(); return true; }
    if (!d.lane.length && d.check?.ok) { toast("These paddocks touch: no lane needed"); return true; }
    if (d.lane.length >= 64) { toast("64 corners is the most a collar holds"); return true; }
    this.remember();
    d.lane.push(point);
    this.changed();
    return true;
  }

  remember() {
    const d = this.draft;
    d.history.push(JSON.stringify(d.lane));
    if (d.history.length > 50) d.history.shift();
  }

  changed() {
    const d = this.draft;
    d.check = d.confirm = null;
    this.app.map.thenFence(null);
    this.redraw();
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.preview(), 350);
  }

  redraw() {
    const d = this.draft, before = JSON.stringify(d.lane);
    this.app.draw(); // shows where the herd is going
    this.app.map.draft([d.lane], 0, d.selected, (sel) => {
      if (JSON.stringify(d.lane) !== before) {
        d.history.push(before);
        d.selected = null;
        this.changed();
      } else {
        d.selected = sel;
        this.redraw();
      }
    }, null, true);
    this.tab.render();
  }

  ready() { return !this.draft.lane.length || this.draft.lane.length >= 3; }

  body() {
    const d = this.draft;
    return { paddock_id: d.paddock.id, lane: d.lane.length ? d.lane : null, delay_s: d.delay < 0 ? untilHour(this.app.state.ranch_time, -d.delay) : d.delay,
      close_at: d.share, mode: d.mode,
      ...(d.mode === "guide" ? { guide_version: d.version, report_min: d.report || null, lag_report_min: d.version === 7 && d.report ? d.report : null } : {}) };
  }

  async preview() {
    const d = this.draft;
    if (!d || !this.ready()) return;
    const asked = JSON.stringify(this.body());
    try {
      const r = await api("move/preview", this.body());
      if (this.draft !== d || JSON.stringify(this.body()) !== asked) return;
      d.check = r;
      this.app.map.thenFence(r.ok ? { rings: r.open } : null);
      this.tab.render();
    } catch (error) { toast(error.message); }
  }

  async send(accept) {
    const d = this.draft;
    if (this.sending) return;
    this.sending = true;
    try {
      await api("move", { ...this.body(), accept_warnings: accept });
      toast(`Moving to ${d.paddock.name}: the opened fence is on its way`);
      this.stop();
      this.app.panel.scrollTop = 0;
      this.app.refresh(true);
    } catch (error) {
      if (error.status === 409 && Array.isArray(error.body?.warnings)) d.confirm = error.body.warnings;
      else if (error.status === 422 && error.body?.errors) d.check = { ok: false, errors: error.body.errors, warnings: [] };
      else toast(error.message);
      this.tab.render();
    } finally { this.sending = false; }
  }

  editor() {
    const d = this.draft, check = d.check, seen = check?.preview, lane = d.lane;
    const current = this.app.state?.fence?.current;
    const select = (label, options, value, change) => h("label", { class: "field" }, label,
      h("select", { onchange: (e) => { change(Number(e.target.value)); e.target.blur(); this.changed(); } },
        options.map(([v, text]) => h("option", { value: v, selected: v === value }, text))));
    const step = !check ? "Checking the way there…"
      : this.needsLane && lane.length < 3 ? h("b", {}, `${d.paddock.name} doesn't touch the herd's paddock. Tap the map `
        + "at each corner of a lane joining them; it must overlap both.")
      : lane.length ? "The lane (orange): drag corners to move them, small dots add one."
      : "The paddocks touch: no lane needed.";
    const errors = (check?.errors ?? []).filter((t) => !(t.includes(NEEDS_LANE) && lane.length < 3));
    return [
      h("h2", {}, `Move herd to ${d.paddock.name}`),
      h("p", { class: "muted" }, "The herd's fence opens to take in both paddocks (purple: where they're going), "
        + "and the lane if there is one. Once most cows are across, each one's fence closes behind her. "
        + "Cows in a group stay on their group's fence."),
      h("p", {}, step),
      (lane.length > 0 || d.history.length > 0) && h("div", { class: "row" },
        h("button", { disabled: !d.history.length, onclick: () => {
          d.lane = JSON.parse(d.history.pop());
          d.selected = null;
          this.changed();
        } }, "Undo"),
        h("button", { disabled: !d.selected, onclick: () => {
          this.remember();
          d.lane.splice(d.selected[1], 1);
          d.selected = null;
          this.changed();
        } }, "Delete corner"),
        lane.length > 0 && h("button", { onclick: () => { this.remember(); d.lane = []; this.changed(); } }, "Clear lane")),
      select("Open the fence", STARTS, d.delay, (v) => { d.delay = v; }),
      h("label", { class: "field" }, "How",
        h("select", { onchange: (e) => { d.mode = e.target.value; e.target.blur(); this.changed(); } },
          [["open", "Open the way: they walk over in their own time"],
            ["guide", "Guide them: the back of the fence closes in behind the herd"]].map(([v, t]) =>
            h("option", { value: v, selected: v === d.mode }, t)))),
      d.mode === "guide" && h("label", { class: "field" }, "Back of the fence",
        h("select", { onchange: (e) => { d.version = Number(e.target.value); e.target.blur(); this.changed(); } },
          [[6, "Waits for the rearmost cow"], [7, "Trial: pushes with the herd, slow cows get their own fence"]].map(([v, t]) =>
            h("option", { value: v, selected: v === d.version }, t)))),
      d.mode === "guide" && h("label", { class: "field" }, "Reports during the move",
        h("select", { onchange: (e) => { d.report = Number(e.target.value); e.target.blur(); this.changed(); } },
          [[0, "As usual"], [3, "Every 3 min (uses more battery)"], [2, "Every 2 min (uses more battery)"]].map(([v, t]) =>
            h("option", { value: v, selected: v === d.report }, t)))),
      d.mode === "guide" ? h("div", { class: "muted" }, "The back follows the herd: it stays behind where each cow "
        + "could be by the time the fence reaches her (her own trend, more room if her report is late), so nobody is "
        + "left outside, and never passes the old water until 9 in 10 are across. "
        + "If pulses spike or a cow escapes, the way opens again and it finishes as an ordinary move.")
        : select("Start closing when", SHARES, d.share, (v) => { d.share = v; }),
      seen && h("section", { class: "card" },
        h("h2", {}, "Before you start"),
        current?.size && h("p", {}, `Now: ${paddockSize(current.size)}`),
        check.size && h("p", {}, `${d.paddock.name}: ${paddockSize(check.size)}`),
        h("p", {}, `${seen.inside} already there · ${seen.elsewhere} to walk · ${seen.unknown} without a recent position`),
        h("p", {}, `The opened fence (dashed) switches on ${when(check.begin)}.`),
        h("p", { class: "muted" }, "Calves have no collar: check they are across before relying on the closed fence.")),
      (errors.length > 0 || (!d.confirm && check?.warnings?.length > 0)) && h("ul", { class: "plain" },
        errors.map((t) => h("li", { class: "bad" }, `✕ ${t}`)),
        !d.confirm && (check?.warnings ?? []).map((t) => h("li", { class: "warn" }, `! ${t}`))),
      d.confirm && h("div", { class: "card" }, h("b", {}, "Start it anyway?"),
        h("ul", { class: "plain" }, d.confirm.map((t) => h("li", { class: "warn" }, `! ${t}`)))),
      this.app.sandboxWaiting() && h("p", { class: "warn" }, "Waiting for a fresh simulator report."),
      h("div", { class: "row" },
        h("button", { class: "primary grow", disabled: !this.ready() || !check?.ok || this.app.sandboxWaiting(),
          onclick: () => this.send(Boolean(d.confirm)) }, d.confirm ? "Start anyway" : "Start move"),
        h("button", { onclick: () => this.stop() }, "Cancel")),
    ];
  }
}
