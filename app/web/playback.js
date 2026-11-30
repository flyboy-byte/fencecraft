// History playback over the map: the herd, its pulses and the fence in force, at any moment in a stretch ending now.
// Collars report every few minutes, so dots glide in a straight line from one report to the next.
import { KINDS, api, h, toast, whenExact } from "./ui.js";

const RANGES = [[6, "Last 6 h"], [24, "Last day"], [72, "Last 3 days"], [168, "Last week"], [744, "Last 31 days"]];
const RATES = [[60, "1 min/s"], [600, "10 min/s"], [3600, "1 h/s"], [14400, "4 h/s"]];
const STATE_KIND = ["ok", "cued", "cued", "out", "out", "attention"];
const MIN_GAP_S = 25 * 60; // a longer silence than this is a gap, not a walk
const TRAIL_S = 6 * 3600;
const FRAME_MS = 66;

// Index of the last point at or before t, or -1.
function before(points, t) {
  let lo = 0, hi = points.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (points[mid][0] <= t) lo = mid + 1;
    else hi = mid;
  }
  return lo - 1;
}

export class Playback {
  constructor(app, bar) {
    this.app = app;
    this.bar = bar;
    this.active = false;
    this.hours = 24;
    this.rate = 600;
  }

  // Start at `at` (ranch seconds) if given, else at the start of the stretch; follow one collar if given.
  async open({ hours = this.hours, collar = null, at = null } = {}) {
    this.app.select(null);
    this.active = true;
    this.collar = collar;
    this.playing = false;
    this.data = null;
    this.bar.hidden = false;
    this.bar.replaceChildren(h("div", { class: "row" }, h("span", { class: "grow muted" }, "Loading history…"),
      h("button", { onclick: () => this.close() }, "Close")));
    this.app.mapbar();
    this.app.layout();
    await this.load(hours, at);
    if (this.data && collar === null && at === null) this.showHerd();
  }

  close() {
    if (!this.active) return;
    this.active = false;
    this.pause();
    this.data = null;
    this.bar.hidden = true;
    this.bar.parentElement.style.removeProperty("--playbar");
    const map = this.app.map;
    map.shocks([]);
    map.note(null);
    map.track([]);
    this.app.mapbar();
    this.app.layout();
    this.app.draw();
  }

  async load(hours, at = null) {
    this.pause();
    const request = this.request = Symbol();
    let data;
    try { data = await api(`history?hours=${hours}`); } catch (error) {
      if (this.active && this.request === request) { toast(error.message); if (!this.data) this.close(); }
      return;
    }
    if (!this.active || this.request !== request) return;
    if (!data.collars.length) { toast("No positions in that time yet"); if (!this.data) this.close(); return; }
    this.hours = hours;
    this.data = data;
    data.pulses.forEach((p, i) => { p.key = i; });
    this.names = new Map(data.collars.map((c) => [c.id, c.name]));
    this.gap = Math.max(MIN_GAP_S, 2.5 * data.step_s);
    this.t = at ?? data.from;
    this.fence = undefined;
    this.build();
    this.frame();
  }

  get shocks() { // the pulses on show: one collar's, or everyone's
    return this.collar === null ? this.data.pulses : this.data.pulses.filter((p) => p.collar_id === this.collar);
  }

  build() {
    const { from, to } = this.data;
    const select = (label, options, value, change) => h("select", { "aria-label": label,
      onchange: (e) => change(Number(e.target.value)) },
    options.map(([v, text]) => h("option", { value: v, selected: v === value }, text)));
    this.button = h("button", { class: "primary", onclick: () => this.playing ? this.pause() : this.play() }, "Play");
    this.slider = h("input", { type: "range", class: "grow", min: from, max: to, step: 1, "aria-label": "Time",
      oninput: (e) => { this.pause(); this.app.map.note(null); this.t = Number(e.target.value); this.frame(); } });
    this.clock = h("b", { class: "grow" });
    this.count = h("span", { class: "grow" });
    this.who = h("div", { class: "row" });
    this.bar.replaceChildren(
      h("div", { class: "row" }, this.clock, h("button", { "aria-label": "Close playback",
        onclick: () => this.close() }, "✕")),
      h("div", { class: "row" }, this.button, this.slider),
      h("div", { class: "row" }, select("Stretch of history", RANGES, this.hours, (v) => this.load(v)),
        select("Playback speed", RATES, this.rate, (v) => { this.rate = v; })),
      h("div", { class: "row" }, this.count,
        h("button", { onclick: () => this.step(-1) }, "‹ Shock"),
        h("button", { onclick: () => this.step(1) }, "Shock ›")),
      this.who);
    this.showWho();
    this.bar.parentElement.style.setProperty("--playbar", `${this.bar.offsetHeight}px`);
  }

  showWho() {
    this.who.replaceChildren(...(this.collar === null ?
      [h("span", { class: "muted grow" }, "Pink dots are shocks. Tap a cow to follow her.")] :
      [h("span", { class: "grow" }, `Following ${this.names.get(this.collar) ?? `#${this.collar}`}`),
        h("button", { onclick: () => this.follow(null) }, "Whole herd")]));
  }

  follow(collar) {
    if (!this.data) return;
    this.collar = collar;
    this.app.map.note(null);
    this.showWho();
    this.frame();
    if (collar === null) this.showHerd();
  }

  showHerd() { // fit the paddock of the moment above the bar
    const f = this.data.fences.find((x) => x.version === this.fence);
    if (f) this.app.map.fit(f.rings[0], this.bar.offsetHeight);
  }

  play() {
    if (!this.data) return;
    if (this.t >= this.data.to) this.t = this.data.from;
    this.playing = true;
    this.button.textContent = "Pause";
    this.app.map.note(null);
    let last = performance.now();
    const tick = (now) => {
      if (!this.playing) return;
      if (now - last >= FRAME_MS) {
        this.t = Math.min(this.data.to, this.t + this.rate * Math.min(now - last, 500) / 1000);
        last = now;
        this.frame();
        if (this.t >= this.data.to) return this.pause();
      }
      this.animation = requestAnimationFrame(tick);
    };
    this.animation = requestAnimationFrame(tick);
  }

  pause() {
    this.playing = false;
    cancelAnimationFrame(this.animation);
    if (this.button) this.button.textContent = "Play";
  }

  // Jump to the next or previous shock.
  step(direction) {
    if (!this.data) return;
    const list = this.shocks, now = Math.floor(this.t);
    const p = direction > 0 ? list.find((x) => x.t > now) : list.findLast((x) => x.t < now);
    if (!p) return toast(direction > 0 ? "No later shock in this stretch" : "No earlier shock in this stretch");
    this.go(p);
  }

  tapShock(key) {
    const p = this.data?.pulses[key];
    if (!p) return;
    this.collar = p.collar_id;
    this.showWho();
    this.go(p);
  }

  go(p) {
    this.pause();
    this.t = p.t;
    this.frame();
    const text = `${this.names.get(p.collar_id) ?? `#${p.collar_id}`} shocked ${whenExact(p.t)}`;
    if (p.lat === null) return toast(`${text} (no position)`);
    this.app.map.note([p.lon, p.lat], text);
    this.app.map.reveal([p.lon, p.lat], this.bar.offsetHeight);
  }

  // Where each animal was at this.t, and how it should look.
  herd() {
    const t = this.t, out = [];
    for (const c of this.data.collars) {
      const i = before(c.points, t);
      if (i < 0) continue;
      let [at, lat, lon, state] = c.points[i];
      const next = c.points[i + 1];
      const quiet = t - at > this.gap;
      if (next && next[0] - at <= this.gap) {
        const k = (t - at) / (next[0] - at);
        lat += (next[1] - lat) * k;
        lon += (next[2] - lon) * k;
      }
      const kind = quiet && !(next && next[0] - at <= this.gap) ? "quiet" : STATE_KIND[state] ?? "ok";
      out.push({ id: c.id, lat, lon, color: KINDS[kind].color });
    }
    return out;
  }

  frame() {
    const { fences } = this.data, t = this.t, map = this.app.map;
    // During a herd move: the opened fence (the new paddock's own is each cow's only once she is there), and where to.
    const move = this.data.moves?.findLast((m) => m.begin <= t && (m.ended === null || t < m.ended));
    const unknown = t < this.data.fences_from; // too many changes to send them all: older ones are not here
    const fence = unknown ? null : (move && fences.find((f) => f.version === move.open))
      ?? fences.findLast((f) => f.active_from <= t && f.created <= t) ?? null;
    map.move(move?.destination ?? null);
    if ((fence?.version ?? null) !== this.fence) {
      this.fence = fence?.version ?? null;
      map.fences(fence, null);
    }
    map.animals(this.herd(), this.collar);
    const shown = this.shocks.filter((p) => p.t <= t);
    const fresh = Math.max(120, this.rate * 1.5);
    map.shocks(shown.map((p) => ({ ...p, big: t - p.t <= fresh })));
    const followed = this.collar !== null && this.data.collars.find((c) => c.id === this.collar);
    map.track(followed ? followed.points.filter((p) => p[0] <= t && p[0] > t - TRAIL_S) : []);
    this.clock.textContent = whenExact(t);
    this.slider.value = t;
    const total = this.shocks.length;
    this.count.textContent = `${shown.length} of ${total} shock${total === 1 ? "" : "s"}`
      + (move ? ` · moving to ${move.name}` : "") + (unknown ? " · fence this far back not shown" : "");
  }
}
