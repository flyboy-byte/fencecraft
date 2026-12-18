import {test} from "node:test";
import assert from "node:assert/strict";

globalThis.location = {pathname: "/"};
const {checkIds, checkCollars} = await import("../../app/web/views.js");

const collar = {id: 4, last_rx: 1000, last_status: 995, last_fix: 995, flags: 1,
  lat: 34, lon: -102, fence_running: 7};
function check(patch, since = 900) {
  const state = {ranch_time: 1010, report_interval_min: 5, fence: {current: {version: 7}, next: {version: 8}},
    collars: [{...collar, ...patch}]};
  return checkCollars(state, [4], since)[0];
}

test("require distinct radio IDs even with leading zeros", () => {
  assert.deepEqual(checkIds("1001, 1002 1003"), [1001, 1002, 1003]);
  for (const input of ["", "0", "4 04", "1,abc", "4294967295"]) assert.throws(() => checkIds(input));
});
test("a recent event or an old GPS point cannot stand in for a new report and fix", () => {
  assert.ok(check({}).fix);
  assert.ok(!check({}, 995).report);
  assert.ok(!check({last_fix: 991}).fix);
  assert.ok(!check({flags: 0}).fix);
  assert.ok(!check({last_status: 1011}).report);
  assert.ok(!check({last_status: 50}, 1).report);
});
test("compare current fence, account for overrides and exclude inactive collars", () => {
  assert.ok(check({}).matched);
  for (const data of [{own_fence: 3}, {fence_running: 8}, {retired: true}, {spare: true}, {fence_off_at: 994}])
    assert.ok(!check(data).matched);
});
