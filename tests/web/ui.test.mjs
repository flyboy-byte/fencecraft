// W2 (build-sheets): F5 one time format, F9 Off fence waits for the collar. Run with `node --test tests/web/`.
import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.location = { pathname: "/" };
const { attentionReason, insideCount, kind, offFenceStatus, fenceModeLabel, pulseAvailability, setDayOne, speakFeet, when } = await import("../../app/web/ui.js");

const T = 1_780_000_800;  // 2026-05-28 20:40 UTC = 2:40 PM Mountain
const now = T + 60, heard = { last_rx: T, state: 0, flags: 1, fence_running: 5 };

test("F5: a sandbox time is Day N and the clock, no seconds", () => {
  setDayOne(T - 86400);
  assert.match(when(T), /^Day 2, 2:40\sPM$/);
  setDayOne(null);
  assert.doesNotMatch(when(T), /:\d\d:\d\d/);
});

test("F9: a cow sent off fence but still sounding shows as cued, not off", () => {
  assert.equal(kind({ ...heard, state: 1, fence_off_at: T - 30 }, now, 10), "cued");
  assert.equal(kind({ ...heard, fence_running: 0, fence_off_at: T - 30 }, now, 10), "off");
});

test("F9: off fence is pending until a report after it shows no fence", () => {
  const c = { ...heard, fence_off_at: T + 10, last_status: T };  // base down: no report since
  assert.equal(offFenceStatus(c), "going_off");
  assert.equal(offFenceStatus({ ...c, last_status: T + 600, fence_running: 0 }), "off");
  // #102: no fence running, but the collar says its Off isn't on flash yet: not confirmed.
  assert.equal(offFenceStatus({ ...c, last_status: T + 600, fence_running: 0, flags: 256 }), "going_off");
  assert.equal(offFenceStatus({ ...heard, fence_off_at: null, fence_on_at: T + 10, last_status: T }), "going_on");
  assert.equal(offFenceStatus({ ...heard, fence_off_at: null, fence_on_at: T - 10, last_status: T }), "on");
});

test("F11: pulse availability names each cause from the collar's own report", () => {
  const ok = { ...heard, last_status: T, flags: 1 | 2 };
  const s = (c) => pulseAvailability(c, now, 10)[0];
  assert.equal(s(ok), "Available");
  assert.equal(s({ ...ok, flags: ok.flags | 128 }), "Limited");
  assert.equal(s({ ...ok, flags: ok.flags | 64 }), "Limited");
  assert.equal(s({ ...ok, flags: ok.flags | 8 }), "Paused");
  assert.equal(s({ ...ok, flags: ok.flags | 4 }), "Paused");
  assert.equal(s({ ...ok, flags: 2 }), "Paused");  // no good fix
  assert.equal(s({ ...ok, fence_running: 0 }), "Paused");
  assert.equal(s({ ...ok, last_status: T - 86400 }), "Unknown");
  assert.equal(s({ ...ok, fence_off_at: T - 60, fence_running: 0 }), "Off");
});


test("Off fence summaries wait for a durable report after the request", () => {
  const pending = { ...heard, fence_running: 0, last_status: T, fence_off_at: T + 10 };
  assert.equal(pulseAvailability(pending, now, 10)[0], "Unknown");
  assert.equal(fenceModeLabel(pending), "Taking her off fence");
  const unsaved = { ...pending, last_status: T + 30, flags: 256 };
  assert.equal(pulseAvailability(unsaved, now, 10)[0], "Unconfirmed");
  assert.match(pulseAvailability(unsaved, now, 10)[1], /restart/);
  assert.equal(fenceModeLabel(unsaved), "Taking her off fence");
  const confirmed = { ...unsaved, flags: 1 };
  assert.equal(pulseAvailability(confirmed, now, 10)[0], "Off");
  assert.equal(fenceModeLabel(confirmed), "Off fence");
  assert.equal(fenceModeLabel({ ...heard, fence_on_at: T + 10, last_status: T }), "Putting her back on");
  assert.equal(fenceModeLabel({ ...heard, last_status: T }), "Inside, quiet");
  // Requesting Off must never conceal a warning or pulse the collar still reports.
  assert.equal(fenceModeLabel({ ...pending, state: 1 }), "Hearing a warning");
  assert.equal(fenceModeLabel({ ...pending, state: 2 }), "Pulse");
});

test("a low battery says what the collar has stopped doing", () => {
  const T = 1_800_000_000, now = T + 60;
  const cow = (over) => ({ last_rx: T, last_status: T, last_fix: T, state: 0, flags: 1 | 2 | 64, fence_running: 3, batt: 18, ...over });
  assert.equal(pulseAvailability(cow({}), now, 10)[0], "Limited");
  assert.equal(attentionReason(cow({}), now, 10), "low battery");
  assert.match(pulseAvailability(cow({ batt: 12 }), now, 10).join(" "), /Paused.*sound only/); // firmware: no pulses under 15 %
  assert.match(attentionReason(cow({ batt: 12 }), now, 10), /sound only/);
  assert.match(pulseAvailability(cow({ batt: 9, state: 5 }), now, 10).join(" "), /isn't holding her.*13 %/);
  assert.match(attentionReason(cow({ batt: 9, state: 5 }), now, 10), /too low to fence/);
  assert.equal(attentionReason(cow({ flags: 1 | 2, batt: 80 }), now, 10), "");
});

test("#203: a collar never located is waiting, not OK, and never counted as inside", () => {
  const T = 1_800_000_000, now = T + 60;
  const cow = (over) => ({ last_rx: T, last_status: T, last_fix: T, state: 0, flags: 3, fence_running: 4, lat: 34, lon: -104, batt: 80, ...over });
  const first = cow({ last_status: null, lat: null, lon: null, fence_running: null, flags: 0, batt: null });
  assert.equal(kind(first, now, 10), "status");
  assert.equal(kind(cow({ fence_running: null }), now, 10), "nofence");
  assert.equal(kind(cow({}), now, 10), "ok");
  assert.deepEqual(insideCount([cow({}), first, cow({ spare: true }), cow({ retired: true }), cow({ fence_off_at: T })], now, 10),
    { total: 2, inside: 1, waiting: 1 });
  assert.deepEqual(insideCount([cow({}), cow({ state: 5, flags: 67, batt: 8 })], now, 10), { total: 2, inside: 1, waiting: 0 }); // flat: not fenced
});

test("Fresh radio contact alone cannot confirm containment", () => {
  const good = { ...heard, last_status: T, last_fix: T, lat: 34, lon: -104, flags: 3 };
  const old = T - 1800;
  for (const [change, label] of [
    [{ last_status: null }, "status"],
    [{ last_fix: old, last_status: old }, "stale"],
    [{ last_fix: T - 1 }, "stale"],
    [{ flags: 2 }, "gps"],
    [{ flags: 1 }, "unknown"],
    [{ fence_running: 0 }, "nofence"],
    [{ state: 1, last_fix: old }, "cued"],
  ]) {
    const c = { ...good, ...change };
    assert.equal(kind(c, now, 10), label);
    assert.deepEqual(insideCount([good, c], now, 10), { total: 2, inside: 1, waiting: 1 });
  }
  assert.equal(kind({ ...good, state: 3, last_fix: null }, now, 10), "out");
  assert.equal(insideCount([{ ...good, spare: true }], now, 10).total, 0);
  assert.match(pulseAvailability(heard, now, 10)[1], /first status/);
});

test("engine messages are said in feet, and only the messages", () => {
  const got = speakFeet({ warnings: ["it pinches to under 35 m: 10 min, 100 m² left"], name: "35 m trap",
    check: { errors: ["stayed within 1,000 m for 8 h"] }, fence: { step_m: 50 } });
  assert.equal(got.warnings[0], "it pinches to under 110 ft: 10 min, 100 m² left");
  assert.equal(got.check.errors[0], "stayed within 0.6 mi for 8 h");
  assert.equal(got.name, "35 m trap");
  assert.equal(got.fence.step_m, 50);
});
