// Snapping while drawing (#100): run with `node --test tests/web/` (tests/test_web_js.py runs it in pytest).
import { test } from "node:test";
import assert from "node:assert/strict";
import { snapPoint } from "../../app/web/snap.js";

const project = ([lon, lat]) => ({ x: lon * 1000, y: -lat * 1000 });  // 1 px per 0.001 degree
const east = [[0, 0], [0.1, 0], [0.1, 0.1], [0, 0.1]];

test("a corner near another paddock's corner lands on it", () => {
  assert.deepEqual(snapPoint([0.105, 0.003], [east], project), [0.1, 0]);
});
test("a corner near an edge lands on the edge", () => {
  const [lon, lat] = snapPoint([0.108, 0.05], [east], project);
  assert.ok(Math.abs(lon - 0.1) < 1e-12 && Math.abs(lat - 0.05) < 1e-12);
});
test("a corner far from everything stays where it was put", () => {
  assert.deepEqual(snapPoint([0.3, 0.3], [east], project), [0.3, 0.3]);
});
