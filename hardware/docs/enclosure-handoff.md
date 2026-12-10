# Enclosure and electrode ideas: handoff for an outside agent (evolving)

**For an agent with image, CAD or design tools** that was told "read this repo and find where your toolset is needed".
This is the place. Read this page, then only the files it links. Everything you make is a **proposal** to compare,
not a decision. Started 2026-12-10 (owner's idea); kept short on purpose. Update the facts and the log at the bottom as
things change.

## What is being housed (the cattle collar's top unit)
| Part | Size / mass | Source |
|---|---|---|
| Brain: Seeed Wio Tracker L1 (GNSS, LoRa 915 MHz, BLE; antennas on it) | 50.8 × 52.0 mm board | Seeed DXF, `../stimulus/STATE.md` topic 4 |
| Pulse board v1 (rev B) | **68 × 60 mm** (PROPOSED), film caps 24.5 mm tall on its back | `../stimulus/docs/v1-layout-brief.md`, `../stimulus/STATE.md` W1 |
| T2 output transformer (off the board, ~21-24 kV open circuit) | ~45 mm cube, ~100 g potted (INFERRED) | `../stimulus/docs/t2-core-2026-12-10.md` |
| Battery: 18650 cell(s) | 18 × 65 mm each | `../collar/README.md` |
| Strap | 44.45 mm wide (OpenCollar common standard) | `../collar/README.md` |
| Existing concept to beat | 86 × 80 × 40 mm, 243 g top unit (before the pulse board and T2 were sized) | `../collar/cad/top-unit-v0.step` |

## Rules a concept must respect (don't trade these away)
- Electrodes: **Monil style**, a short metal bar on the inner face of each strap side, a little below the module. No chains,
  nothing at the bottom of the neck (owner leaning). Survey of makers: `../../docs/research/collar-electrodes-2026-12-10.md`.
- kV only between T2 and the electrodes, never across the PCB. Electrode anchors a few cm apart, with ribs or grooves
  against surface tracking (INFERRED, `../stimulus/review/v1-engineering-log-2026-12-10.md`).
- Outdoors on cattle: -40 °C to sun-baked, rain, mud, rubbing on fences and feeders; sealed (the CAD uses a 2 mm O-ring face seal).
- Weight sits on top of the neck; a counterweight at the bottom is allowed. Lighter is better (yearlings).
- Antennas need sky view up top and no metal over them; nylon screws near the Wio.
- Cheap to make in small runs (3D print or simple moulds first). Open: side-by-side vs stacked parts (`../stimulus/STATE.md` W4).

## What to make
Up to ten concepts that differ in a real way: layout (stacked / side by side / split pods), shape, size, sealing,
how the strap and electrodes attach, how the battery is changed. For each:
1. A picture (render or sketch), labelled with outer size in mm and inches.
2. A CAD file if you can (STEP preferred; the repo uses SolidCraft, `../collar/cad/`).
3. Five lines: what's different, rough mass, what could fail, how the electrode leads route, what you assumed.

An **engineering ideas** list is welcome too: electrode bar material and mounting, lead path through the strap,
sealing the T2 leads, keeping the 24 kV off the case surface.

Put it all in `../collar/concepts/<tool-or-agent>-<YYYY-MM-DD>/` with a `README.md` index. Don't edit decisions,
PLAN.md or STATE.md: the owner picks.

## Log (one line per pass, newest last)
- 2026-12-10, Claude: page started; no concepts yet.
