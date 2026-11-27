# Server (engine)

`engine/`: one Python process (ingest, FastAPI, fence pipeline, alerts) on Postgres + PostGIS. **Built**, driven by the
simulator; not deployed. How it works, API, alerts and measured speed: [../docs/engine.md](../docs/design/engine.md).
Deploy: [../deploy/README.md](../deploy/README.md). Tests: `pytest tests/test_engine.py` (starts a throwaway database).
