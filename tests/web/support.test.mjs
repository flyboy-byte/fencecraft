import { test } from "node:test";
import assert from "node:assert/strict";

globalThis.location = { pathname: "/" };
const { supportSummary } = await import("../../app/web/views.js");

test("support text contains counts and link status without identities or free text", () => {
  const text = supportSummary({snapshotAt: 1000, snapshotStale: true, state: {
    bases: [{id: "private barn", online: true, radio_connected: false, backlog: "secret", downlink_ok: false},
            {id: "private well", online: false, token: "secret"}],
    collars: [{name: "private", lat: 33.1234}], move: {name: "private", state: "running"},
    fence: {delivery: {running: 0, stored: 3, waiting: 2}, rings: "secret"},
    report_interval_min: "private", alerts_open: 0,
  }});
  assert.doesNotMatch(text, /private|33\.1234|secret/);
  assert.match(text, /saved snapshot/);
  assert.match(text, /1970-01-01T00:00:01/);
  assert.match(text, /Base 2 · online: no/);
  assert.match(text, /fence sync: no/);
  assert.match(text, /running: 0 · stored: 3 · waiting: 2/);
});

test("legacy snapshot does not invent a successful poll", () => {
  const text = supportSummary({state: {base: {online: true}}, sandbox: {}});
  assert.match(text, /simulation/);
  assert.match(text, /Base 1 · online: yes/);
  assert.match(text, /fence sync: unknown/);
});
