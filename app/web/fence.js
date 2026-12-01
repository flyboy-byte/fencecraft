// The fence tab: the paddock the herd is in, the saved paddocks (#90) and moving the herd between them; marks; and,
// tucked away, sending a fence straight to the collars. Drawing is shared: a paddock is checked by the same rules.
import { ago, api, fenceReadiness, h, paddockSize, toast, viewOnly, when } from "./ui.js";
import { Marks } from "./marks.js";
import { MoveHerd } from "./move.js";

// Rotational grazing at a glance (A10, paddocks.grazing): how long the herd has been in, or how long it has rested.
const days = (s) => s < 86400 ? `${Math.max(1, Math.round(s / 3600))} h` : `${Math.round(s / 86400)} d`;
function paddockUse(p, now) {
  if (p.herd_here && p.since) return ` · in ${days(now - p.since)}`;
  if (p.left) return ` · rested ${days(now - p.left)}`;
  return p.grazed_s_90d ? "" : " · not grazed yet";
}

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
    this.mode = "fence"; // what the drawing is for: "fence" (send to collars) or "paddock" (save)
    this.paddock = null; // the saved paddock being edited, if any
    this.marks = new Marks(app);
    this.herdMove = new MoveHerd(app, this);
  }

  // A tap on the map adds a corner to the ring being drawn, or places a mark.
  tap(point) {
    if (this.herdMove.draft) return this.herdMove.tap(point);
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

  start(rings, zone, { mode = "fence", paddock = null, name = "" } = {}) {
    this.herdMove.stop();
    this.marks.cancel();
    this.size = null;
    this.mode = mode;
    this.paddock = paddock;
    this.name = name;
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
    const shape = { inclusion: this.draft[0], exclusions: this.draft.slice(1).filter((r) => r.length),
      zone_width_m: this.zone };
    return this.mode === "paddock" ? { ...shape, name: this.name.trim() || "Paddock" }
      : { ...shape, delay_s: this.delay, name: this.name };
  }

  get checkPath() { return this.mode === "paddock" ? "paddocks/validate" : "fences/validate"; }

  async validate() {
    if (!this.draft || this.draft[0].length < 3) return;
    const asked = JSON.stringify(this.body());
    try {
      const r = await api(this.checkPath, this.body());
      if (this.draft && JSON.stringify(this.body()) === asked) {
        this.check = r;
        this.size = r.size;
        this.showSize();
        this.render();
      }
    } catch (e) { toast(e.message); }
  }

  async save() {
    if (!this.name.trim()) { toast("Give the paddock a name"); return; }
    try {
      const r = await api(this.paddock ? `paddocks/${this.paddock.id}` : "paddocks", this.body());
      toast(r.warnings?.length ? `Saved ${r.name}. ${r.warnings.join(". ")}` : `Saved ${r.name}`);
      this.stop();
      this.app.refresh(true);
    } catch (e) {
      if (e.status === 422) this.check = { ok: false, errors: e.body?.errors ?? [e.message], warnings: [] };
      else toast(e.message);
      this.render();
    }
  }

  async removePaddock() {
    if (!confirm(`Delete the paddock ${this.paddock.name}? A fence already sent from it stays as it is.`)) return;
    try { await api(`paddocks/${this.paddock.id}`, undefined, "DELETE"); } catch (e) { toast(e.message); return; }
    this.stop();
    this.app.refresh(true);
  }

  // "Put the herd here now": the paddock becomes the herd's fence at once, no walking.
  async putHerd(paddock, accept = false) {
    if (!accept && !confirm(`Switch the herd's fence to ${paddock.name} now? Cows outside it get no cues until they `
      + "walk in. To walk them there, use Move herd.")) return;
    const move = this.herdMove.running;
    if (move && !confirm(`The herd is moving to ${move.name}. This ends that move. Go on?`)) return;
    try {
      await api(`paddocks/${paddock.id}/send`, { accept_warnings: accept });
      toast(`${paddock.name} is on its way to the collars`);
      this.stop();
      this.app.refresh(true);
    } catch (e) {
      if (e.status === 409 && Array.isArray(e.body?.warnings)) {
        if (confirm(`${e.body.warnings.join(". ")}. Send anyway?`)) return this.putHerd(paddock, true);
      } else toast(e.message);
    }
  }

  // A4: a group gets the paddock as a fence of its own; the rest of the herd stays where it is.
  // Strip grazing (A9, engine/strips.py): the front steps forward on a schedule until the paddock is open.
  stripCard() {
    const st = this.app.state.strip, d = this.stripDraft;
    const HEAD = { N: "north", E: "east", S: "south", W: "west" };
    if (d) {
      const sel = (label, key, options) => h("label", { class: "field" }, label, h("select", {
        onchange: (e) => { d[key] = e.target.value; } }, options.map(([v, t]) => h("option", { value: v, selected: String(v) === String(d[key]) }, t))));
      return h("div", { class: "card" }, h("b", {}, `Strip graze ${d.paddock.name}`),
        h("div", { class: "muted" }, "The herd gets the first strip now, reaching just past where they are; the "
          + "front then steps forward on a schedule until the whole paddock is open. Nothing closes behind them."),
        sel("Front moves", "heading", Object.entries(HEAD).map(([k, v]) => [k, `to the ${v}`])),
        sel("Each step", "step", [[25, "25 m"], [50, "50 m"], [100, "100 m"], [200, "200 m"]]),
        sel("Every", "every", [[6, "6 hours"], [12, "12 hours"], [24, "day"], [48, "2 days"], [72, "3 days"]]),
        h("div", { class: "row" },
          h("button", { class: "primary", onclick: () => this.startStrip(false) }, "Start"),
          h("button", { onclick: () => { this.stripDraft = null; this.app.refresh(true); } }, "Cancel")));
    }
    if (!st || (st.state === "stopped" && st.reason === "Stopped by hand.")) return null;
    const open = `${Math.round(st.depth_m)} of ${Math.round(st.length_m)} m open`;
    return h("div", { class: "card" },
      h("b", {}, `Strip grazing ${st.name}`),
      h("div", {}, st.state === "running" ? `Strip ${st.n} · ${open} · next step ${when(st.next_at)}`
        : st.state === "complete" ? `Finished: the whole paddock is open (${st.n} strips).` : st.reason),
      st.state === "running" && h("div", { class: "muted" }, `The front moves ${st.step_m} m ${HEAD[st.heading]} every `
        + `${st.every_s / 3600} h.`),
      st.state === "running" && !viewOnly() && h("button", { onclick: async () => {
        if (!confirm("Stop strip grazing? The herd keeps the strip it has.")) return;
        await api("strip/stop", {}); this.app.refresh(true);
      } }, "Stop"));
  }

  async startStrip(accept) {
    const d = this.stripDraft;
    try {
      await api("strip", { paddock_id: d.paddock.id, heading: d.heading, step_m: +d.step, every_h: +d.every,
        accept_warnings: accept });
      this.stripDraft = null;
      toast(`The first strip of ${d.paddock.name} is on its way to the collars`);
      this.app.refresh(true);
    } catch (e) {
      if (e.status === 409 && Array.isArray(e.body?.warnings)) {
        if (confirm(`${e.body.warnings.join(". ")}. Start anyway?`)) return this.startStrip(true);
      } else toast(e.message);
    }
  }

  async putGroup(paddock, groupId = null, accept = false) {
    const groups = this.app.state.groups ?? [];
    if (groupId === null) {
      const list = groups.map((g, i) => `${i + 1}. ${g.name} (${g.count})`).join("\n");
      const pick = prompt(`Put which group in ${paddock.name}? Its fence switches now; cows outside it get no cues `
        + `until they walk in.\n${list}`, "1");
      const g = groups[Number(pick) - 1];
      if (!g) return;
      groupId = g.id;
    }
    try {
      await api(`paddocks/${paddock.id}/send`, { group_id: groupId, accept_warnings: accept });
      toast(`${paddock.name} is on its way to the group's collars`);
      this.app.refresh(true);
    } catch (e) {
      if (e.status === 409 && Array.isArray(e.body?.warnings)) {
        if (confirm(`${e.body.warnings.join(". ")}. Send anyway?`)) return this.putGroup(paddock, groupId, true);
      } else toast(e.message);
    }
  }

  async send(accept) {
    if (this.mode === "paddock") return this.save();
    const move = this.herdMove.running;
    if (move && !confirm(`The herd is moving to ${move.name}. Sending this fence ends that move. Send it?`)) return;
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
    const parts = this.draft ? this.editor() : this.herdMove.draft ? this.herdMove.editor() : this.overview();
    this.app.panel.replaceChildren(
      ...(this.app.state?.land ? [h("p", { class: "muted land-note" },
        "Brown dashed outline: simulated land boundary. Keep paddocks and lanes inside it.")] : []),
      ...parts.filter(Boolean));
  }

  overview() {
    const f = this.app.state?.fence;
    const current = f?.current ?? f?.next;
    const saved = this.app.state?.paddocks ?? [];
    const home = saved.find((p) => p.herd_here);
    const out = [];
    if (f) {
      const status = fenceReadiness(f, this.app.state.ranch_time);
      const d = status.delivery;
      const part = (n, color) => n > 0 && h("i", { style: `flex:${n};background:${color}` });
      out.push(h("div", { class: "card" },
        h("span", { class: "muted" }, "The herd is in"),
        h("div", {}, h("b", {}, home ? home.name : status.name),
          !home && !this.herdMove.running && h("span", { class: "muted" }, " · not a saved paddock")),
        h("div", {class: status.remaining || this.app.sandboxWaiting() ? "warn" : "muted"},
          this.app.sandboxWaiting() ? `Last known delivery · ${status.label}` : status.label),
        status.time && h("div", {class: "muted"}, `Scheduled for ${status.time}`),
        h("div", { class: "bar", style: "margin:8px 0" }, part(d.running, "var(--ok)"), part(d.stored, "var(--series)"),
          part(d.waiting, "var(--warn)")),
        h("div", {}, `${d.running} running · ${d.stored} stored · ${d.waiting} not yet received (of ${d.target})`),
        f.current?.size && h("div", { class: "paddock-size" }, `${f.next ? "Now: " : ""}${paddockSize(f.current.size)}`),
        f.next?.size && h("div", { class: "paddock-size" }, `Next: ${paddockSize(f.next.size)}`),
        !this.herdMove.running && f.own?.map((own) => h("div", { class: "warn" }, `${own.collars.length === 1 ? "1 animal has" :
          `${own.collars.length} animals have`} another fence: ${own.name || `Fence ${own.version}`} · ${
          own.delivery.running} running it`)),
        h("div", { class: "row" },
          h("button", { onclick: () => this.openDelivery(d.version) }, "Which collars?"),
          !viewOnly() && !home && current && !this.herdMove.running && h("button", { onclick: () =>
            this.saveCurrent(current) }, "Save as paddock")),
        this.deliveryVersion === d.version && this.deliveryDetails(status)));
    }
    out.push(this.herdMove.card());
    out.push(this.stripCard());
    out.push(h("h2", {}, "Paddocks"));
    const others = saved.filter((p) => !p.herd_here);
    if (!saved.length) out.push(h("p", { class: "muted" }, viewOnly() ? "No saved paddocks." :
      "No saved paddocks yet. Draw the paddocks you graze, once; then move the herd between them."));
    else out.push(h("ul", { class: "plain paddocks" }, saved.map((p) => h("li", { class: "row" },
      h("span", { class: "grow" }, h("b", {}, p.name), h("span", { class: "muted" },
        ` · ${paddockSize(p.size)?.split(" · ")[0] ?? ""}${paddockUse(p, this.app.state.ranch_time)}`)),
      p.herd_here ? h("span", { class: "ok" }, "Herd is here") : !viewOnly() && h("button", { class: "primary",
        disabled: Boolean(this.herdMove.running) || !current || this.app.sandboxWaiting(),
        onclick: () => this.herdMove.start(p) }, "Move herd here"),
      !viewOnly() && (this.app.state.groups ?? []).length > 0 && h("button", { onclick: () => this.putGroup(p) },
        "Put a group here"),
      !viewOnly() && h("button", { disabled: Boolean(this.herdMove.running), onclick: () => {
        this.stripDraft = { paddock: p, heading: "N", step: 50, every: 24 };
        this.app.refresh(true);
      } }, "Strip graze"),
      !viewOnly() && h("button", { "aria-label": `Edit ${p.name}`, onclick: () =>
        this.start(structuredClone(p.rings), p.zone_width_m, { mode: "paddock", paddock: p, name: p.name }) }, "Edit")))));
    if (!viewOnly()) {
      out.push(h("div", { class: "row" }, h("button", { class: saved.length ? "grow" : "primary grow",
        onclick: () => this.start([[]], null, { mode: "paddock" }) }, "+ Draw a paddock")));
      if (saved.length && !others.length) out.push(h("p", { class: "muted" },
        "Draw another paddock to move the herd to."));
    }
    out.push(this.marks.card());
    if (!viewOnly() || f) out.push(h("details", { class: "advanced", open: this.advancedOpen,
      ontoggle: (e) => {
        this.advancedOpen = e.target.open;
        if (e.target.open && f && this.pastFor !== f.delivery.version) this.loadPast(f.delivery.version);
      } },
      h("summary", {}, "Advanced: send a fence straight to the collars"),
      !viewOnly() && h("p", { class: "muted" }, "This replaces the herd's fence. Cows outside the new line get no cues "
        + "until they walk in. To walk them somewhere new, save it as a paddock and use Move herd."),
      !viewOnly() && h("div", { class: "row" },
        current && h("button", { class: "grow", onclick: () =>
          this.start(structuredClone(current.rings), current.zone_width_m) }, "Edit the herd's fence"),
        h("button", { class: "grow", onclick: () => this.start([[]]) }, "Draw a fence to send")),
      f && h("h2", {}, "Earlier fences"), f && (this.pastList ?? h("p", { class: "muted" }, "Loading…"))));
    return out;
  }

  async saveCurrent(current) {
    const name = prompt("Name this paddock", current.name && !/^(sim owner|Simulated rotation)$/.test(current.name)
      ? current.name : "");
    if (!name?.trim()) return;
    try {
      await api("paddocks", { name: name.trim(), inclusion: current.rings[0], exclusions: current.rings.slice(1),
        zone_width_m: current.zone_width_m, herd_fence: true });
      toast(`Saved ${name.trim()}: the herd is in it`);
      this.app.refresh(true);
    } catch (e) { toast(e.body?.errors?.join("; ") ?? e.message); }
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

  editor() {
    const ring = this.draft[this.active];
    const ready = this.draft[0].length >= 3 && this.draft.every((r, i) => i === 0 || !r.length || r.length >= 3);
    const paddock = this.mode === "paddock";
    const hint = ring.length < 3 ? `Tap the map at each corner of the ${this.active ? "keep-out area" :
      paddock ? "paddock" : "fence"}.` : "Drag corners to move them. Small dots add a corner. Tap a corner to select it.";
    const number = (v) => this.draft && Number.isFinite(v);
    const preview = this.check?.preview;
    this.sizeLine = h("p", { class: "paddock-size", role: "status" });
    this.showSize();
    return [
      h("h2", {}, paddock ? (this.paddock ? `Edit ${this.paddock.name}` : "New paddock") : "Fence to send to the collars"),
      paddock && h("p", { class: "muted" }, "Saving a paddock sends nothing to the collars. Move the herd into it from "
        + "the paddock list."),
      paddock && h("label", { class: "field" }, "Name", h("input", { maxlength: 60, value: this.name,
        placeholder: "e.g. North 40", oninput: (e) => { this.name = e.target.value; } })),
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
      !paddock && h("label", { class: "field" }, "Switch on", h("select", { onchange: (e) => { this.delay = +e.target.value; e.target.blur(); this.changed(); } },
        [[0, "as each collar gets it"], [1800, "in 30 minutes"], [7200, "in 2 hours"], [43200, "in 12 hours"],
          [86400, "in a day"]].map(([v, t]) => h("option", { value: v, selected: v === this.delay }, t)))),
      !paddock && h("label", { class: "field" }, "Name", h("input", { maxlength: 80, value: this.name, placeholder: "optional",
        oninput: (e) => { this.name = e.target.value; } })),
      !paddock && preview && h("section", {class: "card"},
        h("h2", {}, "Before you send it"),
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
        this.check.ok && !this.check.warnings.length && h("li", { class: "ok" },
          paddock ? "✓ A collar can hold this paddock" : "✓ This fence can be sent")),
      this.confirm && h("div", { class: "card" }, h("b", {}, "Send it anyway?"),
        h("ul", { class: "plain" }, this.confirm.map((t) => h("li", { class: "warn" }, `! ${t}`)))),
      this.app.sandboxWaiting() && h("p", {class: "warn"}, "Waiting for a fresh simulator report. You can still edit this draft."),
      paddock ? h("div", { class: "row" },
        h("button", { class: "primary grow", disabled: !ready || (this.check && !this.check.ok),
          onclick: () => this.save() }, "Save paddock"),
        h("button", { onclick: () => this.stop() }, "Cancel")) :
        h("div", { class: "row" },
          h("button", { class: "primary grow", disabled: !ready || this.app.sandboxWaiting() || (this.check && !this.check.ok),
            onclick: () => this.send(Boolean(this.confirm)) }, this.confirm ? "Send anyway" : "Send to collars"),
          h("button", { onclick: () => this.stop() }, "Cancel")),
      paddock && this.paddock && h("div", { class: "row" },
        !this.paddock.herd_here && h("button", { class: "grow", disabled: this.app.sandboxWaiting(),
          onclick: () => this.putHerd(this.paddock) }, "Put the herd here now"),
        h("button", { class: "grow bad", onclick: () => this.removePaddock() }, "Delete paddock")),
    ];
  }
}
