import {test} from "node:test";
import assert from "node:assert/strict";
globalThis.location = {pathname: "/"};
const {grazingArea} = await import("../../app/web/planner.js");

test("head-days use only exclusive acres, including the smallest stay", () => {
  const d = {days: 4, cells: [{acres: 15, exclusive_acres: 10}, {acres: 25, exclusive_acres: 20}]};
  assert.equal(grazingArea(d, 50), "10–20 exclusive acres per stay · 10.0–20.0 head-days/acre. Check forage separately.");
  assert.doesNotMatch(grazingArea(d, 0), /head-days/);
});
