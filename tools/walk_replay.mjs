#!/usr/bin/env node
// Replay a recorded walk (the JSON the walk page saves) through the collar firmware, the same WebAssembly the phone ran.
// Prints every change of state, warning tone and pulse, then a summary. A walk recorded once can be replayed against
// every later firmware build: real GPS becomes a regression fixture.
//
//   node tools/walk_replay.mjs walk.json            replay a recorded walk
//   node tools/walk_replay.mjs --synthetic          a made-up walk (straight out through a fence, GPS noise), as a check
//   node tools/walk_replay.mjs walk.json --json     the summary as JSON
//   node tools/walk_replay.mjs walk.json --zone 15  replay with another warning-zone width (metres)
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { loadCollar, evidence } from "../app/web/walk/collar.js";

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const opt = (name, d) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : d; };

function synthetic(seed = 1) {
  // A 100 x 100 m square near Amarillo; walk from the middle due east at 1.2 m/s for 120 s, 1 Hz, 3 m accuracy,
  // with ~1.5 m of wandering error. The fence line is 50 m out, so the walker crosses it at ~42 s.
  let s = seed;
  const rnd = () => { s = (s * 1103515245 + 12345) & 0x7fffffff; return s / 0x7fffffff - 0.5; };
  const lat0 = 35.2, lon0 = -101.8, mLat = 1 / 111195, mLon = 1 / (111195 * Math.cos(lat0 * Math.PI / 180));
  const sq = 50;
  const points = [[lat0 - sq * mLat, lon0 - sq * mLon], [lat0 - sq * mLat, lon0 + sq * mLon],
    [lat0 + sq * mLat, lon0 + sq * mLon], [lat0 + sq * mLat, lon0 - sq * mLon]];
  const fixes = [];
  let ex = 0, ey = 0;
  for (let t = 0; t <= 120; t++) {
    ex = 0.9 * ex + rnd() * 0.6; ey = 0.9 * ey + rnd() * 0.6;
    const x = -10 + 1.2 * t + ex, y = ey;
    fixes.push({ t: 1000 + t * 1000, timeS: 1765000000 + t, lat: lat0 + y * mLat, lon: lon0 + x * mLon,
      accuracy: 3, speed: 1.2 + rnd() * 0.2, heading: 90 + rnd() * 10 });
  }
  return { version: 1, fence: { points, zoneM: 10 }, fixes, motion: fixes.map((f) => f.t) };
}

const file = args.find((a) => !a.startsWith("--") && args[args.indexOf(a) - 1] !== "--zone");
const walk = args.includes("--synthetic") || !file ? synthetic() : JSON.parse(readFileSync(file, "utf8"));
const zoneM = Number(opt("--zone", walk.fence.zoneM ?? 10));

const wasm = readFileSync(join(here, "../app/web/walk/collar.wasm"));
const collar = await loadCollar(wasm);
if (!collar.setFence(walk.fence.points, { zoneM })) throw new Error("fence rejected by the firmware");
const t0 = walk.fixes[0]?.t ?? 0;
collar.boot(t0 - 1000, { species: 1, motionMode: walk.motionMode ?? 0 });

// Merge fixes and motion ticks in time order; between events, wake the firmware as it asks (every 100 ms of sim time
// at most, so tones and the pulse sequence advance as they would on the board).
const events = [...walk.fixes.map((f) => ({ t: f.t, f })), ...(walk.motion ?? []).map((t) => ({ t, m: true }))]
  .sort((a, b) => a.t - b.t);
const lines = [];
let prev = collar.read();
const sum = { fixes: 0, warnings: 0, pulses: 0, toneSeconds: 0, pulseEnergiesJ: [], states: {}, minMarginM: null, safeSeconds: 0 };
let lastT = t0;
const fmt = (t) => ((t - t0) / 1000).toFixed(1).padStart(7) + " s";
function observe(t) {
  const r = collar.read();
  const dt = (t - lastT) / 1000;
  if (prev.buzzerHz > 0) sum.toneSeconds += dt;
  if (prev.stateCode === 5) sum.safeSeconds += dt;
  sum.states[prev.state] = (sum.states[prev.state] ?? 0) + dt;
  lastT = t;
  if (r.state !== prev.state) {
    lines.push(`${fmt(t)}  ${prev.state} -> ${r.state}` + (r.marginM != null ? `  (${r.marginM.toFixed(1)} m from the line)` : ""));
    if (r.state === "warning") sum.warnings++;
  }
  if ((r.buzzerHz > 0) !== (prev.buzzerHz > 0)) lines.push(`${fmt(t)}  tone ${r.buzzerHz > 0 ? "on" : "off"}`);
  if (r.pulses > prev.pulses) {
    sum.pulses += r.pulses - prev.pulses;
    sum.pulseEnergiesJ.push(+r.lastPulseJ.toFixed(3));
    lines.push(`${fmt(t)}  PULSE ${r.lastPulseJ.toFixed(2)} J stored, ${r.marginM?.toFixed(1)} m, heading out: ${r.headingOut}`);
  }
  if (r.marginM != null && (sum.minMarginM == null || r.marginM < sum.minMarginM)) sum.minMarginM = r.marginM;
  prev = r;
}
for (const e of events) {
  for (let t = lastT + 100; t < e.t; t += 100) { collar.run(t); observe(t); }
  if (e.m) collar.motion();
  else { collar.fix(e.t, e.f); sum.fixes++; }
  collar.run(e.t);
  observe(e.t);
}
const end = lastT + 30000;  // let any sequence finish
for (let t = lastT + 100; t <= end; t += 100) { collar.run(t); observe(t); }

sum.evidence = evidence(walk);
if (args.includes("--json")) {
  console.log(JSON.stringify(sum, null, 2));
} else {
  console.log(lines.join("\n"));
  console.log(`\n${sum.fixes} fixes, ${sum.warnings} warnings, ${sum.toneSeconds.toFixed(0)} s of tone, ${sum.pulses} pulses` +
    (sum.pulses ? ` (${sum.pulseEnergiesJ.join(", ")} J stored)` : "") +
    `, closest ${sum.minMarginM?.toFixed(1)} m, ${sum.safeSeconds.toFixed(0)} s in safe state`);
  console.log("GPS evidence:", JSON.stringify(sum.evidence));
}
