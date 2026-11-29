import { KINDS, api, h, kind, sandboxPage, session, setLoggedOut, toast, when } from "./ui.js";
import { RanchMap } from "./map.js";
import { FenceTab } from "./fence.js";
import { alertsView, animalSheet, herdView, moreView } from "./views.js";

const $ = (id) => document.getElementById(id);
const REFRESH_MS = 5000;
const PRESETS = {
  demo: "Demo ranch", "nm-dry-cows": "New Mexico dry cows", "cper-yearlings": "Colorado yearlings",
  "big-rangeland": "Big rangeland", empty: "Empty ranch",
};
const SANDBOX_STATUS = {
  awaiting_runner: "Waiting for the simulator", running: "Running", paused: "Paused",
  sleeping: "Waking ranch", empty: "No cattle", fast_forwarding: "Fast-forwarding",
  finished: "Scenario complete", error: "Simulation stopped. Reset to try again.",
};
const presetOptions = (selected) => Object.entries(PRESETS).map(([id, label]) =>
  h("option", {value: id, selected: id === selected}, label));
const BACKGROUNDS = { aerial: "Aerial", osm: "Street map", none: "Plain" };
const savedBackground = () => {
  try { const v = localStorage.getItem("background"); return v in BACKGROUNDS ? v : "aerial"; } catch { return "aerial"; }
};

const app = {
  tab: "map", state: null, selected: null, filter: "", trackHours: 24, historyHours: 96,
  heatOn: false, background: savedBackground(), panel: $("panel"), sheet: $("sheet"), map: null, fence: null,

  async show(id) { // from a list: jump to the animal on the map
    this.setTab("map");
    await this.select(id, 16);
  },

  async select(id, zoom) {
    this.selected = id;
    if (id === null) { this.sheet.hidden = true; this.map.track([]); }
    this.draw();
    if (id === null) return;
    await animalSheet(this, id);
    const c = this.state.collars.find((x) => x.id === id);
    if (c && c.lat !== null && this.selected === id) this.map.reveal([c.lon, c.lat], this.sheet.offsetHeight, zoom);
  },

  setTab(tab) {
    if (this.tab === "fence" && tab !== "fence" && this.fence.draft) this.fence.stop();
    this.tab = tab;
    for (const b of document.querySelectorAll("nav button")) b.classList.toggle("on", b.dataset.tab === tab);
    const mapShown = tab === "map" || tab === "fence";
    $("mapwrap").hidden = !mapShown;
    this.panel.hidden = tab === "map";
    $("app").classList.toggle("split", tab === "fence");
    if (tab !== "map") { this.selected = null; this.sheet.hidden = true; this.map.track([]); }
    this.panel.replaceChildren();
    this.panel.scrollTop = 0;
    this.map.map.resize();
    this.refresh(true);
  },

  draw() {
    const s = this.state;
    if (!s) return;
    const animals = s.collars.filter((c) => !c.retired)
      .map((c) => ({ ...c, color: KINDS[kind(c, s.ranch_time, s.report_interval_min)].color }));
    this.map.fences(s.fence?.current, s.fence?.next); // first: the opening view is the paddock, if there is one
    this.map.animals(animals, this.selected);
  },

  header() {
    const s = this.state, b = s.base;
    const [text, cls] = !b.online ? ["Base offline", "bad"] : !b.radio_connected ? ["Radio unplugged", "bad"]
      : b.backlog > 200 ? ["Catching up", "warn"] : ["Base online", "ok"];
    $("base").textContent = text;
    $("base").className = `pill ${cls}`;
    const counts = {};
    for (const c of s.collars.filter((x) => !x.retired)) {
      const k = kind(c, s.ranch_time, s.report_interval_min);
      counts[k] = (counts[k] ?? 0) + 1;
    }
    $("summary").textContent = `${s.collars.filter((x) => !x.retired).length} animals`
      + ["out", "attention", "quiet"].filter((k) => counts[k]).map((k) => ` · ${counts[k]} ${KINDS[k].label.toLowerCase()}`).join("");
    $("clock").textContent = when(s.ranch_time);
    $("badge").textContent = s.alerts_open;
    $("badge").hidden = !s.alerts_open;
  },

  mapbar() {
    const toggle = (on, label, set) => h("button", { class: on ? "on" : "", onclick: set }, label);
    $("mapbar").replaceChildren(
      toggle(this.heatOn, "Grazing, 24 h", () => { this.heatOn = !this.heatOn; this.mapbar(); this.heat(); }),
      h("button", { "aria-label": "Change the map background", onclick: () => {
        const names = Object.keys(BACKGROUNDS);
        this.background = names[(names.indexOf(this.background) + 1) % names.length];
        try { localStorage.setItem("background", this.background); } catch { /* private window */ }
        this.map.basemap(this.background);
        this.mapbar();
      } }, BACKGROUNDS[this.background]),
      h("button", { onclick: () => {
        const f = this.state?.fence;
        const rings = (f?.current ?? f?.next)?.rings;
        this.map.fit(rings ? rings[0] : this.state.collars.filter((c) => c.lat !== null).map((c) => [c.lon, c.lat]));
      } }, "Show all"),
      h("div", { class: "legend" }, Object.values(KINDS).map((k) =>
        h("span", {}, h("span", { class: "dot", style: `background:${k.color}` }), k.label))),
    );
  },

  async heat() { this.map.heat(this.heatOn ? await api("heatmap?hours=24") : null); },

  async refresh(redraw = false) {
    try {
      if (sandboxPage) {
        try { this.sandbox = await api("sandbox"); } catch (e) {
          if (e.status !== 404) throw e;
          showSandboxStart();
          return;
        }
        $("sandbox-status").textContent =
          `Your simulated ranch · ${SANDBOX_STATUS[this.sandbox.state] ?? this.sandbox.state}`;
        if (this.tab === "ranch" || this.tab === "herd") this.movement = await api("sandbox/movement");
        if (this.tab === "ranch" && (redraw || !this.busy() && !this.advanced?.open)) {
          this.panel.replaceChildren(ranchControls(this.sandbox));
        }
      }
      this.state = await api("state");
      this.header();
      this.draw();
      if (this.tab === "fence") this.fence.render();
      else if (this.tab === "herd") { if (redraw || !this.busy()) this.panel.replaceChildren(...[sandboxPage && movementCard(this.movement), ...herdView(this)].filter(Boolean)); }
      else if (this.tab === "alerts" || (this.tab === "more" && redraw)) {
        // "More" holds a form and charts: only rebuild it when asked.
        const tab = this.tab;
        const parts = await (tab === "alerts" ? alertsView(this) : moreView(this));
        if (this.tab === tab) this.panel.replaceChildren(...parts.filter(Boolean));
      } else if (this.tab === "map" && this.selected !== null) await animalSheet(this, this.selected);
    } catch (e) {
      if (e.status !== 401) {
        $("base").textContent = "No connection";
        $("base").className = "pill bad";
        if (redraw) toast(e.message);
      }
    }
  },

  busy() { return this.panel.contains(document.activeElement) && document.activeElement.matches("input, select"); },
};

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
  return h("section", {class: "card"},
    h("h2", {}, "Herd movement"),
    h("p", {}, `${data.moving} of ${data.animals} moving · ${data.collars_reporting} collars have reported`),
    h("p", {}, list(data.activity)),
    Object.keys(data.destinations).length > 0 && h("p", {}, `Heading toward: ${list(data.destinations)}`),
    recent && h("p", {}, `Last ${data.recent_minutes} simulated min: ${recent}`),
    h("p", {class: "muted"}, `Simulator view at ${when(data.ranch_time)}. The map uses collar reports.`));
}

function advancedSettings(preset) {
  const details = h("details", {class: "card"}, h("summary", {}, "Advanced simulator settings"));
  details.addEventListener("toggle", async () => {
    if (!details.open || details.children.length > 1) return;
    const loading = h("p", {role: "status"}, "Loading settings…");
    details.append(loading);
    try {
      const model = await api("sandbox/settings");
      const overrides = structuredClone(model.overrides);
      const rows = [];
      const groups = Object.entries(model.sections).map(([section, settings]) =>
        h("details", {}, h("summary", {}, labelFor(section)),
          Object.entries(settings).map(([name, spec]) => {
            const value = model.values[section]?.[name] ?? spec.default;
            const text = value == null ? "" : typeof value === "object" ? JSON.stringify(value) : String(value);
            const input = spec.choices.length
              ? h("select", {disabled: Boolean(spec.fixed)},
                  spec.choices.map((choice) => h("option", {value: choice, selected: choice === value}, choice)))
              : h("input", {
                  type: spec.type === "boolean" ? "checkbox" : ["number", "integer"].includes(spec.type) ? "number" : "text",
                  value: text, checked: spec.type === "boolean" && value === true, step: spec.type === "integer" ? 1 : "any",
                  min: spec.range?.[0], max: spec.range?.[1], disabled: Boolean(spec.fixed),
                });
            input.addEventListener("change", () => {
              input.setCustomValidity("");
              const sectionOverrides = overrides[section] ??= {};
              if (input.type !== "checkbox" && !input.value.trim()) { delete sectionOverrides[name]; return; }
              try {
                sectionOverrides[name] = input.type === "checkbox" ? input.checked :
                  spec.type === "array" ? JSON.parse(input.value) :
                  ["number", "integer"].includes(spec.type) ? Number(input.value) : input.value;
              } catch { input.setCustomValidity("Enter a JSON array."); }
            });
            const row = h("label", {class: "sandbox-setting"}, h("span", {}, labelFor(name)), input,
              h("small", {class: "muted"}, spec.fixed ?? spec.help));
            rows.push({row, key: `${section} ${name} ${labelFor(name)} ${spec.help}`.toLowerCase()});
            return row;
          })));
      const search = h("input", {type: "search", placeholder: "Find a setting", "aria-label": "Find a setting"});
      search.addEventListener("input", () => {
        const term = search.value.toLowerCase().trim();
        for (const entry of rows) entry.row.hidden = !entry.key.includes(term);
        groups.forEach((group) => {
          group.hidden = !Array.from(group.querySelectorAll("label")).some((row) => !row.hidden);
          if (term && !group.hidden) group.open = true;
        });
      });
      const form = h("form", {onsubmit: async (event) => {
        event.preventDefault();
        if (!confirm("Apply these settings and reset the ranch?")) return;
        try { await api("sandbox/reset", {preset, overrides}); location.reload(); }
        catch (e) { toast(e.message); }
      }}, search, h("p", {class: "muted"}, "Applying settings starts a fresh simulation with this preset."),
        groups, h("button", {class: "primary"}, "Apply and reset"));
      details.append(form);
    } catch (e) { toast(e.message); }
    finally { loading.remove(); }
  });
  return details;
}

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
  app.advanced ??= advancedSettings(ranch.preset);
  const canSkip = ["running", "paused", "fast_forwarding"].includes(ranch.state);
  return h("section", {},
    h("h2", {}, PRESETS[ranch.preset]),
    h("div", {class: "row"},
      h("label", {}, "Speed ", h("select", {"aria-label": "Simulation speed",
        onchange: (event) => change({speed: Number(event.target.value)})},
        [1, 5, 10, 30, 60].map((n) => h("option", {value: n, selected: n === ranch.speed}, `${n}×`)))),
      h("button", {onclick: () => change({paused: !ranch.paused})}, ranch.paused ? "Resume" : "Pause")),
    h("div", {class: "row"},
      [1, 6, 24].map((hours) => h("button", {disabled: !canSkip || ranch.skip_to != null,
        onclick: () => change({skip_s: hours * 3600})}, `Fast-forward ${hours} h`)),
      ranch.skip_to != null && h("button", {onclick: () => change({skip_s: 0})}, "Stop fast-forward")),
    ranch.skip_to != null && h("p", {class: "muted"}, `Advancing to ${when(ranch.skip_to)}`),
    movementCard(app.movement),
    app.advanced,
    h("h2", {}, "Ranch access"),
    h("p", {class: "muted"}, `This browser owns the sandbox and can manage its fences. It expires ${new Date(ranch.expires_at).toLocaleDateString()}.`),
    h("h2", {}, "Reset ranch"),
    h("div", {class: "row"}, preset,
      h("button", {onclick: () => action("Reset this ranch and clear its data?",
        () => api("sandbox/reset", {preset: preset.value}))}, "Reset")),
    h("button", {onclick: () => action("Delete this sandbox?",
      () => api("sandbox", undefined, "DELETE"))}, "Delete ranch"));
}

function showSandboxStart() {
  clearInterval(app.timer);
  app.timer = null;
  $("app").hidden = true;
  $("login").hidden = true;
  $("sandbox-start").hidden = false;
}
$("sandbox-preset").replaceChildren(...presetOptions("demo"));
$("sandbox-start").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button");
  button.disabled = true;
  $("sandbox-error").textContent = "";
  try {
    await api("sandbox", {preset: $("sandbox-preset").value});
    location.reload();
  } catch (e) {
    $("sandbox-error").textContent = e.message;
    button.disabled = false;
  }
});

function showLogin() {
  clearInterval(app.timer);
  app.timer = null;
  $("app").hidden = true;
  $("login").hidden = false;
}

async function whoAmI() {
  try { Object.assign(session, await api("me")); } catch { /* an older engine: owner-only */ }
  $("demo").hidden = sandboxPage || !(session.public && !session.owner);
  $("make-ranch").hidden = !session.sandbox;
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
  $("app").hidden = false;
  if (!app.map) {
    app.map = new RanchMap("map", {
      onAnimal: (id) => { if (app.tab === "map") app.select(id); },
      onTap: (p) => app.tab === "fence" && app.fence.tap(p),
    });
    app.fence = new FenceTab(app);
    for (const b of document.querySelectorAll("nav button")) b.addEventListener("click", () => app.setTab(b.dataset.tab));
    app.mapbar();
  }
  await app.map.ready;
  app.map.basemap(app.background);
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
    await api("login", { password: $("password").value });
    $("password").value = "";
    start();
  } catch (err) {
    $("login-error").textContent = err.status === 401 ? "Wrong password" : err.message;
  }
});
document.addEventListener("visibilitychange", () => { if (!document.hidden && app.timer) app.refresh(); });
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
$("owner-login").addEventListener("click", showLogin);
$("back-to-demo").addEventListener("click", () => start());
$("demo-help").addEventListener("click", () => $("help").showModal());
$("demo-feedback").addEventListener("click", () => $("feedback").showModal());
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
  api("sandbox").then(start, (error) => {
    showSandboxStart();
    if (error.status !== 404) $("sandbox-error").textContent = error.message;
  });
} else {
  whoAmI().then(() => api("state")).then(start, showLogin);
}
window.openPasture = app; // for poking at it from the console
