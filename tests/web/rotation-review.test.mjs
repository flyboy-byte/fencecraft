import {test} from "node:test";
import assert from "node:assert/strict";

globalThis.location = {pathname: "/"};
const {rotationReview} = await import("../../app/web/planner.js");
const saved = [1,2,3].map(id => ({id, name: "Field " + id, rest_ready_d: 4}));
function review(rows, loop = false) {
  return rotationReview({steps: rows.map(([paddock_id, days]) => ({paddock_id, days})), loop}, saved);
}

test("a single pass does not imply future rest", () => {
  assert.deepEqual(review([[1, 1.5], [2, 4]]), {total: 5.5, count: 2, minimum: null, short: []});
});
test("shortest loop rest includes the return across the end", () => {
  const result = review([[1, 2], [2, 5], [1, 2], [3, 1]], true);
  assert.equal(result.minimum, 1);
  assert.deepEqual(result.short, [{name: "Field 1", days: 1, target: 4}]);
});
test("repeat stays in a single pass and consecutive duplicates", () => {
  assert.equal(review([[1, 1], [2, 4], [1, 2]]).minimum, 4);
  assert.equal(review([[1, 1], [1, 2]]).minimum, 0);
});
test("missing paddocks and invalid days prevent a misleading preview", () => {
  for (const rows of [[], [[4, 2]], [[1, 0]], [[1, NaN]], [[1, 366]], Array(51).fill([1, 5])])
    assert.ok(review(rows).error);
});
