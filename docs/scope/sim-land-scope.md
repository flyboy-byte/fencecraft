# Land past the field: cows can walk where a visitor draws (scope, 2026-11-30)

**Problem (owner, on his own sandbox: "thats wrong and needs a fix"):** the simulated land is the 600 x 400 m field with a
real outer fence. The map shows open land everywhere, so a paddock or lane drawn past the field ends at an invisible
fence. His move to "dif2" (drawn north of the field, lane 60 m wide) could never finish: the lane reached 8 m before
the edge, and 0.3 % of dif2 was on simulated land.

**Fix, started on branch `sim-land-margin` (not merged, not deployed):**
- `Pasture.margin` (m): land beyond the field on every side; walls, grass grid, patch search and calves use the land's
  bounds (`x_min..x_max`). Default 0, so fitting and scoring runs (real pastures with real fences) are unchanged.
- The demo and all sandbox presets: `margin = 2000`. The field's grass and feed patches are identical with or without it.
- A run saved without a margin carries on (`Pasture.fit_grass`). Settings: 151 (was 150); `ALL-KNOBS.toml` regenerated.
- Tests: `tests/test_land.py` (4) with `test_ranchfile`, `test_fake_owner`, `test_world`: 25 passed on the branch (2026-11-30). Still to run:
  `pytest tests/test_land.py tests/test_ranchfile.py tests/test_world.py tests/test_sandbox_runner.py` first.

**Still to do:**
1. Finish the tests above, then the full suite.
2. App: draw the land's edge on the map in a sandbox, and warn when a paddock or lane goes past it (the engine needs the
   bounds: the sim can send them with its troughs, like `marks/seed`).
3. Deploy: changes the sim, so the live sim restarts. Rehearse first, the fast way (tools/README.md).
4. Then the owner's ranch: his dif2 move works once the land reaches it (or redraw).
