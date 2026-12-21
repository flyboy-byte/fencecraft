import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.location = { pathname: "/" };
const { needsBatteryCheck } = await import("../../app/web/views.js");
const { FLAG } = await import("../../app/web/ui.js");

test("battery checks keep low readings across other collar states", () => {
  for (const c of [{batt: 0}, {batt: 19, state: 3}, {batt: null, flags: FLAG.lowBatt},
                   {batt: 15, last_rx: null}, {batt: 18, flags: FLAG.charging}]) {
    assert.equal(needsBatteryCheck(c), true);
  }
});

test("unreported, normal and inactive collars stay out of the battery round", () => {
  for (const c of [{}, {batt: null}, {batt: 255}, {batt: 20}, {batt: 0, spare: true},
                   {flags: FLAG.lowBatt, retired: true}]) {
    assert.equal(needsBatteryCheck(c), false);
  }
});
