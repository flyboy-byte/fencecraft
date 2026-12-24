// Move herd: walk the herd from the paddock it is in to a saved one (decision #90), drawing a lane only when the two
// don't touch, then watch it go (server/engine/moves.py does the moving).
import { ago, api, distance, h, paddockSize, sandboxPage, toast, canManage, viewOnly, when } from "./ui.js";

// Negative: at that hour of the ranch's clock (A7: ranchers move at first light or in the evening cool).
const STARTS = [[0, "Earliest scheduled time"], [-6, "at 6 AM"], [-18, "at 6 PM"], [7200, "in 2 hours"],
  [43200, "in 12 hours"], [86400, "in a day"]];
const moveClock = new Intl.DateTimeFormat("en-US", { timeZone: "America/Denver", hourCycle: "h23", hour: "numeric" });

function untilHour(now, hour, lead) {
  // Find the next advertised Mountain time hour with enough lead to deliver the opening fence.
  const earliest = now + Math.max(1, lead);
  for (let t = Math.ceil(earliest / 3600) * 3600; t <= earliest + 26 * 3600; t += 3600) {
    if (Number(moveClock.format(t * 1000)) === hour) return t - now;
  }
  throw new Error("Could not schedule the next ranch hour");
}
const SHARES = [[0.9, "9 in 10 are across"], [0.66, "2 in 3 are across"], [1, "everyone is across"]];
const ENDED = { complete: "Finished", cancelled: "Cancelled", stopped: "Stopped" };
const RECENT_S = 86400; // how long a finished move stays on the Fence tab
const NEEDS_LANE = "draw a lane";

export function moveSummary(plan) {
  if (plan.stage === "opening") return `Opens ${when(plan.begin)}`;
  if (!plan.total) return "No collars in this move";
  if (plan.dest != null) {
    const confirmed = plan.cows.filter((cow) => cow.running === plan.dest && cow.status_fresh).length;
    return `${confirmed} of ${plan.total} confirmed on the new fence`;
  }
  const across = plan.cows.filter((cow) => cow.position === "across").length;
  return `${across} of ${plan.total} observed across`;
}

export function needsMoveCheck(plan, cow) {
  if (plan.stage === "opening") return false;
  return !cow.report_fresh || cow.position !== "across"
    || (plan.dest != null && (cow.running !== plan.dest || !cow.status_fresh));
}

export function movePositionLabel(cow) {
  return {across: "Observed across", waiting: "Arrival still unconfirmed", unknown: "No recent position"}[cow.position]
    ?? "Position unavailable";
}

export function moveFenceLabel(plan, cow) {
  if (plan.dest == null) return "";
  if (plan.lagging?.[cow.id]) return "Separate move fence assigned";
  return cow.running === plan.dest && cow.status_fresh ? "New fence confirmed" : "New fence unconfirmed";
}

export class MoveHerd {
  constructor(app, tab) {
    this.app = app;
    this.tab = tab;
    this.draft = null; // while one is being set up
    this.listOpen = false;
    this.recoveryOpen = false;
  }

  get running() { return this.app.state?.move?.state === "running" ? this.app.state.move : null; }

  // A server response says nothing about which collar has received a change.
  linkWarning() {
    if (this.app.snapshotStale || this.app.sandboxWaiting()) return "";
    const {base, bases} = this.app.state;
    const issues = (bases || (base ? [base] : [])).map((b) => {
      const issue = b.online === false ? "offline" : b.radio_connected === false ? "radio disconnected"
        : b.downlink_ok === false ? "fence updates unconfirmed" : "";
      return issue && (b.id || "Base") + " · " + issue;
    }).filter(Boolean);
    return issues.length ? issues.join(". ") + ". Changes may be delayed. Stored fences can still activate. Check each collar before relying on a change." : "";
  }

  linkNotice() {
    const message = this.linkWarning();
    return message && h("p", { class: "warn", role: "alert" }, message);
  }

  // ---- watching ----
  card() {
    const plan = this.app.state?.move;
    if (this.running) return this.progress(this.running);
    if (!plan || this.app.state.ranch_time - plan.ended >= RECENT_S) return null;
    return h("section", { class: "card move" },
      h("p", {}, h("b", {}, `${ENDED[plan.state]}: move to ${plan.name}`),
        h("span", { class: "muted" }, ` · ${ago(plan.ended, this.app.state.ranch_time)}`)),
      this.linkNotice(),
      plan.reason && h("p", { class: "muted" }, plan.reason));
  }

  progress(plan) {
    const opening = plan.stage === "opening", closing = plan.dest != null;
    const now = this.app.state.ranch_time;
    const offline = this.app.snapshotStale || this.app.sandboxWaiting();
    const delivery = this.app.state.fence?.delivery;
    const openingDelivery = opening && delivery?.version === plan.open ? delivery : null;
    const attention = plan.cows.filter((cow) => needsMoveCheck(plan, cow));
    const unheard = attention.filter((cow) => !cow.report_fresh).length;
    const ordered = [...attention].sort((a, b) => Number(a.report_fresh) - Number(b.report_fresh));
    const stage = opening ? "Scheduled" : closing ? "Confirming the new fence" :
      plan.mode === "guide" ? "Guiding the herd" : "Waiting for the herd to cross";
    return h("section", { class: "card move" },
      h("div", { class: "move-stage" }, stage),
      h("h2", {}, `${plan.mode === "guide" ? "Guiding" : "Moving"} to ${plan.name}`),
      h("p", { class: "move-status", role: "status" }, offline ? "Updates paused · last known status" : moveSummary(plan)),
      offline && h("p", { class: "warn" }, "Check the connection and wait for fresh ranch data before changing the move."),
      this.linkNotice(),
      opening && h("p", { class: "muted" }, openingDelivery
        ? `${openingDelivery.running + openingDelivery.stored} of ${openingDelivery.target} collars have the opening fence. Collars that have it can switch at the scheduled time.`
        : "Check which collars have received the scheduled opening fence."),
      !opening && closing && h("p", { class: "muted" }, plan.cows.length
        ? `${plan.cows.filter((cow) => cow.position === "across").length} of ${plan.total} observed across from recent positions.`
        : "Waiting for collar reports."),
      !opening && plan.reason && h("p", { class: "muted" }, plan.reason),
      unheard > 0 && h("p", { class: "move-attention" }, `${unheard} ${unheard === 1 ? "collar needs" : "collars need"} a fresh report. Check the last contact below.`),
      ordered.length > 0 && h("details", { open: this.listOpen || unheard > 0 && !this.listChanged,
        ontoggle: (e) => {
          if (e.target.isConnected) {
            this.listOpen = e.target.open;
            this.listChanged = true;
          }
        } },
      h("summary", { "data-move-control": "collars" }, `Cows to check (${ordered.length})`),
      h("ul", { class: "plain move-collars" }, (this.allCollars ? ordered : ordered.slice(0, 6)).map((cow) => h("li", {},
        h("div", {}, h("b", {}, cow.name),
          h("div", { class: cow.report_fresh ? "muted" : "warn" }, cow.last_rx != null
            ? `Last heard ${ago(cow.last_rx, now)}` : "Never heard"),
          h("div", { class: "muted" },
            [moveFenceLabel(plan, cow), movePositionLabel(cow)].filter(Boolean).join(" · ")),
          h("div", { class: "muted" }, cow.last_fix != null ? `Last position ${ago(cow.last_fix, now)}` : "No position received")),
        h("button", { "data-move-control": `cow-${cow.id}`,
          onclick: () => this.app.show(cow.id), "aria-label": `Show ${cow.name} on map` }, "Map")))),
      ordered.length > 6 && !this.allCollars && h("button", { class: "ghost more-collars",
        onclick: () => { this.allCollars = true; this.tab.render(); } }, `Show all ${ordered.length}`)),
      sandboxPage && !opening && plan.mode === "guide" && plan.view && h("details", { class: "muted" },
        h("summary", {}, "Guided move details"),
        h("p", {}, `Back of the fence moved ${distance(plan.back_m - plan.start_m)} in ${plan.steps} steps.`),
        h("p", {}, "On the map, arrows show where each cow could be when the next fence reaches her. The solid purple line is the current back line.")),
      !viewOnly() && h("details", { class: "move-recovery", open: this.recoveryOpen,
        ontoggle: (e) => { this.recoveryOpen = e.target.open; } },
      h("summary", { "data-move-control": "recovery" }, "Move controls"),
      h("p", { class: "muted" }, "Leave the move running while you check the herd, or cancel to keep the current stage's fence."),
      this.actionError && h("p", { class: "bad", role: "alert" }, this.actionError),
      h("div", { class: "row" },
        h("button", { "data-move-control": "cancel", disabled: offline || this.acting, onclick: () => this.cancel(plan) }, "Cancel move"),
        h("button", { "data-move-control": "close", disabled: offline || this.acting, onclick: () => this.closeNow(plan) }, "Close now"))));
  }

  async closeNow(plan) {
    const loose = plan.loose_if_closed;
    if (!confirm("Give everyone the new paddock now?" + (loose
      ? ` ${loose} ${loose === 1 ? "cow may" : "cows may"} be outside or have no recent position. Cows outside get no cues until they walk in.` : "") + " " + this.linkWarning())) return;
    await this.act("move/close");
  }

  async cancel(plan) {
    const early = this.app.state.ranch_time < plan.begin - this.app.state.report_interval_min * 60;
    const fence = plan.mode === "guide" ? "the fence reached by the guided move" : "the opened fence";
    const target = early ? "the old fence" : fence;
    if (!confirm(`Cancel the move? The ranch will send ${target} again. Check collar delivery before relying on it. `
      + this.linkWarning())) return;
    await this.act("move/cancel");
  }

  async act(path) {
    if (this.acting) return;
    this.acting = true;
    this.actionError = null;
    this.tab.render();
    try {
      await api(path, {});
    } catch (error) {
      this.actionError = error.message;
    } finally {
      this.acting = false;
      this.tab.render();
      this.app.refresh(true);
    }
  }

  // ---- setting one up: the paddock is chosen, only the lane is drawn ----
  start(paddock) {
    this.tab.marks.cancel();
    this.listOpen = this.listChanged = this.recoveryOpen = this.allCollars = false;
    this.actionError = null;
    this.draft = { paddock, lane: [], selected: null, history: [], delay: 0, share: 0.9, check: null, confirm: null,
      mode: "open", version: 6, report: 0 };
    this.app.map.fit(paddock.rings[0].concat(this.app.state?.fence?.current?.rings[0] ?? []));
    // O16: lane corners stick to the paddocks it joins (all saved ones, the herd's fence) and the land boundary.
    const st = this.app.state;
    this.app.map.snapTo = [...(st?.paddocks ?? []).map((p) => p.rings[0]), ...(st?.fence?.current ? [st.fence.current.rings[0]] : []),
      ...(st?.land ? [st.land] : [])];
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
    if (!canManage()) { toast("Only the owner can draw a lane"); return true; }
    const d = this.draft;
    if (d.selected) { d.selected = null; this.redraw(); return true; }
    if (!d.lane.length && d.check?.ok) { toast("These paddocks touch: no lane needed"); return true; }
    if (d.lane.length >= 64) { toast("64 corners is the most a collar holds"); return true; }
    this.remember();
    d.lane.push(this.app.map.snap(point));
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
    this.previewRequest = null;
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
    const {ranch_time: now, report_interval_min: interval} = this.app.state;
    const delay = d.delay < 0 ? untilHour(now, -d.delay, 120 * (interval || 10)) : d.delay;
    return { paddock_id: d.paddock.id, lane: d.lane.length ? d.lane : null, delay_s: delay,
      close_at: d.share, mode: d.mode,
      ...(d.mode === "guide" ? { guide_version: d.version, report_min: d.report || null, lag_report_min: d.version === 7 && d.report ? d.report : null } : {}) };
  }

  async preview() {
    const d = this.draft;
    if (!d || !this.ready()) return;
    const body = this.body();
    const preview = this.previewRequest = {};
    try {
      const r = await api("move/preview", body);
      if (this.draft !== d || this.previewRequest !== preview) return;
      d.check = r;
      // A named time is a moment, shown now: remember which, so Start can't send a different day's.
      d.opensAt = d.delay < 0 ? this.app.state.ranch_time + body.delay_s : null;
      this.app.map.thenFence(r.ok ? { rings: r.open } : null);
      this.tab.render();
    } catch (error) {
      if (this.draft === d && this.previewRequest === preview) toast(error.message);
    }
  }

  async send(accept) {
    const d = this.draft;
    if (this.sending) return;
    const body = this.body();
    if (d.delay < 0 && this.app.state.ranch_time + body.delay_s !== d.opensAt) {
      toast("It's too late for that opening time now. Check the new one, then start.");
      this.changed();
      return;
    }
    this.sending = true;
    try {
      await api("move", { ...body, accept_warnings: accept });
      toast(`Move to ${d.paddock.name} saved. Check collar delivery.`);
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
    const offline = this.app.snapshotStale || this.app.sandboxWaiting();
    const select = (label, options, value, change) => h("label", { class: "field" }, label,
      h("select", { onchange: (e) => { change(Number(e.target.value)); e.target.blur(); this.changed(); } },
        options.map(([v, text]) => h("option", { value: v, selected: v === value }, text))));
    const step = !check ? "Checking the way there…"
      : this.needsLane && !canManage() ? "Ask the ranch owner to move through a lane."
      : this.needsLane && lane.length < 3 ? h("b", {}, `${d.paddock.name} doesn't touch the herd's paddock. Tap the map `
        + "at each corner of a lane joining them; it must overlap both.")
      : lane.length ? "The lane (orange): drag corners to move them, small dots add one."
      : "The paddocks touch: no lane needed.";
    const errors = (check?.errors ?? []).filter((t) => !(t.includes(NEEDS_LANE) && lane.length < 3));
    return [h("section", { class: "editor move-editor" },
      h("div", { class: "eyebrow" }, "Move the herd"),
      h("h2", {}, `Move herd to ${d.paddock.name}`),
      h("p", { class: "muted" }, "The herd's fence opens to take in both paddocks (purple: where they're going), "
        + "and the lane if there is one. Once most cows are across, each one's fence closes behind her. "
        + "Cows in a group stay on their group's fence."),
      this.linkNotice(),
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
          [["open", "Let the herd cross"], ["guide", "Guide the herd"]].map(([v, t]) =>
            h("option", { value: v, selected: v === d.mode }, t)))),
      sandboxPage && d.mode === "guide" && h("details", { class: "advanced", open: d.advanced,
        ontoggle: (e) => { if (e.target.isConnected) d.advanced = e.target.open; } },
      h("summary", {}, "Simulation settings"),
      select("Back of the fence", [[6, "Wait for the rearmost cow"], [7, "Trial: separate fences for cows behind"], [8, "Trial: fence wraps the herd"]],
        d.version, (v) => { d.version = v; }),
      select("Reports during the move", [[0, "As usual"], [3, "Every 3 min (uses more battery)"], [2, "Every 2 min (uses more battery)"]],
        d.report, (v) => { d.report = v; })),
      d.mode === "guide" ? h("div", { class: "muted" }, "The back of the fence follows the herd using recent positions. Late reports can slow the move. "
        + "If the guide stops, the way can reopen and the move can continue on its own.")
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
      offline && h("p", { class: "warn" }, this.app.sandboxEnded() ? "This run has ended. Tap Start over at the top." : "Waiting for fresh ranch data."),
      h("div", { class: "row sticky-actions" },
        h("button", { class: "primary grow", disabled: !this.ready() || !check?.ok || offline,
          onclick: () => this.send(Boolean(d.confirm)) }, d.confirm ? "Start anyway" : "Start move"),
        h("button", { onclick: () => this.stop() }, "Cancel")),
    )];
  }
}
