# HANDOFF — open-pasture (replaced at each pause point, not appended)

Last updated 2026-11-27, pause for usage. **Direction (owner, #58): a full ranch sim with geofencing as a public demo
on the VPS, PWA + TWA, cows living there; no commitment to hardware.** Hardware path paused, not cancelled.

## Verify first
```sh
cd ~/projects/open-pasture
git status && git log --oneline -3   # clean, main = origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 39 tests
.venv/bin/python -m pytest -q        # 24 passed, ~6 min (needs docker)
```

## Doing right now: train the cows on real data
Owner: "It's data and we need to train and make our cows actually follow data."
- USDA CPER steer collars downloaded to `runs/data/cper/` (CARM.csv, TRM.csv, ~360 MB each, public domain, gitignored;
  re-download: ndownloader.figshare.com/files/44532044 and 44532056; dictionary 44532071). Both files complete (CARM 2.03M rows, TRM 3.66M rows).
  
- `sim/opsim/cattle/realdata.py` (written, **never run**): `summary` measures the real steers -> runs/data/cper/real.json;
  `compare --cattle yearlings` samples sim cows like those collars (5-min fixes, GPS error) and prints both.
- Next: run summary, run compare, then fit cow settings (`--cow name=value`, sim/opsim/cattle/params.py) to the real
  spread; hold out one treatment (CARM vs TRM) to check. Caveats: yearling steers, Colorado, big pastures; real times are
  local clock (MDT), sim hours are solar (~1 h apart). Other datasets: docs/audits/cow-audit-2026-11-27.md §3.

## Queue after the fit (Claude's order, PROPOSED)
1. Pass §4E (real steers). 2. Breeding states + heat/calving alerts (#62, §4F). 3. Fence vs outside numbers and
   hot-wire trait (§4G); Norway Nofence set needs a browser download (site 403s scripts). 4. Demo.

## Cow model 2 (built today, #57)
`sim/opsim/cattle/`: individual bodies, herd life, weather, fence memory, classes (dry, pairs with uncollared calves,
yearlings, #60, #61). Scores in docs/sim/cow-model.md §9:
- Behaviour A: 20/20 for dry cows, 1 seed (tuned on that seed).
- Fence B: 4/6. Misses: warnings on a fixed fence double over a week (should fall); cows differ less than in studies.
- Classes C/D: not scored (`python -m opsim.cattle.calibrate --classes --fence-classes --skip-behaviour`). One-day trial
  says cows with calves walk more than dry cows; the target says less.

## Demo plan (owner #59: one fully public editable ranch first, log visitor IPs; per-visitor ranches if strangers come)
1. Finish the cows (above). 2. Public mode: editing without login, rate limits, visitor IP log (keep 30 days: Claude's
proposal, not decided). 3. App: move fences, move groups of cows, see what each cow does. 4. VPS: owner runs `vps-sudo`,
picks a web address, OKs going public. 5. TWA. 6. Game side: owner's ideas.

## Open findings
- Hardware reference stored for later (PR #5 merged): `docs/research/ref/` competitor collars + owner's Monil photo. Flag:
  pulse target ~0.7 J (AGENTS.md) vs firmware cattle ceiling 450 mJ, unresolved.
- Radio loss 5.8 % with 100 collars, mostly collisions (soak, docs/design/engine.md).
- GPS error near the line raises false escape/outside alerts.
- Repo audit R2 (stateless tokens, OP_SECRET may be empty), R4-R10: docs/audits/repo-audit-2026-11-27.md. R1, R3 fixed.

## Running on the laptop
Local ranch (`tools/local-ranch.sh status`, :8800) still on the old cows until restarted; old `runs/live` + `opsim.ui`
(:8787). A reboot stops both. Docker port publishing broken until reboot: use `--network host`.

## Facts a cold session would otherwise re-derive
- Decision statuses: CHOSEN/LEANING (owner), PROPOSED (Claude), OPEN, PARKED; every row has a Why.
- Foreground `sleep` is blocked in Claude Code. `pkill -f` with a pattern from the same command line kills the shell.
- A 40-cow sim week takes ~10 min on the laptop (cow model 2 is ~3x slower than model 1).
- tools/soak.py runs a whole ranch and judges alerts against sim truth.

## Do not re-raise
Lambs; collar mass; species over the air; Heltec as the owner's pick; enclosure/collar layout; regulations; the
collaborator; where the server runs; anything past Scale 3. Sim cows are trained and don't bolt or trot. Calves never
get collars.
