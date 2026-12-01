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
  inside it. The model still has no explicit gate/lane-finding or owner-driving behaviour. Removing the wall makes
  the move physically possible; it does not establish prompt or guaranteed herd arrival. This is the existing C7 gap
  in `docs/sim/gap.md`, not a reason to teleport cows or silently change the destination.

Deployment status and the running release are recorded in PLAN.md §2 and HANDOFF.md.
