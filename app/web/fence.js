// The fence tab: the paddock the herd is in, the saved paddocks (#90) and moving the herd between them; marks; and,
// tucked away, sending a fence straight to the collars. Drawing is shared: a paddock is checked by the same rules.
import { ago, api, choose, distance, fenceReadiness, h, icon, paddockSize, toast, canManage, viewOnly, when, whenDate } from "./ui.js";
import { Marks } from "./marks.js";
import { planPasture, reviewPanel, rotationReview } from "./planner.js";
import { MoveHerd } from "./move.js";
import { importPaddocks, paddockChip } from "./paddock.js";

// The next 8 weeks of a rotation as one strip: a block per stay, its width its days, a tick each Monday (#100).
const ROT_COLORS = ["#2f9e5c", "#1565c0", "#d08a1e", "#6a1b9a", "#00838f", "#c2185b", "#5d4037", "#827717"];
function rotationStrip(st, now) {
  if (st.state !== "running") return null;
  const span = 56 * 86400, end = now + span, blocks = [];
  const color = new Map();
  for (const x of st.steps) if (!color.has(x.paddock_id)) color.set(x.paddock_id, ROT_COLORS[color.size % ROT_COLORS.length]);
  const cur = st.steps.findIndex((x) => x.now);
  let t = now, i = cur;
  const first = st.steps[cur];
  let left = first.out - now;
  for (let guard = 0; t < end && guard < 200; guard++) {
    const x = st.steps[i];
    const d = Math.min(Math.max(left, 0), end - t);
    if (d > 0) blocks.push({ name: x.name, from: t, d, color: color.get(x.paddock_id) });
    t += d;
    i += 1;
    if (i >= st.steps.length) { if (!st.loop) break; i = 0; }
    left = st.steps[i].days * 86400;
  }
  const short = whenDate;  // "Jun 29", or "Day 12" on a sandbox's own clock
  return h("div", { class: "rotstrip" },
    h("div", { class: "rotbar" }, blocks.map((b) => h("div", { style: `flex:${b.d};background:${b.color}`,
      title: `${b.name}: ${short(b.from)} → ${short(b.from + b.d)}` }, b.d > 3 * 86400 ? b.name : ""))),
    h("div", { class: "rotticks" }, h("span", {}, "now"), h("span", {}, short(now + span / 2)), h("span", {}, short(end))),
    blocks.length && t < end ? h("div", { class: "muted" }, `The plan ends ${short(t)}; after that the herd stays put.`) : null);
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
    this.mode = "fence"; // what the drawing is for: "fence" (send to collars), "paddock" (save) or "lane" (O17: save for a rotation)
    this.lane = null; // with mode "lane": {from, to} saved paddocks it joins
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
    ring.push(this.app.map.snap(point));
    this.changed();
    return true;
  }

  // What new corners stick to: the other saved paddocks and the land boundary (map.snap).
  snapTargets() {
    const others = (this.app.state?.paddocks ?? []).filter((p) => p.id !== this.paddock?.id).map((p) => p.rings[0]);
    this.app.map.snapTo = [...others, ...(this.app.state?.land ? [this.app.state.land] : [])];
  }

  remember() {
    this.history.push(JSON.stringify(this.draft));
    if (this.history.length > 50) this.history.shift();
  }

  start(rings, zone, { mode = "fence", paddock = null, name = "", lane = null } = {}) {
    this.herdMove.stop();
    this.marks.cancel();
    this.size = null;
    this.mode = mode;
    this.paddock = paddock;
    this.lane = lane;
    this.name = name;
    this.draft = rings;
    this.history = [];
    this.active = 0;
    this.selected = null;
    if (zone) this.zone = zone;
    this.snapTargets();
    this.changed();
    this.app.draw();  // hide the paddock chips while drawing
  }

  stop() {
    this.draft = null;
    this.check = this.confirm = null;
    this.app.map.draft(null);
    this.render();
    this.app.draw();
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
    if (this.mode === "lane") return;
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
    if (this.mode === "lane") return { from_id: this.lane.from.id, to_id: this.lane.to.id, lane: this.draft[0] };
    const shape = { inclusion: this.draft[0], exclusions: this.draft.slice(1).filter((r) => r.length),
      zone_width_m: this.zone };
    return this.mode === "paddock" ? { ...shape, name: this.name.trim() || "Paddock" }
      : { ...shape, delay_s: this.delay, name: this.name };
  }

  get checkPath() { return { paddock: "paddocks/validate", lane: "lanes/validate" }[this.mode] ?? "fences/validate?details=true"; }

  // O17: draw the lane a rotation step needs, between two saved paddocks; nothing moves until the plan gets there.
  drawLane(from, to) {
    this.start([[]], null, { mode: "lane", lane: { from, to } });
    this.app.map.fit(from.rings[0].concat(to.rings[0]));
  }

  async saveLane() {
    const { from, to } = this.lane;
    try {
      const r = await api("lanes", this.body());
      toast(r.warnings?.length ? `Lane saved. ${r.warnings.join(". ")}` : `Lane saved: ${from.name} to ${to.name}`);
      const d = this.rotationDraft;
      if (d?.needsLane) d.needsLane = d.needsLane.filter(([a, b]) => !((a === from.id && b === to.id) || (a === to.id && b === from.id)));
      this.stop();
      this.app.refresh(true);
    } catch (e) {
      if (e.status === 422) this.check = { ok: false, errors: e.body?.errors ?? [e.message], warnings: [] };
      else toast(e.message);
      this.render();
    }
  }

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
    if (!confirm(`Remove ${this.paddock.name} from active paddocks? If it has been used, its grazing history is archived. A fence already sent stays as it is.`)) return;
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
      const seg = (label, key, options) => h("div", { class: "choice" }, h("span", { class: "eyebrow" }, label),
        h("div", { class: "seg", role: "radiogroup", "aria-label": label }, options.map(([v, t]) =>
          h("button", { class: String(v) === String(d[key]) ? "on" : "", role: "radio",
            "aria-checked": String(String(v) === String(d[key])),
            onclick: () => { d[key] = typeof d[key] === "number" ? Number(v) : v; this.render(); } }, t))));
      return h("section", { class: "card form" }, h("div", { class: "eyebrow" }, "Strip graze"),
        h("h2", {}, d.paddock.name),
        h("p", { class: "muted small" }, "The herd gets the first strip now, reaching just past where they are; the "
          + "front then steps forward on a schedule until the whole paddock is open. Nothing closes behind them."),
        seg("Front moves", "heading", Object.keys(HEAD).map((k) => [k, k])),
        seg("Each step", "step", [25, 50, 100, 200].map((m) => [m, distance(m)])),
        seg("Every", "every", [[6, "6 h"], [12, "12 h"], [24, "1 d"], [48, "2 d"], [72, "3 d"]]),
        h("p", { class: "summary" }, `${distance(d.step)} to the ${HEAD[d.heading]}, every ${d.every < 24 ? `${d.every} hours`
          : d.every === 24 ? "day" : `${d.every / 24} days`}`),
        h("div", { class: "row" },
          h("button", { class: "primary grow", onclick: () => this.startStrip(false) }, "Start strip grazing"),
          h("button", { onclick: () => { this.stripDraft = null; this.app.refresh(true); } }, "Cancel")));
    }
    if (!st || (st.state === "stopped" && st.reason === "Stopped by hand.")) return null;
    const open = `${distance(st.depth_m)} of ${distance(st.length_m)} open`;
    return h("div", { class: "card" },
      h("b", {}, `Strip grazing ${st.name}`),
      h("div", {}, st.state === "running" ? `Strip ${st.n} · ${open} · next step ${when(st.next_at)}`
        : st.state === "complete" ? `Finished: the whole paddock is open (${st.n} strips).` : st.reason),
      st.state === "running" && h("div", { class: "muted" }, `The front moves ${distance(st.step_m)} ${HEAD[st.heading]} every `
        + `${st.every_s / 3600} h.`),
      st.state === "running" && canManage() && h("button", { onclick: async () => {
        if (!confirm("Stop strip grazing? The herd keeps the strip it has.")) return;
        await api("strip/stop", {}); this.app.refresh(true);
      } }, "Stop"));
  }

  // Rotation plan (#100, engine/rotation.py): paddocks with days in each; the herd is moved on by itself.
  rotationCard() {
    const st = this.app.state.rotation, d = this.rotationDraft, saved = this.app.state.paddocks ?? [], self = this;
    const day = (t) => t ? when(t).replace(/,? \d+:\d+.*$/, "") : "–";
    if (d) {
      const review = h("div", { "aria-live": "polite" }, reviewPanel(d, saved));
      const resetWarnings = () => {
        d.needsLane = d.warnings = null;
        rows.parentElement?.querySelector(".lanes-needed")?.remove();
      };
      const changed = () => {
        resetWarnings();
        review.replaceChildren(reviewPanel(d, saved));
        start.disabled = Boolean(rotationReview(d, saved).error);
      };
      const rows = h("ol", { class: "steps" }, d.steps.map((step, i) => h("li", {},
        h("span", { class: "n" }, String(i + 1)),
        h("select", { "aria-label": `Paddock ${i + 1}`, onchange: (e) => { step.paddock_id = +e.target.value; changed(); } },
          !saved.some(p => p.id === step.paddock_id) && h("option", {disabled: true, selected: true}, "Unavailable"),
          saved.map((p) => h("option", { value: p.id, selected: p.id === step.paddock_id }, p.name))),
        h("label", { class: "days" }, h("input", { type: "number", min: 0.25, max: 365, step: 0.25, value: step.days,
          "aria-label": `Days in paddock ${i + 1}`, oninput: (e) => { step.days = +e.target.value; changed(); } }), "d"),
        h("button", { class: "ghost x", "aria-label": "Remove", onclick: () => { resetWarnings(); d.steps.splice(i, 1); this.render(); } }, "✕"))));
      const start = h("button", {class: "primary grow", disabled: Boolean(rotationReview(d, saved).error),
        onclick: () => go()}, "Start rotation");
      const go = async (accept = false) => {
        if (rotationReview(d, saved).error) return;
        try {
          await api("rotation", { steps: d.steps.map((x) => ({ paddock_id: x.paddock_id, days: x.days })), loop: d.loop,
            accept_warnings: accept === true });
          self.rotationDraft = null;
          toast("Rotation started");
          self.app.refresh(true);
        } catch (e) {
          // F12: what would stop a step later is said now, step by step; the plan can still start.
          if (e.status === 409 && Array.isArray(e.body?.warnings)) {
            // O17: a missing lane can be drawn from here; anything else is asked about as before.
            d.needsLane = e.body.needs_lane ?? [];
            if (d.needsLane.length) { d.warnings = e.body.warnings; self.render(); return; }
            if (confirm(`${e.body.warnings.join("\n")}\n\nStart anyway?`)) return go(true);
          } else toast(e.message);
        }
      };
      return h("section", { class: "card form" }, h("div", { class: "eyebrow" }, "Rotation"), h("h2", {}, "Rotation plan"),
        h("div", { class: "muted small" }, "The herd spends these days in each paddock, in order; when they're up, Move herd "
          + "starts to the next. Days count from when the herd is in. Paddocks that don't touch need a lane: one you "
          + "draw here when you start the plan, or the one you last used between them."),
        review, rows,
        d.needsLane?.length > 0 && h("div", { class: "lanes-needed" },
          h("p", { class: "warn small" }, "These paddocks don't touch, so the plan needs a lane between them:"),
          d.needsLane.map(([a, b]) => {
            const from = saved.find((p) => p.id === a), to = saved.find((p) => p.id === b);
            return from && to && h("div", { class: "row" }, h("span", { class: "grow" }, `${from.name} to ${to.name}`),
              h("button", { onclick: () => this.drawLane(from, to) }, "Draw lane"));
          }),
          // Codex #77: a deliberate start past the missing lanes (clearing the list only brought it back on Start)
          h("button", { class: "ghost small", onclick: () => {
            if (confirm(`${(d.warnings ?? []).join("\n")}\n\nStart anyway? The plan stops at a missing lane until you draw it.`)) go(true);
          } }, "Start without them")),
        h("div", { class: "row" },
          h("button", { class: "ghost add", onclick: () => { resetWarnings(); d.steps.push({ paddock_id: saved[0]?.id, days: 7 }); this.render(); } }, "+ Add paddock"),
          h("label", { class: "switch grow" }, "Start again at the top",
            h("button", { class: "toggle", role: "switch", "aria-checked": String(Boolean(d.loop)), "aria-label": "Start again at the top",
              onclick: () => { resetWarnings(); d.loop = !d.loop; this.render(); } }))),
        h("div", { class: "row" },
          start,
          h("button", { onclick: () => { this.rotationDraft = null; this.render(); } }, "Cancel")));
    }
    const edit = () => {
      const base = st?.state === "running" ? st.steps : saved.slice(0, 6).map((p) => ({ paddock_id: p.id, days: 7 }));
      this.rotationDraft = { steps: base.map((x) => ({ paddock_id: x.paddock_id, days: x.days })), loop: st?.loop ?? true };
      this.render();
    };
    if (!st || st.state === "stopped") {
      return saved.length >= 2 && canManage() && h("div", { class: "card" },
        h("div", { class: "row", style: "margin:0" }, h("b", { class: "grow" }, "Rotation plan"),
          h("button", { onclick: edit }, "Plan a rotation")),
        h("div", { class: "muted" }, "Set days in each paddock and the herd is moved on for you."));
    }
    const head = { running: "Rotation running", paused: "Rotation paused", complete: "Rotation finished" }[st.state];
    return h("section", { class: "card rotation" },
      h("div", { class: "row", style: "margin:0" },
        h("div", { class: "grow" }, h("div", { class: `eyebrow${st.state === "paused" ? " warn" : ""}` }, head),
          h("h2", {}, `${st.steps.length} paddocks${st.loop ? ", looping" : ""}`)),
        canManage() && h("button", { class: "small", onclick: edit }, st.state === "running" ? "Change" : "Plan again"),
        canManage() && st.state === "running" && h("button", { class: "small ghost bad", onclick: async () => {
          if (!confirm("Stop the rotation? The herd stays where it is.")) return;
          await api("rotation/stop", {}); this.app.refresh(true); } }, "Stop")),
      st.reason && h("div", { class: "checks" }, h("li", { class: "warn" }, st.reason)),
      h("ol", { class: "timeline" }, st.steps.map((x) => h("li", { class: x.now ? "now" : x.done ? "done" : "" },
        h("span", { class: "node" }, x.done ? "✓" : ""),
        h("button", { class: "link", onclick: () => this.app.openPaddock(x.paddock_id) }, x.name),
        h("span", { class: "tag" }, `${x.days} d`),
        h("span", { class: "when" }, x.done ? "done" : x.now && !x.in ? "Stay starts after the move"
          : x.now ? `In since ${day(x.in)} · out ${day(x.out)}` : `${day(x.in)} → ${day(x.out)}`)))),
      rotationStrip(st, this.app.state.ranch_time),
      h("div", { class: "muted small" }, "Later dates assume each move is quick; each paddock's days start when the herd is in."));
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
      const g = await choose(`Put which group in ${paddock.name}?`, "Its fence switches now; cows outside it get no "
        + "cues until they walk in.", groups, (g) => [g.name, `${g.count} head`]);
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
    if (this.mode === "lane") return this.saveLane();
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
    const focusedMoveControl = this.app.panel.contains(document.activeElement)
      ? document.activeElement.dataset.moveControl : null;
    const parts = this.draft ? this.editor() : this.herdMove.draft ? this.herdMove.editor() : this.overview();
    this.app.panel.replaceChildren(
      ...(this.app.state?.land ? [h("p", { class: "muted land-note" },
        "Brown dashed outline: simulated land boundary. Keep paddocks and lanes inside it.")] : []),
      ...parts.filter(Boolean));
    if (focusedMoveControl) {
      const controls = this.app.panel.querySelectorAll("[data-move-control]");
      const next = Array.from(controls).find((el) => el.dataset.moveControl === focusedMoveControl)
        ?? this.app.panel.querySelector(".move summary, .move h2");
      next?.focus({ preventScroll: true });
    }
  }

  overview() {
    const f = this.app.state?.fence;
    const current = f?.current ?? f?.next;
    const saved = this.app.state?.paddocks ?? [];
    const home = saved.find((p) => p.herd_here);
    const out = [this.herdMove.card()];
    if (f) {
      const status = fenceReadiness(f, this.app.state.ranch_time);
      const d = status.delivery;
      const part = (n, color) => n > 0 && h("i", { style: `flex:${n};background:${color}` });
      out.push(h("div", { class: "card" },
        h("span", { class: "muted" }, this.herdMove.running ? "Fence record" : "The herd is in"),
        h("div", {}, h("b", {}, home ? home.name : status.name),
          !home && !this.herdMove.running && h("span", { class: "muted" }, " · not a saved paddock")),
        h("div", {class: status.remaining || this.app.sandboxWaiting() ? "warn" : "muted"},
          this.app.sandboxWaiting() ? `Last known delivery · ${status.label}` : status.label),
        status.time && h("div", {class: "muted"}, `Scheduled for ${status.time}`),
        h("div", { class: "bar", style: "margin:8px 0" }, part(d.running, "var(--ok)"), part(d.stored, "var(--series)"),
          part(d.waiting, "var(--warn)")),
        h("div", {}, d.running === d.target ? `All ${d.target} collars have this fence`
          : [`${d.running} of ${d.target} collars running it`, d.stored && `${d.stored} holding it for later`,
            d.waiting && `${d.waiting} still to get it`].filter(Boolean).join(" · ")),
        f.current?.size && h("div", { class: "paddock-size" }, `${f.next ? "Now: " : ""}${paddockSize(f.current.size)}`),
        f.next?.size && h("div", { class: "paddock-size" }, `Next: ${paddockSize(f.next.size)}`),
        !this.herdMove.running && f.own?.map((own) => h("div", { class: "warn" }, `${own.collars.length === 1 ? "1 animal has" :
          `${own.collars.length} animals have`} another fence: ${own.name || `Fence ${own.version}`} · ${
          own.delivery.running} running it`)),
        h("div", { class: "row" },
          h("button", { onclick: () => this.openDelivery(d.version) }, "Which collars?"),
          canManage() && !home && current && !this.herdMove.running && h("button", { onclick: () =>
            this.saveCurrent(current) }, "Save as paddock")),
        this.deliveryVersion === d.version && this.deliveryDetails(status)));
    }
    out.push(this.stripCard());
    out.push(this.rotationCard());
    if (canManage() && !this.rotationDraft && !this.marks.adding && this.app.state.rotation?.state !== "running") {
      out.push(h("button", {disabled: this.app.snapshotStale, onclick: () => planPasture(this, saved)}, "Plan grazing from a pasture"));
    }
    out.push(h("h2", {}, "Paddocks"));
    if (saved.length) {
      const rest = saved[0].rest_ready_d;
      out.push(h("div", { class: "row muted", style: "margin-top:0" }, "Ready after",
        h("input", { type: "number", min: 1, max: 365, value: rest, style: "width:4.5em", disabled: !canManage(),
          onchange: async (e) => {
            try { await api("paddock-rest", { rest_ready_d: +e.target.value }); toast("Rest target saved"); this.app.refresh(true); }
            catch (err) { toast(err.message); }
          } }), "days rested"));
    }
    const others = saved.filter((p) => !p.herd_here);
    if (!saved.length) out.push(h("p", { class: "muted" }, !canManage() ? "No saved paddocks." :
      "No saved paddocks yet. Draw the paddocks you graze, once; then move the herd between them."));
    else {
      const COLORS = { herd: "#17663a", ready: "#2f9e5c", resting: "#d08a1e", never: "#6b8fb3" };
      // Ready ones first (rested longest), then resting, then never grazed; the herd's at the top.
      const order = { herd: 0, ready: 1, resting: 2, never: 3 };
      const sorted = [...saved].sort((a, b) => order[a.status] - order[b.status] || (a.left ?? 0) - (b.left ?? 0));
      out.push(h("div", { class: "list paddocks" }, sorted.map((p) => h("div", { class: "item tap",
        onclick: (e) => { if (e.target.closest("button")) return; this.app.openPaddock(p.id); } },
        h("span", { class: "lead status", style: `--c:${COLORS[p.status]}` }),
        h("span", { class: "title" }, p.name, p.herd_here && h("span", { class: "tag ok", style: "margin-left:8px" }, "Herd here")),
        h("span", { class: "sub", style: `color:${COLORS[p.status]}` }, paddockChip(p, this.app.state.ranch_time)),
        h("span", { class: "end" }, paddockSize(p.size)?.split(" · ")[0] ?? "", icon("chev", "chev")),
        !viewOnly() && h("div", { class: "acts" },
          !p.herd_here && h("button", { class: "primary",
            disabled: Boolean(this.herdMove.running) || !current || this.app.sandboxWaiting(),
            onclick: () => this.herdMove.start(p) }, "Move herd here"),
          canManage() && (this.app.state.groups ?? []).length > 0 && h("button", { onclick: () => this.putGroup(p) }, "Put a group here"),
          canManage() && h("button", { disabled: Boolean(this.herdMove.running), onclick: () => {
            this.stripDraft = { paddock: p, heading: "N", step: 50, every: 24 };
            this.app.refresh(true);
          } }, "Strip graze"),
          canManage() && h("button", { "aria-label": `Edit ${p.name}`, onclick: () =>
            this.start(structuredClone(p.rings), p.zone_width_m, { mode: "paddock", paddock: p, name: p.name }) }, "Edit"))))));
    }
    if (canManage()) {
      out.push(h("div", { class: "row" }, h("button", { class: saved.length ? "grow" : "primary grow",
        onclick: () => this.start([[]], null, { mode: "paddock" }) }, "+ Draw a paddock"),
        h("button", { class: "grow", onclick: () => importPaddocks(this.app) }, "Import from a file")));
      if (saved.length && !others.length) out.push(h("p", { class: "muted" },
        "Draw another paddock to move the herd to."));
    }
    out.push(this.marks.card());
    if (canManage() || f) out.push(h("details", { class: "advanced", open: this.advancedOpen,
      ontoggle: (e) => {
        this.advancedOpen = e.target.open;
        if (e.target.open && f && this.pastFor !== f.delivery.version) this.loadPast(f.delivery.version);
      } },
      h("summary", {}, "Advanced: send a fence straight to the collars"),
      canManage() && h("p", { class: "muted" }, "This replaces the herd's fence. Cows outside the new line get no cues "
        + "until they walk in. To walk them somewhere new, save it as a paddock and use Move herd."),
      canManage() && h("div", { class: "row" },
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
        canManage() && h("button", { onclick: () => this.start(structuredClone(f.rings), f.zone_width_m) }, "Reuse"))));
    } catch (error) {
      if (this.pastFor !== version) return;
      this.pastList = h("div", {class: "row"},
        h("span", {class: "grow"}, error.message),
        h("button", {onclick: () => this.loadPast(version)}, "Retry"));
    }
    this.render();
  }

  laneEditor(ready) {
    const { from, to } = this.lane, n = this.draft[0].length;
    return [h("section", { class: "editor" },
      h("div", { class: "eyebrow" }, "Lane for the rotation"),
      h("h2", {}, `${from.name} to ${to.name}`),
      h("p", { class: "muted small" }, "The herd walks through it when the plan moves them between these two. Nothing is "
        + "sent to the collars now."),
      h("div", { class: "draw-hint" }, h("span", {}, n < 3 ? "Tap the map at each corner of the lane. It must overlap both "
        + "paddocks; corners stick to their edges." : "Drag corners to move them. Small dots add a corner.")),
      h("div", { class: "toolbar" },
        h("button", { disabled: !this.history.length, onclick: () => { this.draft = JSON.parse(this.history.pop());
          this.selected = null; this.changed(); } }, "Undo"),
        h("button", { disabled: !this.selected, onclick: () => { this.remember(); this.draft[0].splice(this.selected[1], 1);
          this.selected = null; this.changed(); } }, "Delete corner")),
      this.check && h("ul", { class: "plain checks" },
        this.check.errors.map((t) => h("li", { class: "bad" }, `✕ ${t}`)),
        this.check.warnings.map((t) => h("li", { class: "warn" }, `! ${t}`)),
        this.check.ok && !this.check.warnings.length && h("li", { class: "ok" }, "✓ The herd can walk through this lane")),
      h("div", { class: "row sticky-actions" },
        h("button", { class: "primary grow", disabled: !ready || !this.check?.ok, onclick: () => this.saveLane() }, "Save lane"),
        h("button", { onclick: () => this.stop() }, "Cancel")))];
  }

  impact(preview) {
    if (!preview.checks) return null;
    const reasons = {outside: "Outside", keepout: "In keep-out", near: "Inside warning zone", unknown: "No recent fix"};
    const now = this.app.state.ranch_time;
    const stale = this.app.snapshotStale || now - preview.checked_at > preview.report_interval_min * 60;
    return h("div", {},
      h("div", {class: "row"},
        h("b", {class: "grow"}, preview.checks.length + " to check"),
        h("button", {class: "small", onclick: () => this.changed()}, "Recheck positions")),
      h("p", {class: stale ? "warn small" : "muted small"},
        "Checked " + when(preview.checked_at) + " · geometry only, including collars on separate fences."
        + (stale ? " Refresh before relying on these positions." : "")),
      preview.checks.map(x => {
        const c = this.app.state.collars.find(c => c.id === x.id);
        const locate = !stale && x.distance_m != null && c?.last_fix === x.fix && c.lat != null && c.lon != null
          && now - x.fix <= preview.report_interval_min * 120;
        const name = x.name === "#" + x.id ? x.name : x.name + " · #" + x.id;
        return h("div", {class: "row"},
          h("div", {class: "grow"}, h("b", {}, name),
            h("div", {class: "small"}, reasons[x.reason],
              x.distance_m != null && " · " + distance(x.distance_m) + " from line",
              x.fix != null && " · " + ago(x.fix, now))),
          locate && h("button", {class: "small", "aria-label": "Locate " + name,
            onclick: () => this.app.map.reveal([c.lon, c.lat], 0, 17)}, "Map"));
      }));
  }

  editor() {
    const ring = this.draft[this.active];
    const ready = this.draft[0].length >= 3 && this.draft.every((r, i) => i === 0 || !r.length || r.length >= 3);
    const paddock = this.mode === "paddock";
    if (this.mode === "lane") return this.laneEditor(ready);
    const hint = ring.length < 3 ? `Tap the map at each corner of the ${this.active ? "keep-out area" :
      paddock ? "paddock" : "fence"}.` : "Drag corners to move them. Small dots add a corner. Tap a corner to select it.";
    const number = (v) => this.draft && Number.isFinite(v);
    const preview = this.check?.preview;
    this.sizeLine = h("p", { class: "paddock-size", role: "status" });
    this.showSize();
    return [h("section", { class: "editor" },
      h("div", { class: "eyebrow" }, paddock ? "Paddock" : "Herd fence"),
      h("h2", {}, paddock ? (this.paddock ? `Edit ${this.paddock.name}` : "New paddock") : "Fence to send to the collars"),
      paddock && h("p", { class: "muted small" }, "Saving a paddock sends nothing to the collars. Move the herd into it from "
        + "the paddock list."),
      paddock && h("label", { class: "field stack" }, "Name", h("input", { maxlength: 60, value: this.name,
        placeholder: "e.g. North 40", oninput: (e) => { this.name = e.target.value; } })),
      h("div", { class: "draw-hint" }, h("span", {}, hint), this.sizeLine),
      h("div", { class: "toolbar" },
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
        this.impact(preview),
        this.app.state?.fence?.current?.size && h("p", {}, `Now: ${paddockSize(this.app.state.fence.current.size)}`),
        this.size && h("p", {}, `This one: ${paddockSize(this.size)}`),
        h("p", {class: "muted"}, "Based on last collar fixes. Animals can move before activation."),
        h("p", {}, preview.lead_s > 0 ? `Scheduled for ${when(preview.activate_at)}` : "Activate on delivery"),
        preview.lead_s > 0 && preview.lead_s < preview.report_interval_min * 60 &&
          h("p", {class: "warn"}, "Less than one report interval. Some collars may miss the scheduled move.")),
      this.check && h("ul", { class: "plain checks" },
        this.check.errors.map((t) => h("li", { class: "bad" }, `✕ ${t}`)),
        this.check.warnings.map((t) => h("li", { class: "warn" }, `! ${t}`)),
        this.check.ok && !this.check.warnings.length && h("li", { class: "ok" },
          paddock ? "✓ A collar can hold this paddock" : "✓ This fence can be sent")),
      this.confirm && h("div", { class: "card" }, h("b", {}, "Send it anyway?"),
        h("ul", { class: "plain" }, this.confirm.map((t) => h("li", { class: "warn" }, `! ${t}`)))),
      this.app.sandboxWaiting() && h("p", {class: "warn"}, this.app.sandboxEnded() ? "This run has ended. Tap Start over at the top."
        : "Waiting for a fresh simulator report. You can still edit this draft."),
      paddock && this.paddock && h("div", { class: "row secondary-actions" },
        !this.paddock.herd_here && h("button", { class: "ghost", disabled: this.app.sandboxWaiting(),
          onclick: () => this.putHerd(this.paddock) }, "Put the herd here now"),
        h("button", { class: "ghost bad", onclick: () => this.removePaddock() }, "Remove paddock")),
      // The pinned bar stays last: anything after it ends up underneath.
      paddock ? h("div", { class: "row sticky-actions" },
        h("button", { class: "primary grow", disabled: !ready || (this.check && !this.check.ok),
          onclick: () => this.save() }, "Save paddock"),
        h("button", { onclick: () => this.stop() }, "Cancel")) :
        h("div", { class: "row sticky-actions" },
          h("button", { class: "primary grow", disabled: !ready || this.app.sandboxWaiting() || (this.check && !this.check.ok),
            onclick: () => this.send(Boolean(this.confirm)) }, this.confirm ? "Send anyway" : "Send to collars"),
          h("button", { onclick: () => this.stop() }, "Cancel"))
    )];
  }
}
