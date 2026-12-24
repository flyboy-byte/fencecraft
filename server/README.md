# Engine room (server)

One Python process on Postgres + PostGIS: ingest, the API the app uses, the fence pipeline, moves, rotations, strips, alerts, exports, and the sandboxes. Runs the live demo.

## Run it
```sh
tools/local-ranch.sh up 10     # database, engine, agent and a simulated ranch on this computer
pytest tests/test_engine.py     # starts a throwaway database
```
Deploy: [../deploy/README.md](../deploy/README.md) (`deploy/vps/ship.sh` for the live box).

## Pieces
| Piece | What |
|---|---|
| `engine/members.py` | Private ranch [logins](../docs/first-ranch.md#give-someone-their-own-login). Each request checks a hashed random session against the member row. Passwords use individual salts and [PBKDF2-HMAC-SHA256](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#pbkdf2). |
| `engine/api.py` | every HTTP route |
| `engine/ingest.py` | collar reports and events in |
| `engine/fences.py`, `limits.py` | fence checks and delivery |
| `engine/paddocks.py`, `moves.py`, `guide.py`, `rotation.py`, `strips.py`, `groups.py`, `marks.py` | paddocks and moving the herd |
| `engine/alerts.py`, `learning.py` | alerts, "learned the fence" |
| `engine/sandbox*.py`, `public.py` | visitor sandboxes, the public demo |
| `engine/exports.py`, `research.py` | CSV/GeoJSON, opt-in research data |
| `engine/schema.sql` | the database (re-applied on start) |

## Talks to
- **Base room:** reports in, fences out.
- **App room:** serves it and answers its API.
- **Sim room:** the sandbox worker runs a simulated ranch per visitor.

## State (2026-12-05)
Built, live (`0b0297a`); 375 Python tests passed, none skipped (whole repo, 2026-12-05). Codex audits #74-#77 acted on;
open: O60 (deleted paddocks leave the grazing record), retention (Q4).

## Docs in this room
| Doc | What |
|---|---|
| [engine.md](docs/engine.md) | how it works, API, alerts, measured speed (as built) |
| [ranch-planner.md](docs/ranch-planner.md) | scope, not built: draft the paddocks and rotation from a map; guide fixes from the ranch data |
| [data-model.md](docs/data-model.md) | tables and fence validation |
| [backend-engine.md](docs/backend-engine.md) | why one process, Pi targets |

Scopes written before the build (app-backend): [docs/history/scopes/](../docs/history/scopes/).
