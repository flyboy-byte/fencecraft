// The first hours of a real ranch, from a plugged-in base to a fenced herd. Every step is worked out from what the
// ranch reports, never ticked by hand, so a step that comes undone (a radio unplugged) shows as not done again.
import { h, sandboxPage, canManage } from "./ui.js";

const HIDE = "fencecraft-setup-hidden";

export function setupSteps(s) {
  const bases = s.bases ?? [], collars = (s.collars ?? []).filter((c) => !c.retired && !c.spare);
  const online = bases.find((b) => b.online && b.radio_connected);
  const heard = collars.filter((c) => c.last_rx), placed = heard.filter((c) => c.lat !== null);
  const paddocks = (s.paddocks ?? []).filter((p) => !p.archived);
  const d = s.fence?.delivery, running = Boolean(s.fence?.current) && d?.target > 0 && d.running === d.target;
  return [
    { key: "base", label: "Base online", done: Boolean(online), help: online ? "Radio connected and talking to this ranch."
      : bases.some((b) => b.online) ? "The base is online but its radio isn't. Check the radio's USB cable."
      : bases.some((b) => b.seen_s_ago != null) ? "The base was here before and has gone quiet. Check its power and internet."
      : "Plug the radio into the base and start it. It connects by itself. If it doesn't, run its self-check: op-base-agent --check." },
    { key: "collars", label: "Collars reporting", done: placed.length > 0, help: placed.length
      ? `${placed.length} of ${heard.length} heard so far have a position. A collar joins the list the first time the base hears it.`
      : heard.length ? `${heard.length} heard, none with a position yet. Put them outside with a clear view of the sky for a few minutes.`
      : "Switch a paired collar on, outdoors and near the base. The first report can take 10 minutes." },
    { key: "pasture", label: "Pasture on the map", done: paddocks.length > 0 || Boolean(s.fence), tab: "fence", go: "Open Fence",
      help: "Move the map to your place, then draw the pasture or import a KML, KMZ or GeoJSON file." },
    { key: "water", label: "Water marked", done: (s.marks ?? []).some((m) => m.kind === "water"), tab: "fence", go: "Open Fence",
      help: "Under Water, gates and marks. The app then warns when a fence would cut the herd off from it." },
    { key: "alerts", label: "Alerts on a phone", done: Boolean(s.phone_alerts), tab: "more", go: "Open More",
      help: "Turn on alerts for this phone, then send yourself a test. Do this before the fence goes live." },
    { key: "fence", label: "Herd fenced", done: running, tab: "fence", go: "Open Fence", help: d?.target
      ? `${d.running} of ${d.target} collars are running the fence.`
      : "Open the paddock the herd is in and choose Put the herd here now." },
    { key: "training", label: "Training week", done: s.training != null, tab: "herd", go: "Open Herd",
      help: "Sound only at first, then full cues, inside a physical fence. Watch that each animal learns to turn back." },
  ];
}

const hidden = () => { try { return localStorage.getItem(HIDE) === "1"; } catch { return false; } };

// What the map card should say, or null once everything is done, on the demo, and in a simulated ranch.
export function setupProgress(s) {
  if (!s || sandboxPage || !canManage() || hidden()) return null;
  const steps = setupSteps(s), done = steps.filter((x) => x.done).length;
  return done === steps.length ? null : { steps, done, next: steps.find((x) => !x.done), fenced: steps.find((x) => x.key === "fence").done };
}

export function openSetup(app) {
  const dialog = h("dialog", { class: "choose", "aria-label": "Set up your ranch" });
  const close = () => dialog.close();
  const steps = setupSteps(app.state), next = steps.find((x) => !x.done);
  dialog.append(h("h2", {}, "Set up your ranch"),
    h("p", { class: "muted small" }, `${steps.filter((x) => x.done).length} of ${steps.length} done. Checked from what the ranch reports.`),
    // Any open step can be done now: the pasture and water can be drawn before the hardware arrives.
    h("ol", { class: "setup-steps" }, steps.map((x) => h("li", { class: x.done ? "done" : "" },
      h("details", { open: x === next }, h("summary", {}, h("b", {}, x.label),
        h("span", { class: "tag " + (x.done ? "ok" : "warn") }, x.done ? "Done" : x === next ? "Next" : "To do")),
      h("p", { class: "muted small" }, x.help),
      !x.done && x.key === "pasture" && h("button", { onclick: () => { close(); app.setTab("map"); app.map.goToMe(); } }, "Go to my location"),
      !x.done && x.tab && h("button", { class: "primary", onclick: () => { close(); app.setTab(x.tab); } }, x.go))))),
    h("div", { class: "row" }, h("button", { onclick: close }, "Close"),
      h("button", { class: "ghost", onclick: () => {
        try { localStorage.setItem(HIDE, "1"); } catch { /* private window: it comes back next time */ }
        close();
        app.brief();
      } }, "Don't show again")));
  dialog.onclose = () => dialog.remove();
  document.body.append(dialog);
  dialog.showModal();
}
