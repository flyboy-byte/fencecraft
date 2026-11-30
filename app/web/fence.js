// The fence tab: draw or edit, check against the collar's rules, send, and watch it reach every collar.
import { ago, api, fenceReadiness, h, paddockSize, sandboxPage, toast, viewOnly, when } from "./ui.js";
import { Marks } from "./marks.js";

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
    this.size = null;
    this.marks = new Marks(app);
  }

  // A tap on the map adds a corner to the ring being drawn, or places a mark.
  tap(point) {
    if (!this.draft) return this.marks.tap(point);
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
    this.marks.cancel();
    this.size = null;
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
    this.moving = false;
    if (this.draft[0].length < 3) this.size = null;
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
    }, () => this.measureWhileMoving());
    this.render();
  }

  // Acres and fence length follow a corner while it is dragged. A few checks a second are plenty.
  async measureWhileMoving() {
    this.moving = true;
    if (this.measuring || Date.now() - (this.measuredAt ?? 0) < 300 || this.draft[0].length < 3) return;
    this.measuring = true;
    try {
      const r = await api("fences/validate", this.body());
      if (this.draft && this.moving) { this.size = r.size; this.showSize(); } // after the drop, validate() answers
    } catch { /* the check after the drop reports any trouble */ }
    finally {
      this.measuring = false;
      this.measuredAt = Date.now();
    }
  }

  showSize() {
    if (this.sizeLine) this.sizeLine.textContent = paddockSize(this.size) ?? "Acres show once there is a shape.";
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
      if (this.draft && JSON.stringify(this.body()) === asked) {
        this.check = r;
        this.size = r.size;
        this.showSize();
        this.render();
      }
    } catch (e) { toast(e.message); }
  }

  async send(accept) {
    try {
      const r = await api("fences", { ...this.body(), accept_warnings: accept });
      toast(`Fence ${r.version} is on its way to the collars`);
      this.stop();
      this.app.refresh();
    } catch (e) {
      if (e.status === 409 && Array.isArray(e.body?.warnings)) this.confirm = e.body.warnings;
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
      ? "No fence yet." : "No fence yet. Draw one: tap the map at each corner."), this.marks.card()];
    const status = fenceReadiness(f, this.app.state.ranch_time);
    const d = status.delivery;
    const part = (n, color) => n > 0 && h("i", { style: `flex:${n};background:${color}` });
    out.push(h("div", { class: "card" },
      h("b", {}, status.name),
      h("div", {class: status.remaining || this.app.sandboxWaiting() ? "warn" : "muted"},
        this.app.sandboxWaiting() ? `Last known delivery · ${status.label}` : status.label),
      status.time && h("div", {class: "muted"}, `Scheduled for ${status.time}`),
      h("div", { class: "bar", style: "margin:8px 0" }, part(d.running, "var(--ok)"), part(d.stored, "var(--series)"),
        part(d.waiting, "var(--warn)")),
      h("div", {}, `${d.running} running · ${d.stored} stored · ${d.waiting} not yet received (of ${d.target})`),
      f.current?.size && h("div", { class: "paddock-size" }, `${f.next ? "Now: " : ""}${paddockSize(f.current.size)}`),
      f.next?.size && h("div", { class: "paddock-size" }, `Next: ${paddockSize(f.next.size)}`),
      f.own?.map((own) => h("div", { class: "warn" }, `${own.collars.length === 1 ? "1 animal has" :
        `${own.collars.length} animals have`} another fence: ${own.name || `Fence ${own.version}`} · ${
        own.delivery.running} running it`)),
      h("button", { style: "margin-top:8px", onclick: () => this.openDelivery(d.version) }, "Which collars?"),
      this.deliveryVersion === d.version && this.deliveryDetails(status)));
    if (sandboxPage) out.push(this.stagedMoveCard());
    out.push(this.marks.card());
    out.push(h("h2", {}, "Earlier fences"), this.pastList ?? h("p", { class: "muted" }, "Loading…"));
    if (this.pastFor !== d.version) this.loadPast(d.version);
    return out;
  }

  openDelivery(version) {
    this.deliveryVersion = version;
    this.deliveryFetched = 0;
    this.render();
    this.refreshDelivery();
  }

  async refreshDelivery() {
    const version = this.deliveryVersion;
    if (version == null || version !== this.app.state?.fence?.delivery.version || this.deliveryRequest
        || Date.now() - this.deliveryFetched < 4500) return;
    this.deliveryRequest = true;
    try {
      const data = await api(`fences/${version}`);
      this.deliveryError = null;
      if (this.deliveryVersion === version) this.deliveryData = data;
    } catch (error) {
      this.deliveryError = error.message;
    } finally {
      this.deliveryFetched = Date.now();
      this.deliveryRequest = false;
      this.render();
    }
  }

  deliveryDetails(status) {
    const data = this.deliveryData;
    if (data?.version !== status.delivery.version) return h("p", {class: "muted"}, this.deliveryError ?? "Loading collars…");
    const labels = {running: "Active", stored: "Stored", waiting: "Waiting"};
    const order = {waiting: 0, stored: 1, running: 2};
    const collars = [...data.collars].sort((a, b) => order[a.status] - order[b.status] ||
      a.name.localeCompare(b.name, undefined, {numeric: true}));
    return h("div", {class: "fence-collars"},
      h("button", {onclick: () => { this.deliveryVersion = null; this.render(); }}, "Hide collar list"),
      collars.length ? h("ul", {class: "plain"}, collars.map((collar) =>
        h("li", {class: "row"},
          h("span", {class: "grow"}, h("b", {}, collar.name),
            h("span", {class: "muted"}, ` · heard ${ago(collar.last_rx, this.app.state.ranch_time)}`)),
          h("span", {class: collar.status === "waiting" ? "warn" : "muted"}, labels[collar.status]),
          h("button", {onclick: () => this.app.show(collar.id), "aria-label": `Show ${collar.name} on map`}, "Map"))))
        : h("p", {class: "muted"}, "No collars to show."));
  }

  async loadPast(version) {
    this.pastFor = version;
    try {
      const list = await api("fences");
      if (this.pastFor !== version) return;
      this.savedFences = list;
      this.pastList = h("ul", { class: "plain" }, list.map((f) => h("li", { class: "row" },
        h("span", { class: "grow" },
          `${f.version}. ${f.name || "fence"} · ${when(f.active_from)}${f.herd ? "" : " · some animals"}`),
        !viewOnly() && h("button", { onclick: () => this.start(structuredClone(f.rings), f.zone_width_m) }, "Reuse"))));
    } catch (error) {
      if (this.pastFor !== version) return;
      this.pastList = h("div", {class: "row"},
        h("span", {class: "grow"}, error.message),
        h("button", {onclick: () => this.loadPast(version)}, "Retry"));
    }
    this.render();
  }

  async refreshMove() {
    if (!sandboxPage || this.moveRequest) return;
    this.moveRequest = true;
    try {
      this.move = await api("move");
      this.moveError = null;
    } catch (error) { this.moveError = error.message; }
    finally {
      this.moveRequest = false;
      this.render();
    }
  }

  stagedMoveCard() {
    const plan = this.move;
    const fences = (this.savedFences ?? []).filter((fence) => fence.herd); // a stage moves the herd
    const card = h("section", {class: "card"});
    card.append(h("h2", {}, "Staged move"));
    if (plan) {
      const state = {running: "In progress", stopped: "Stopped", complete: "Complete"}[plan.state];
      card.append(h("p", {}, state),
        h("p", {class: "muted"}, "Stages confirm fence activation. Check animal locations to see where the herd actually is."),
        h("ol", {}, plan.stages.map((stage, index) => h("li", {},
          stage.name || `Fence ${stage.version}`, index < plan.index ? " · Complete" :
          index === plan.index && plan.state === "running" ? " · Current stage" : ""))));
      if (plan.reason) card.append(h("p", {class: "muted", role: "status"}, plan.reason));
      if (plan.issued?.warnings.length) card.append(h("ul", {class: "plain"},
        plan.issued.warnings.map((warning) => h("li", {class: "warn"}, warning))));
      if (plan.state === "running") {
        card.append(h("button", {onclick: async () => {
          if (!confirm("Stop the later stages? The fence already sent will stay scheduled.")) return;
          try { this.move = await api("move/stop", {}); this.render(); }
          catch (error) { toast(error.message); }
        }}, "Stop after current fence"));
        return card;
      }
    }
    if (fences.length < 2) {
      card.append(h("p", {class: "muted"}, "Use two or more saved fences to make a staged move."));
      return card;
    }
    if (!this.moveDraft) {
      const ready = this.app.sandbox?.clock?.status === "ready";
      card.append(h("button", {disabled: !ready, onclick: () => {
        this.moveDraft = [{version: fences[1].version, hold_s: 3600}, {version: fences[0].version, hold_s: 0}];
        this.render();
      }}, "Plan a staged move"));
      if (!ready) card.append(h("p", {class: "muted"}, "Waiting for a fresh simulator report."));
      if (this.moveError) card.append(h("p", {class: "warn"}, this.moveError));
      return card;
    }
    const draft = this.moveDraft;
    const start = async (event) => {
      event.preventDefault();
      if (this.sendingMove) return;
      if (!confirm("Send these fences in order? Each stage waits for all collars to confirm before continuing.")) return;
      this.sendingMove = true;
      event.submitter.disabled = true;
      try {
        this.move = await api("move", {stages: draft});
        this.moveDraft = null;
        this.render();
      } catch (error) { toast(error.message); }
      finally { this.sendingMove = false; event.submitter.disabled = false; }
    };
    card.append(h("form", {onsubmit: start},
      h("p", {class: "muted"}, "The hold starts when all active collars confirm the current stage. The next fence is sent after the hold."),
      draft.map((entry, index) =>
        h("div", {class: "row stage-row"},
          h("label", {}, `Stage ${index + 1}`, h("select", {onchange: (e) => { entry.version = Number(e.target.value); }},
            fences.map((fence) => h("option", {value: fence.version, selected: fence.version === entry.version},
              fence.name || `Fence ${fence.version}`)))),
          h("label", {}, "Hold (min)", h("input", {type: "number", required: true, min: 0, max: 10080, step: 1,
            value: entry.hold_s / 60, oninput: (e) => { entry.hold_s = Number(e.target.value) * 60; }})),
          draft.length > 2 && h("button", {type: "button", onclick: () => {
            draft.splice(index, 1); this.render();
          }, "aria-label": `Remove stage ${index + 1}`}, "Remove"))),
      h("div", {class: "row"},
        h("button", {type: "button", disabled: draft.length === 6, onclick: () => {
          const next = fences.find((fence) => fence.version !== draft.at(-1).version);
          draft.push({version: next.version, hold_s: 0});
          this.render();
        }}, "Add stage"),
        h("button", {type: "button", onclick: () => { this.moveDraft = null; this.render(); }}, "Cancel"),
        h("button", {class: "primary", disabled: Boolean(this.sendingMove) || this.app.sandbox?.clock?.status !== "ready"},
        "Start staged move"))));
    return card;
  }

  editor() {
    const ring = this.draft[this.active];
    const ready = this.draft[0].length >= 3 && this.draft.every((r, i) => i === 0 || !r.length || r.length >= 3);
    const hint = ring.length < 3 ? `Tap the map at each corner of the ${this.active ? "keep-out area" : "fence"}.`
      : "Drag corners to move them. Small dots add a corner. Tap a corner to select it.";
    const number = (v) => this.draft && Number.isFinite(v);
    const preview = this.check?.preview;
    this.sizeLine = h("p", { class: "paddock-size", role: "status" });
    this.showSize();
    return [
      h("p", { class: "muted" }, hint),
      this.sizeLine,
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
        this.app.state?.fence?.current?.size && h("p", {}, `Now: ${paddockSize(this.app.state.fence.current.size)}`),
        this.size && h("p", {}, `This one: ${paddockSize(this.size)}`),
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
      this.app.sandboxWaiting() && h("p", {class: "warn"}, "Waiting for a fresh simulator report. You can still edit this draft."),
      h("div", { class: "row" },
        h("button", { class: "primary grow", disabled: !ready || this.app.sandboxWaiting() || (this.check && !this.check.ok),
          onclick: () => this.send(Boolean(this.confirm)) }, this.confirm ? "Send anyway" : "Send to collars"),
        h("button", { onclick: () => this.stop() }, "Cancel")),
    ];
  }
}
