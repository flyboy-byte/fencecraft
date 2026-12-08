// Walk the fence: the collar firmware (WebAssembly) on the phone's GPS. You are the cow.
import { loadCollar, derivedMotion, evidence, SAFE_REASONS } from "./collar.js";

const $ = (id) => document.getElementById(id);
const STATE_COLORS = { idle: "#1e8f4e", warning: "#e09a1a", pulsing: "#c8322a", escaped: "#c8322a",
  "outside at start": "#7b48c8", safe: "#7b48c8" };
const KEY = "fencecraft-walk-fence";

let collar = null;
let fix = null;          // latest phone fix
let prevFix = null;
let corners = JSON.parse(localStorage.getItem(KEY) || "[]");
let cornersFrom = localStorage.getItem(KEY + "-from") || "unknown";  // photo | gps | square | mixed
let walking = false;
let audio = null, osc = null, gain = null, wakeLock = null;
let record = null;
let lastPulses = 0, lastMotionAt = 0, loopTimer = 0;

const map = new maplibregl.Map({
  container: "map", center: [-101.8, 35.2], zoom: 4, maxZoom: 20, attributionControl: { compact: true },
  dragRotate: false, pitchWithRotate: false,
  style: {
    version: 8,
    sources: {
      aerial: { type: "raster", tileSize: 256, maxzoom: 16, attribution: "USGS The National Map",
        tiles: ["https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}"] },
    },
    layers: [
      { id: "bg", type: "background", paint: { "background-color": "#c9cfc0" } },
      { id: "aerial", type: "raster", source: "aerial" },
    ],
  },
});
const me = new maplibregl.Marker({ element: Object.assign(document.createElement("div"), { className: "w-me" }) });
const empty = { type: "FeatureCollection", features: [] };
map.on("load", () => {
  map.addSource("fence", { type: "geojson", data: empty });
  map.addSource("track", { type: "geojson", data: empty });
  map.addLayer({ id: "fence-fill", type: "fill", source: "fence", filter: ["==", "$type", "Polygon"],
    paint: { "fill-color": "#4cbb7f", "fill-opacity": 0.12 } });
  map.addLayer({ id: "fence-line", type: "line", source: "fence", filter: ["!=", "$type", "Point"],
    paint: { "line-color": "#ffffff", "line-width": 3 } });
  map.addLayer({ id: "fence-corners", type: "circle", source: "fence", filter: ["==", "$type", "Point"],
    paint: { "circle-radius": 6, "circle-color": "#fff", "circle-stroke-color": "#1d6b44", "circle-stroke-width": 2 } });
  map.addLayer({ id: "track", type: "circle", source: "track",
    paint: { "circle-radius": ["case", ["get", "pulse"], 9, 4], "circle-color": ["get", "color"],
      "circle-stroke-color": "#fff", "circle-stroke-width": ["case", ["get", "pulse"], 2, 0] } });
  drawFence();
});

function drawFence() {
  const src = map.getSource("fence");
  if (!src) return;
  const ring = corners.map(([lat, lon]) => [lon, lat]);
  const features = corners.map(([lat, lon]) => ({ type: "Feature", geometry: { type: "Point", coordinates: [lon, lat] } }));
  if (corners.length >= 3) features.push({ type: "Feature", geometry: { type: "Polygon", coordinates: [[...ring, ring[0]]] } });
  else if (corners.length === 2) features.push({ type: "Feature", geometry: { type: "LineString", coordinates: ring } });
  src.setData({ type: "FeatureCollection", features });
  localStorage.setItem(KEY, JSON.stringify(corners));
  localStorage.setItem(KEY + "-from", cornersFrom);
  $("undo").disabled = $("clear").disabled = walking || corners.length === 0;
  $("start").disabled = walking || corners.length < 3 || !collar;
  if (!fix) return;
  $("setup-hint").textContent = corners.length < 3
    ? `${corners.length} corner${corners.length === 1 ? "" : "s"}. Tap the corners of a real fence on the photo (best: the photo doesn't share your phone's GPS error), mark them where you stand, or make a square.`
    : `${corners.length} corners. Stand inside, put the collar on, then walk toward a side.`;
}

// ---- GPS ----
function onPosition(p) {
  const c = p.coords;
  const cur = { t: Date.now(), timeS: Math.floor(p.timestamp / 1000), lat: c.latitude, lon: c.longitude, accuracy: c.accuracy };
  const d = derivedMotion(prevFix, cur);
  cur.speed = Number.isFinite(c.speed) && c.speed !== null ? c.speed : d.speed;
  cur.heading = Number.isFinite(c.heading) && c.heading !== null ? c.heading : d.heading;
  prevFix = fix = cur;
  me.setLngLat([cur.lon, cur.lat]).addTo(map);
  if (!map._walkCentered) { map.jumpTo({ center: [cur.lon, cur.lat], zoom: 18 }); map._walkCentered = true; }
  $("mark").disabled = $("square").disabled = walking;
  $("acc").textContent = `±${cur.accuracy.toFixed(0)} m`;
  if (!walking) drawFence();
  if (walking) {
    record.fixes.push(cur);
    collar.fix(cur.t, cur);
  }
}
function onGpsError(e) {
  $("setup-hint").textContent = e.code === 1
    ? "Location is blocked. Allow it for this site in the browser's settings."
    : `GPS: ${e.message}`;
}
if ("geolocation" in navigator) {
  navigator.geolocation.watchPosition(onPosition, onGpsError, { enableHighAccuracy: true, maximumAge: 0, timeout: 30000 });
} else onGpsError({ message: "this browser has no location" });

// ---- fence ----
$("mark").onclick = () => {
  if (!fix) return;
  if (fix.accuracy > 10 && !confirm(`GPS is only good to ±${fix.accuracy.toFixed(0)} m here. Mark anyway?`)) return;
  corners.push([fix.lat, fix.lon]);
  cornersFrom = corners.length === 1 || cornersFrom === "gps" ? "gps" : "mixed";
  drawFence();
};
// Corners from the aerial photo: an independent truth for "how far was the GPS from the real fence".
map.on("click", (e) => {
  if (walking) return;
  corners.push([e.lngLat.lat, e.lngLat.lng]);
  cornersFrom = corners.length === 1 || cornersFrom === "photo" ? "photo" : "mixed";
  drawFence();
});
$("square").onclick = () => {
  if (!fix) return;
  const h = Number($("square-m").value) / 2;
  const mLat = 1 / 111195, mLon = 1 / (111195 * Math.cos(fix.lat * Math.PI / 180));
  corners = [[-h, -h], [-h, h], [h, h], [h, -h]].map(([y, x]) => [fix.lat + y * mLat, fix.lon + x * mLon]);
  cornersFrom = "square";
  drawFence();
  map.fitBounds([[fix.lon - h * mLon * 1.6, fix.lat - h * mLat * 1.6], [fix.lon + h * mLon * 1.6, fix.lat + h * mLat * 1.6]]);
};
$("undo").onclick = () => { corners.pop(); drawFence(); };
$("clear").onclick = () => { corners = []; drawFence(); };

// ---- the collar ----
fetch("collar.wasm").then((r) => r.arrayBuffer()).then(loadCollar)
  .then((c) => { collar = c; drawFence(); })
  .catch((e) => { $("setup-hint").textContent = `The collar firmware didn't load: ${e.message}`; });

function onMotion(e) {
  const a = e.acceleration;
  let m = 0;
  if (a && a.x !== null) m = Math.hypot(a.x, a.y, a.z);
  else if (e.accelerationIncludingGravity) {
    const g = e.accelerationIncludingGravity;
    m = Math.abs(Math.hypot(g.x, g.y, g.z) - 9.81);
  }
  const now = Date.now();
  if (m > 0.6 && now - lastMotionAt > 500) {
    lastMotionAt = now;
    collar.motion();
    record.motion.push(now);
  }
}

$("start").onclick = async () => {
  if (!collar || corners.length < 3 || !fix) return;
  const zoneM = Number($("zone-m").value);
  if (!collar.setFence(corners, { zoneM })) {
    $("setup-hint").textContent = "The collar refused this fence (too many corners, or they cross).";
    return;
  }
  audio = new (window.AudioContext || window.webkitAudioContext)();
  osc = audio.createOscillator();
  gain = audio.createGain();
  gain.gain.value = 0;
  osc.type = "square";
  osc.connect(gain).connect(audio.destination);
  osc.start();
  try { wakeLock = await navigator.wakeLock?.request("screen"); } catch { wakeLock = null; }
  try {
    if (typeof DeviceMotionEvent?.requestPermission === "function") await DeviceMotionEvent.requestPermission();
  } catch { /* no motion: the collar judges movement from GPS speed (its default), so nothing is lost */ }
  window.addEventListener("devicemotion", onMotion);
  record = { version: 1, app: "fencecraft-walk", startedAt: new Date().toISOString(), firmware: 3,
    fence: { points: corners, zoneM, cornersFrom }, motionMode: 0, fixes: [], motion: [], states: [] };
  collar.boot(Date.now(), { species: 1, motionMode: 0 });
  lastPulses = 0;
  lastState = "";
  trackFeatures.length = 0;
  walking = true;
  $("stop").hidden = false;
  map.getSource("track")?.setData(empty);
  $("setup").hidden = true;
  $("live").hidden = false;
  $("save").disabled = true;
  loopTimer = setInterval(tick, 100);
};

$("stop").onclick = () => {
  walking = false;
  clearInterval(loopTimer);
  window.removeEventListener("devicemotion", onMotion);
  gain && (gain.gain.value = 0);
  osc?.stop();
  audio?.close();
  wakeLock?.release?.();
  $("setup").hidden = false;
  $("live").hidden = true;
  $("mark").disabled = $("square").disabled = false;
  drawFence();
  if (record?.fixes.length) {
    showEvidence(evidence(record));
    $("save").disabled = false;
    $("live").hidden = false;
    $("stop").hidden = true;
  }
};

function showEvidence(e) {
  const lines = [`${e.fixes} fixes over ${e.minutes} min, phone says ±${e.phoneAccuracyMedianM} m.`];
  if (e.standing) lines.push(`Standing still: half the fixes within ${e.cep50M} m of the spot, 95 % within ${e.cep95M} m (worst ${e.maxM} m). A warning zone narrower than about ${e.cep95M} m would sound on a cow standing at its edge.`);
  if (e.lineMedianM != null) lines.push(`From the drawn fence: median ${e.lineMedianM} m, 95 % within ${e.line95M} m` + (e.cornersFrom === "photo" ? " (corners from the photo: a real measure if you walked along the fence)." : " (corners not from the photo, so this mostly measures the walk, not the GPS)."));
  lines.push("Save the walk and send it over: it becomes a test case for every later firmware.");
  $("setup-hint").innerHTML = lines.map((l) => `<span style="display:block;margin-bottom:4px">${l}</span>`).join("");
}

$("save").onclick = async () => {
  const blob = new Blob([JSON.stringify(record)], { type: "application/json" });
  const name = `walk-${record.startedAt.slice(0, 16).replace(/[:T]/g, "")}.json`;
  const file = new File([blob], name, { type: "application/json" });
  if (navigator.canShare?.({ files: [file] })) {
    try { await navigator.share({ files: [file], title: "Fencecraft walk" }); return; } catch { /* cancelled: fall back to a download */ }
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
};

let lastState = "";
const trackFeatures = [];
function tick() {
  const now = Date.now();
  collar.run(now);
  const r = collar.read();
  // Sound: the firmware sets the buzzer frequency (its rising scale); the phone plays exactly that.
  if (r.buzzerHz > 0) {
    osc.frequency.setValueAtTime(r.buzzerHz, audio.currentTime);
    gain.gain.setTargetAtTime(0.25, audio.currentTime, 0.01);
  } else gain.gain.setTargetAtTime(0, audio.currentTime, 0.01);
  const pulsed = r.pulses > lastPulses;
  if (pulsed) {
    lastPulses = r.pulses;
    navigator.vibrate?.([400]);
    $("flash-j").textContent = `${r.lastPulseJ.toFixed(2)} J stored on the board model`;
    $("flash").hidden = false;
    setTimeout(() => { $("flash").hidden = true; }, 1500);
  }
  if (r.state !== lastState) {
    record.states.push({ t: now, state: r.state, marginM: r.marginM });
    lastState = r.state;
  }
  if (fix && (pulsed || !trackFeatures.length || now - trackFeatures.at(-1).properties.t > 1000)) {
    trackFeatures.push({ type: "Feature", geometry: { type: "Point", coordinates: [fix.lon, fix.lat] },
      properties: { t: now, color: STATE_COLORS[r.state] ?? "#999", pulse: pulsed } });
    map.getSource("track")?.setData({ type: "FeatureCollection", features: trackFeatures });
  }
  const pill = $("state-pill");
  pill.textContent = r.state;
  pill.className = `w-pill ${r.state.split(" ")[0]}`;
  $("margin").textContent = r.marginM == null ? "–"
    : r.marginM >= 0 ? `${r.marginM.toFixed(0)} m inside` : `${(-r.marginM).toFixed(0)} m outside`;
  $("gnss").textContent = r.gnssOn ? "on" : "off (saving battery)";
  $("heading").textContent = r.stationary ? "standing" : r.headingOut ? "heading out" : `${r.speed.toFixed(1)} m/s`;
  $("counts").textContent = `${r.audioCues} · ${r.pulses}`;
  $("why").textContent = explain(r);
}

function explain(r) {
  if (r.state === "safe") {
    const why = Object.entries(SAFE_REASONS).filter(([bit]) => r.safeReason & Number(bit)).map(([, w]) => w);
    return `Safe state: no sound, no pulse (${why.join(", ") || "starting up"}). It waits for a good fix.`;
  }
  if (r.state === "outside at start") return "You were outside when the fence started: the collar never pushes an animal it started outside. Walk in.";
  if (r.state === "escaped") return "Escaped: past 3 warning zones. It now only sounds while you walk further away, and may pulse twice to guide you home.";
  if (r.state === "pulsing") return "Pulse sequence: the board charges while the tone rises, then fires only if you are still heading out.";
  if (r.state === "warning") return r.headingOut ? "Warning: the tone rises for the audio scale. Turn back and it stops; keep going and it pulses."
    : "Warning zone. Turn back toward the middle and the tone stops.";
  if (!r.gnssOn) return "Far from the line, the collar turns its GPS off between fixes. Phone fixes that arrive meanwhile are ignored, as on a collar.";
  return "Inside. Walk toward a side: the tone starts at the warning zone.";
}
