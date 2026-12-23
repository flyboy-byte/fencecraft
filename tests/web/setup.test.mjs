import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.location = { pathname: "/", search: "" };
globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.document ??= { getElementById: () => null, createElement: () => ({}) };
const { setupProgress, setupSteps } = await import("../../app/web/setup.js");

const base = { id: "base1", online: true, radio_connected: true, seen_s_ago: 3 };
const empty = { bases: [{ id: "base1", online: false, radio_connected: false, seen_s_ago: null }], collars: [], paddocks: [], marks: [],
  fence: null, phone_alerts: false, training: null };
const step = (s, key) => setupSteps(s).find((x) => x.key === key);

test("a brand-new ranch starts at the base, and each fault says its own fix", () => {
  const p = setupProgress(empty);
  assert.equal(p.done, 0);
  assert.equal(p.next.key, "base");
  assert.match(p.next.help, /--check/);
  assert.match(step({ ...empty, bases: [{ ...base, radio_connected: false }] }, "base").help, /USB cable/);
  assert.match(step({ ...empty, bases: [{ ...base, online: false, seen_s_ago: 900 }] }, "base").help, /gone quiet/);
});

test("steps follow what the ranch reports and come undone when it does", () => {
  const collar = { id: 1000, last_rx: 5, lat: null, lon: null };
  const s = { ...empty, bases: [base], collars: [collar] };
  assert.equal(setupProgress(s).next.key, "collars");
  assert.match(step(s, "collars").help, /none with a position/);
  s.collars = [{ ...collar, lat: 34, lon: -104 }, { id: 9, spare: true, last_rx: 5, lat: 34, lon: -104 }];
  assert.match(step(s, "collars").help, /1 of 1/);
  Object.assign(s, { paddocks: [{ id: 1 }], marks: [{ kind: "water" }], phone_alerts: true });
  assert.equal(setupProgress(s).next.key, "fence");
  s.fence = { current: { version: 1 }, delivery: { target: 2, running: 1 } };
  assert.equal(step(s, "fence").done, false);
  s.fence.delivery.running = 2;
  assert.equal(setupProgress(s).fenced, true);
  assert.equal(setupProgress(s).next.key, "training");
  s.training = { state: "running" };
  assert.equal(setupProgress(s), null);
  s.bases = [{ ...base, radio_connected: false }];
  assert.equal(setupProgress(s).next.key, "base");
});
