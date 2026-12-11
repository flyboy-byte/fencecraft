// W2 (build-sheets): F5 one time format, F9 Off fence waits for the collar. Run with `node --test tests/web/`.
import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.location = { pathname: "/" };
const { kind, offFenceStatus, pulseAvailability, setDayOne, when } = await import("../../app/web/ui.js");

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
