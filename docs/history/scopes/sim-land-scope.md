# Land past the field: cows can walk where a visitor draws (as built, 2026-11-30)

**Problem (owner):** the ranch map let a visitor draw past the simulated field, but cows could not cross the invisible
physical perimeter. The owner's running move to `dif2` reached that limit: almost all the destination was beyond it.
Confirmed on the VPS at release `a16e034`: the move was waiting for 27 cows; the cows were south of the 400 m edge.

## Fix on sim-land-margin

- `Pasture.margin` adds grazable land around the starting field. Movement, patch search and calves share the same
  bounds. Default 0 preserves the original enclosure for fitting/scoring; field grass and quality patches stay unchanged.
- Demo and New Mexico preset: 2 km margin. Big-rangeland and CPER presets: 1.5 km to stay within 250,000 grass cells.
  The hosted settings limit now counts the margin, and a session validates the complete scenario before allocating it.
- Saved grass is aligned onto the same ground when the land grows or shrinks. Existing sandbox positions, paddocks
  and running moves survive an upgrade without reset.
- The simulator publishes its actual land polygon alongside seeded water. The perimeter refreshes on each start;
  deleted water marks stay deleted. The polygon lives in the existing ranch meta table; no schema migration.
- `/api/state.land` supplies a brown dashed map outline. **Land boundary** fits the map to it; Fence explains it.
  Paddock/fence validation and move preparation refuse shapes or lanes beyond the perimeter, even with warning
  acceptance. The check is conditional on simulator land metadata; ranches without it keep the existing behaviour.
- The app shell cache is bumped so returning/offline clients take the new controls.

## Validation and limits

- Existing land/ranch-file/marks/sandbox-runner selection: 35 passed before the final UI/resource edits.
- New land/upgrade selection plus phone checks: 8 passed; one phone test initially failed because it seeded before
  ranch creation/reload finished. The test now waits for the ranch. Its final end-to-end database rerun was not done.
- Final Docker-free selection: 17 passed; simulator/engine compile checks and JavaScript syntax checks passed.
- Docker-free Chromium check: actual app map modules with fixture API responses, 390 x 850 viewport; outline, boundary
  control and Fence explanation passed with no JavaScript errors. Screenshots inspected in `runs/land-fix-2026-11-30/`.
- Firmware: 40 tests, no failed checks. Full Python run interrupted at the owner's request to skip Docker: 36 passed
  before interruption. No claim of a completed full-suite run.
- The saved owner-ranch simulator state was exercised locally on the enlarged land; the entire `dif2` destination is
  inside it. In the 24-hour continuation, one cow was north of the former border at an hourly observation; no cows
  were deep inside the destination at those observations, and there were no safety violations. Arrival is not a
  condition of this repair: owner #97 explicitly requires cows to choose their own movement. No destination
  attraction, herding command, teleport or artificial lane-following was added.

Deployed release `1bce301` at 2026-12-01 03:42 UTC (2026-11-30 MST). Four services active, 30 live collars on fence v5.
Live API boundary validation passed (inside allowed, outside refused even with warning acceptance); disposable test
ranch deleted. Existing owner sandbox/move preserved and verified after waking: expanded `sim_land` present, `dif2` still running with opened fence 2; worker memory about 62 MB. Database and state backups stay on the VPS under
`/var/backups/open-pasture/pre-land-20261201T033933Z.dump` and `pre-land-state-20261201T033933Z.tar.gz`;
retained code `~/open-pasture-a16e034-pre-land-20261201T033933Z`. Delete backups containing visitor data by 2026-12-31.
Rollback to a smaller land needs the saved pre-land state if cows have moved beyond it.
