// The fence tab: draw or edit, check against the collar's rules, send, and watch it reach every collar.
import { api, h, toast, viewOnly, when } from "./ui.js";

export class FenceTab {
  constructor(app) {
    this.app = app;
    this.draft = null; // rings of [lon, lat]
    this.active = 0;
    this.selected = null;
    this.history = [];
    this.zone = 15;
    this.delay = 1800;
    this.name = "";
    this.check = null;
    this.confirm = null;
  }

  // A tap on the map adds a corner to the ring being drawn.
  tap(point) {
    if (!this.draft) return false;
    const ring = this.draft[this.active];
    if (this.selected) { this.selected = null; this.redraw(); return true; }
    if (ring.length >= 64) { toast("64 corners is the most a collar holds"); return true; }
    this.remember();
    ring.push(point);
    this.changed();
    return true;
  }

  remember() {
    this.history.push(JSON.stringify(this.draft));
    if (this.history.length > 50) this.history.shift();
  }

  start(rings, zone) {
    this.draft = rings;
    this.history = [];
    this.active = 0;
    this.selected = null;
    if (zone) this.zone = zone;
    this.changed();
  }

  stop() {
    this.draft = null;
    this.check = this.confirm = null;
    this.app.map.draft(null);
    this.render();
  }

  changed() {
    this.confirm = null;
    this.check = null;
    this.redraw();
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.validate(), 350);
  }

  redraw() {
    // Dragging edits the ring in place: take the undo snapshot before it starts.
    const before = JSON.stringify(this.draft);
    this.app.map.draft(this.draft, this.active, this.selected, (sel) => {
      if (JSON.stringify(this.draft) !== before) {
        this.history.push(before);
        this.selected = null;
        this.changed();
      } else {
        this.selected = sel;
        this.active = sel[0];
        this.redraw();
      }
    });
    this.render();
  }

  body() {
    return { inclusion: this.draft[0], exclusions: this.draft.slice(1).filter((r) => r.length),
      zone_width_m: this.zone, delay_s: this.delay, name: this.name };
  }

  async validate() {
    if (!this.draft || this.draft[0].length < 3) return;
    const asked = JSON.stringify(this.body());
    try {
      const r = await api("fences/validate", this.body());
      if (this.draft && JSON.stringify(this.body()) === asked) { this.check = r; this.render(); }
    } catch (e) { toast(e.message); }
  }

  async send(accept) {
    try {
      const r = await api("fences", { ...this.body(), accept_warnings: accept });
      toast(`Fence ${r.version} is on its way to the collars`);
      this.stop();
      this.app.refresh();
    } catch (e) {
      if (e.status === 409) this.confirm = e.body.warnings;
      else if (e.status === 422) this.check = { ok: false, errors: e.body.errors ?? [e.message], warnings: [] };
      else toast(e.message);
      this.render();
    }
  }

  render() {
    if (this.app.tab !== "fence") return;
    // Typing must survive the five-second refresh.
    if (this.app.panel.contains(document.activeElement) && document.activeElement.matches("input, select")) return;
    this.app.panel.replaceChildren(...(this.draft ? this.editor() : this.overview()).filter(Boolean));
  }

  overview() {
    const f = this.app.state?.fence;
    const current = f?.current ?? f?.next;
    const out = viewOnly() ? [] : [h("div", { class: "row" },
      current && h("button", { class: "primary grow", onclick: () =>
        this.start(structuredClone(current.rings), current.zone_width_m) }, "Edit fence"),
      h("button", { class: current ? "grow" : "primary grow", onclick: () => this.start([[]]) }, "Draw new"))];
    if (!f) return [...out, h("p", { class: "muted" }, viewOnly()
      ? "No fence yet." : "No fence yet. Draw one: tap the map at each corner.")];
    const d = f.delivery;
    const part = (n, color) => n > 0 && h("i", { style: `flex:${n};background:${color}` });
    out.push(h("div", { class: "card" },
      h("b", {}, `Fence ${d.version}`),
      f.next && h("div", { class: "muted" }, f.next.active_from > this.app.state.ranch_time
        ? `Switches on ${when(f.next.active_from)}` : "Switching on now"),
      h("div", { class: "bar", style: "margin:8px 0" }, part(d.running, "var(--ok)"), part(d.stored, "var(--series)"),
        part(d.waiting, "var(--warn)")),
      h("div", {}, `${d.running} running · ${d.stored} stored · ${d.waiting} not yet received (of ${d.target})`),
      h("button", { style: "margin-top:8px", onclick: () => this.who(d.version) }, "Which collars?"),
      this.whoList));
    out.push(h("h2", {}, "Earlier fences"), this.pastList ?? h("p", { class: "muted" }, "Loading…"));
    if (this.pastFor !== d.version) this.loadPast(d.version);
    return out;
  }

  async who(version) {
    const r = await api(`fences/${version}`);
    const behind = r.collars.filter((c) => c.status !== "running");
    this.whoList = h("ul", { class: "plain" }, behind.length ? behind.map((c) =>
      h("li", {}, `${c.name}: ${c.status === "stored" ? "stored, not running yet" : "waiting"}`))
      : h("li", { class: "ok" }, "Every collar is running it."));
    this.render();
  }

  async loadPast(version) {
    this.pastFor = version;
    this.whoList = null;
    const list = await api("fences");
    this.pastList = h("ul", { class: "plain" }, list.map((f) => h("li", { class: "row" },
      h("span", { class: "grow" }, `${f.version}. ${f.name || "fence"} · ${when(f.active_from)}`),
      !viewOnly() && h("button", { onclick: () => this.start(structuredClone(f.rings), f.zone_width_m) }, "Reuse"))));
    this.render();
  }

  editor() {
    const ring = this.draft[this.active];
    const ready = this.draft[0].length >= 3 && this.draft.every((r, i) => i === 0 || !r.length || r.length >= 3);
    const hint = ring.length < 3 ? `Tap the map at each corner of the ${this.active ? "keep-out area" : "fence"}.`
      : "Drag corners to move them. Small dots add a corner. Tap a corner to select it.";
    const number = (v) => this.draft && Number.isFinite(v);
    const preview = this.check?.preview;
    return [
      h("p", { class: "muted" }, hint),
      h("div", { class: "row" },
        h("button", { disabled: !this.history.length, onclick: () => {
          this.draft = JSON.parse(this.history.pop());
          this.active = Math.min(this.active, this.draft.length - 1);
          this.selected = null;
          this.changed();
        } }, "Undo"),
        h("button", { disabled: !this.selected, onclick: () => {
          const [r, i] = this.selected;
          this.remember();
          this.draft[r].splice(i, 1);
          if (r && !this.draft[r].length) { this.draft.splice(r, 1); this.active = 0; }
          this.selected = null;
          this.changed();
        } }, "Delete corner"),
        h("button", { disabled: this.draft.length > 8 || this.draft[0].length < 3, onclick: () => {
          this.remember();
          if (this.draft.at(-1).length) this.draft.push([]);
          this.active = this.draft.length - 1;
          this.selected = null;
          this.changed();
        } }, "+ Keep-out"),
        this.draft.length > 1 && h("button", { onclick: () => {
          this.remember();
          this.draft.splice(this.active || this.draft.length - 1, 1);
          this.active = 0;
          this.selected = null;
          this.changed();
        } }, "Remove keep-out")),
      h("label", { class: "field" }, "Warning zone (m)", h("input", { type: "number", min: 5, max: 50, step: 1,
        value: this.zone, onchange: (e) => { if (number(+e.target.value)) { this.zone = +e.target.value; e.target.blur(); this.changed(); } } })),
      h("label", { class: "field" }, "Switch on", h("select", { onchange: (e) => { this.delay = +e.target.value; e.target.blur(); this.changed(); } },
        [[0, "as each collar gets it"], [1800, "in 30 minutes"], [7200, "in 2 hours"], [43200, "in 12 hours"],
          [86400, "in a day"]].map(([v, t]) => h("option", { value: v, selected: v === this.delay }, t)))),
      h("label", { class: "field" }, "Name", h("input", { maxlength: 80, value: this.name, placeholder: "optional",
        oninput: (e) => { this.name = e.target.value; } })),
      preview && h("section", {class: "card"},
        h("h2", {}, "Move preview"),
        h("p", {}, `${preview.inside} inside the target · ${preview.outside} outside · ${preview.uncertain} without a recent fix`),
        h("p", {class: "muted"}, "Based on last collar fixes. Animals can move before activation."),
        h("p", {}, preview.lead_s > 0 ? `Scheduled for ${when(preview.activate_at)}` : "Activate on delivery"),
        preview.lead_s > 0 && preview.lead_s < preview.report_interval_min * 60 &&
          h("p", {class: "warn"}, "Less than one report interval. Some collars may miss the scheduled move.")),
      this.check && h("ul", { class: "plain" },
        this.check.errors.map((t) => h("li", { class: "bad" }, `✕ ${t}`)),
        this.check.warnings.map((t) => h("li", { class: "warn" }, `! ${t}`)),
        this.check.ok && !this.check.warnings.length && h("li", { class: "ok" }, "✓ This fence can be sent")),
      this.confirm && h("div", { class: "card" }, h("b", {}, "Send it anyway?"),
        h("ul", { class: "plain" }, this.confirm.map((t) => h("li", { class: "warn" }, `! ${t}`)))),
      h("div", { class: "row" },
        h("button", { class: "primary grow", disabled: !ready || (this.check && !this.check.ok),
          onclick: () => this.send(Boolean(this.confirm)) }, this.confirm ? "Send anyway" : "Send to collars"),
        h("button", { onclick: () => this.stop() }, "Cancel")),
    ];
  }
}
