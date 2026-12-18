# App room (ranch app)

The rancher's phone app: a PWA in plain JavaScript (no build step), served by the engine. Tabs: Map, Fence, Alerts, Herd, More (+ Ranch in a sandbox). MapLibre GL JS 5.24.0 in `web/vendor/`.

## Run it
Open the engine's address (local: `tools/local-ranch.sh up 10`, then http://127.0.0.1:8800). Live: https://demo.fencecraft.flyboybyte.com and `/mine`. Tests: `pytest tests/test_pwa.py tests/test_web_js.py`, phone checks in `tests/test_*_phone.py`. Bump `CACHE` in `web/sw.js` when a file changes.

## Pieces
| Piece | What |
|---|---|
| `web/app.js` | the app shell, map top cards, refresh |
| `web/map.js`, `snap.js` | the map, paddock chips, snapping while drawing |
| `web/views.js`, `chart.js`, `report.js` | herd, alerts, more, cow page charts, weekly report |
| `web/fence.js`, `paddock.js`, `move.js`, `marks.js` | paddocks, rotations, strips, moves, water and gates |
| `web/ui.js`, `app.css`, `sw.js` | helpers, styles, offline cache |
| `web/walk/` | "Walk the fence" (`/walk/`): the real collar firmware on the phone's GPS, you are the cow; saves walks for `tools/walk_replay.mjs` |
| `android/` | Phone collar: the same firmware in a native Android app, running all day in the background on the phone's GPS; logs walks in the same format ([README](android/README.md)) |

## Talks to
- **Engine room:** everything through its API.

## State (2026-12-05)
Built and live (`0b0297a`); checked in Chromium at 390/412 px (phone walk, spare and group pickers), never on a range of
real phones; no Android wrapper yet. Service-worker cache `pasture-93`.

## Docs in this room
| Doc | What |
|---|---|
| [features.md](docs/features.md) | features wanted and built |
| [design.md](docs/design.md) | the design system: tokens, pieces, rules (2026-12-04) |
Audits of the app: [../docs/history/audits/monil-rancher-audit-2026-12-01.md](../docs/history/audits/monil-rancher-audit-2026-12-01.md).

Scopes written before the build (app): [docs/history/scopes/](../docs/history/scopes/).

## Five collars on the bench

Use **Herd → Check collars** on a private ranch. Enter the IDs on your labels, including the
ones missing from Herd, then start the check. It watches new reports while the dialog is open.
Starting again resets the observation window. The phone never pairs a radio or sends a fence from this dialog.

1. Use an isolated [engine and database](../deploy/README.md) with the wall clock and public access off.
   Run Compose without the sim profile. Never point a test radio at the public demo or an occupied ranch.
   Provision one base and five distinct collar IDs on the same radio network. Keep the base ID distinct.
   Use matching modem settings and the USB base build with the Pi agent. See [pairing PR #160](https://github.com/flyboy-byte/fencecraft/pull/160).
2. Connect the base radio over USB to the Linux agent. Use the engine's agent token and HTTPS address
   in [the Pi deployment](../deploy/compose.pi.yml). Keep the agent data volume across restarts.
   The agent token, radio key and phone login have separate jobs. Keep all three private.
3. On a bench without animals or an output stage, power up one labeled collar at a time. Check
   that the expected ID appears. The first uplink creates its record. A wrong ID can also create a
   record, so compare the labels even when the herd count looks right. Give each a clear view of the sky.
4. Recheck the whole set. Look for new status, GPS in that status, and the reported fence version.
   With no fence assigned, a report and position are the first two checks. Use the separate Fence
   workflow on the isolated bench to exercise delivery. A scheduled fence has its own herd-wide
   totals. Inspect the waiting IDs, then check again after activation. A matching version does
   not establish location inside the fence, reliable coverage, correct fit or animal readiness.
5. Reconnect the base and repeat with the same IDs. Record any silent unit and recovery time.
   A stuck report can be a clock, radio, power or routing problem. Check those before provisioning again.

To rehearse without hardware, build [libopsim](../sim/README.md) and run
`python -m pytest -q tests/test_collar_check.py` with PostGIS, Playwright and Chromium available.
The test starts the firmware simulator and Linux agent with an isolated engine. It checks a missing ID
and then all five live reports in the mobile UI. TCP replaces the physical serial cable and RF is simulated.
