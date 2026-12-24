# Runs to leave going

2026-12-24. For a person or an agent with a spare computer. Each answers a question we have, needs no new code and touches nothing live.
Simulated cows only: they can show the software is wrong, never that it is safe on real cattle.

## Set up once
```sh
git clone https://github.com/flyboy-byte/fencecraft && cd fencecraft
python -m venv .venv && .venv/bin/pip install -e '.[dev]'
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build
docker build -t openpasture-db -f deploy/db.Dockerfile deploy
docker run -d --rm --name fc-runs --network host -e POSTGRES_PASSWORD=test --tmpfs /var/lib/postgresql/data openpasture-db -p 55439 -c listen_addresses=127.0.0.1
export OP_TEST_DB='postgresql://postgres:test@127.0.0.1:55439/postgres?sslmode=disable'
export OPSIM_LIB=$PWD/firmware/build/sim/libopsim.so PYTHONPATH=$PWD/server:$PWD/sim:$PWD/base:$PWD/tools
mkdir -p runs/background
```
Linux. `runs/` is ignored by git. Stop the database at the end with `docker stop fc-runs`.

## The runs
Times are from one 2026 laptop running ten at once; yours will differ. Add `nice -n 10` in front to keep the computer usable.

**1. Do bigger herds leave the water lane?** (OW-50) Hours a seed: six cows took about 2 h 10 min. Use seeds from 4 up; 1-3 are done.
```sh
for m in "" --separate-water; do .venv/bin/python tools/planner_move_trial.py --loop --cows 20 --after-min 5760 --seeds 4 5 6 $m; done > runs/background/stays.jsonl
.venv/bin/python tools/planner_grazing_report.py < runs/background/stays.jsonl
```
**2. Do whole rotations still finish?** Ten hours a move, seeds nobody has tried. Any stop or fallback is news.
```sh
.venv/bin/python tools/planner_move_trial.py --loop --cows 6 --after-min 600 --seeds {13..40} > runs/background/rotations.jsonl
```
**3. The test that failed once.** (OW-26) Run it under load; one failure with its output is the find. About 3 minutes each on a busy laptop.
```sh
for i in {1..50}; do .venv/bin/pytest -q tests/test_e2e.py -k test_sim_agent_engine || break; done 2>&1 | tee runs/background/e2e.log
```
**4. A ranch left running, then judged.** The tool gives about 75 minutes. It checks every alert against where the cows really were.
```sh
.venv/bin/python tools/soak.py run runs/background/soak --cows 100 --days 3 --speed 60 --disrupt
```
**5. How slow does it get?** (OW-40) 300 collars and a year of reports.
```sh
.venv/bin/python tools/loadgen.py --db "$OP_TEST_DB" --collars 300 --seconds 600 --year | tee runs/background/load.log
```

Checked by Claude 2026-12-24, on short versions: 1 (its summary tool), 2, 3 and 5. Run 4 follows the tool's own help. The full lengths of 2-5 have not been run from this page.

## Send it back
One pull request titled `Run 2: seeds 13-40`. Give the commit (`git rev-parse HEAD`), the exact command, the seeds, what finished, what stopped, and the summary.
Say if you cut it short. Put raw output in `docs/research/planner-stays/` for runs 1 and 2 (under 1 MB); paste the rest.
**A boring result counts:** "28 of 28 finished" is what we are missing. Don't drop a bad seed.
