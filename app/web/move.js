// Move herd: draw or pick the new paddock, check it, start, and watch the herd walk across
// (server/engine/moves.py does the moving).
import { api, h, paddockSize, toast, viewOnly, when } from "./ui.js";

const STARTS = [[0, "as soon as every collar has it"], [7200, "in 2 hours"], [43200, "in 12 hours"], [86400, "in a day"]];
const SHARES = [[0.9, "9 in 10 are across"], [0.66, "2 in 3 are across"], [1, "everyone is across"]];
const ENDED = { complete: "Finished", cancelled: "Cancelled", stopped: "Stopped" };
const RECENT_S = 86400; // how long a finished move stays on the Fence tab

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
    const recent = plan && this.app.state.ranch_time - plan.ended < RECENT_S;
    if (viewOnly() && !recent) return null;
    return h("section", { class: "card move" },
      recent && h("p", {}, h("b", {}, `${ENDED[plan.state]}: move to ${plan.name}`)),
      recent && plan.reason && h("p", { class: "muted" }, plan.reason),
      !viewOnly() && h("button", { class: "primary", disabled: this.app.sandboxWaiting(),
        onclick: () => this.start() }, "Move herd"),
      !viewOnly() && h("p", { class: "muted" },
        "Opens the fence to a new paddock, then closes it behind each cow once most of the herd is there."),
      this.app.sandboxWaiting() && h("p", { class: "muted" }, "Waiting for a fresh simulator report."));
  }

  progress(plan) {
    const closing = plan.dest !== null;
    const part = (n, color) => n > 0 && h("i", { style: `flex:${n};background:${color}` });
    const togo = plan.cows.filter((c) => c.where === "waiting" || c.where === "unknown");
    const counts = [closing && `${plan.closed} fenced in the new paddock`, plan.waiting && `${plan.waiting} still to go`,
      plan.unknown && `${plan.unknown} without a recent position`].filter(Boolean).join(" · ");
    return h("section", { class: "card move" },
      h("h2", {}, `Moving to ${plan.name}`),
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

  // ---- setting one up ----
  start() {
    this.tab.marks.cancel();
    this.draft = { rings: [[], []], keepOuts: [], active: 0, selected: null, history: [], name: "", delay: 0,
      share: 0.9, check: null, confirm: null };
    this.changed();
    this.app.panel.scrollTop = 0;
  }

  stop() {
    if (!this.draft) return;
    this.draft = null;
    clearTimeout(this.timer);
    this.app.map.draft(null);
    this.app.map.thenFence(null);
    this.tab.render();
  }

  // A tap on the map adds a corner to the ring being drawn: the new paddock, or the lane to it.
  tap(point) {
    const d = this.draft, ring = d.rings[d.active];
    if (d.selected) { d.selected = null; this.redraw(); return true; }
    if (ring.length >= 64) { toast("64 corners is the most a collar holds"); return true; }
    this.remember();
    ring.push(point);
    this.changed();
    return true;
  }

  remember() {
    const d = this.draft;
    d.history.push(JSON.stringify([d.rings, d.keepOuts]));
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
    const d = this.draft, before = JSON.stringify(d.rings), kept = JSON.stringify([d.rings, d.keepOuts]);
    this.app.map.draft(d.rings, d.active, d.selected, (sel) => {
      if (JSON.stringify(d.rings) !== before) {
        d.history.push(kept);
        d.selected = null;
        this.changed();
      } else {
        d.selected = sel;
        d.active = sel[0];
        this.redraw();
      }
    }, null, true);
    this.tab.render();
  }

  ready() {
    const [paddock, lane] = this.draft.rings;
    return paddock.length >= 3 && (!lane.length || lane.length >= 3);
  }

  body() {
    const d = this.draft, [paddock, lane] = d.rings;
    return { inclusion: paddock, exclusions: d.keepOuts, lane: lane.length ? lane : null, name: d.name,
      delay_s: d.delay, close_at: d.share };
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
      toast("Move started: the opened fence is on its way");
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

  pick(version) {
    const f = this.tab.savedFences?.find((x) => x.version === version);
    if (!f) return;
    this.remember();
    const [paddock, ...keepOuts] = structuredClone(f.rings);
    Object.assign(this.draft, { rings: [paddock, []], keepOuts, active: 0, selected: null });
    if (!this.draft.name) this.draft.name = (f.name || `Fence ${f.version}`).slice(0, 60);
    this.app.map.fit(paddock);
    this.changed();
  }

  editor() {
    const d = this.draft, ring = d.rings[d.active];
    const current = this.app.state?.fence?.current;
    const saved = (this.tab.savedFences ?? []).filter((f) => f.herd && f.version !== current?.version);
    const check = d.check, seen = check?.preview;
    const choose = (index, label) => h("button", { class: d.active === index ? "on" : "", "aria-pressed": String(d.active === index),
      onclick: () => { d.active = index; d.selected = null; this.redraw(); } }, label);
    const select = (label, options, value, change) => h("label", { class: "field" }, label,
      h("select", { onchange: (e) => { change(Number(e.target.value)); e.target.blur(); this.changed(); } },
        options.map(([v, text]) => h("option", { value: v, selected: v === value }, text))));
    return [
      h("h2", {}, "Move herd"),
      h("p", { class: "muted" }, ring.length >= 3 ? "Drag corners to move them. Small dots add a corner."
        : d.active ? "Tap the map at each corner of the lane. It must overlap both paddocks."
          : "Tap the map at each corner of the new paddock."),
      h("div", { class: "row" }, choose(0, "New paddock"), choose(1, "Lane"),
        h("button", { disabled: !d.history.length, onclick: () => {
          [d.rings, d.keepOuts] = JSON.parse(d.history.pop());
          d.selected = null;
          this.changed();
        } }, "Undo"),
        h("button", { disabled: !d.selected, onclick: () => {
          const [r, i] = d.selected;
          this.remember();
          d.rings[r].splice(i, 1);
          d.selected = null;
          this.changed();
        } }, "Delete corner")),
      saved.length > 0 && h("label", { class: "field" }, "Or use a saved paddock",
        h("select", { onchange: (e) => { e.target.blur(); this.pick(Number(e.target.value)); } },
          h("option", { value: "" }, "Choose…"),
          saved.map((f) => h("option", { value: f.version }, f.name || `Fence ${f.version}`)))),
      select("Open the fence", STARTS, d.delay, (v) => { d.delay = v; }),
      select("Start closing when", SHARES, d.share, (v) => { d.share = v; }),
      h("label", { class: "field" }, "Name", h("input", { maxlength: 60, value: d.name, placeholder: "New paddock",
        oninput: (e) => { d.name = e.target.value; } })),
      seen && h("section", { class: "card" },
        h("h2", {}, "Move preview"),
        current?.size && h("p", {}, `Now: ${paddockSize(current.size)}`),
        check.size && h("p", {}, `New paddock: ${paddockSize(check.size)}`),
        h("p", {}, `${seen.inside} already there · ${seen.elsewhere} to walk · ${seen.unknown} without a recent position`),
        h("p", {}, `The opened fence (dashed) switches on ${when(check.begin)}.`),
        h("p", { class: "muted" }, "Calves have no collar: check they are across before relying on the closed fence.")),
      check && h("ul", { class: "plain" },
        check.errors.map((t) => h("li", { class: "bad" }, `✕ ${t}`)),
        !d.confirm && check.warnings.map((t) => h("li", { class: "warn" }, `! ${t}`))),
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
