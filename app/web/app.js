import { KINDS, api, h, kind, session, setLoggedOut, toast, when } from "./ui.js";
import { RanchMap } from "./map.js";
import { FenceTab } from "./fence.js";
import { alertsView, animalSheet, herdView, moreView } from "./views.js";

const $ = (id) => document.getElementById(id);
const REFRESH_MS = 5000;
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
      this.state = await api("state");
      this.header();
      this.draw();
      if (this.tab === "fence") this.fence.render();
      else if (this.tab === "herd") { if (redraw || !this.busy()) this.panel.replaceChildren(...herdView(this).filter(Boolean)); }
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

function showLogin() {
  clearInterval(app.timer);
  app.timer = null;
  $("app").hidden = true;
  $("login").hidden = false;
}

async function whoAmI() {
  try { Object.assign(session, await api("me")); } catch { /* an older engine: owner-only */ }
  $("demo").hidden = !(session.public && !session.owner);
  try {  // first visit: explain the page once
    if (session.public && !session.owner && !localStorage.getItem("seen-help")) {
      localStorage.setItem("seen-help", "1");
      $("help").showModal();
    }
  } catch (e) { /* no storage: skip */ }
  $("back-to-demo").hidden = !session.public;
}

async function start() {
  await whoAmI();
  $("login").hidden = true;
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
whoAmI().then(() => api("state")).then(start, showLogin);
window.openPasture = app; // for poking at it from the console
