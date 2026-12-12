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
