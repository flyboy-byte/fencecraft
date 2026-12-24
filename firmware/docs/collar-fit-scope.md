# Collar fit, loss and strap-off detection (scoping, 2026-11-27)

Status: **PROPOSED** (Claude). Research and gap list only. Tags: **DOC** = vendor/paper/patent text, **REP** = second-hand, **INF** = Claude's reasoning,
**CODE** = read from this repo today. Several sources were read as search excerpts only; the row says so when it matters.

## Simulator trial (2026-12-24, PROPOSED Codex, OW-22)

The simulated collar watches the motion sensor. After 30 minutes without a movement it queues
`EV_COLLAR_OFF` once, with the quiet duration in minutes in the value byte. Movement rearms
the detector. Boot starts a fresh observation window. This is an inspection request. An immobile
animal or stuck sensor can look the same, and a dropped collar that moves can evade it.
The existing event queue retries delivery. Radio outages can delay the alert. Acknowledging the
alert is a manual step and does not establish that the animal is fenced.

The threshold is an initial simulation assumption. The model gives a lying animal a 2% chance of
movement each one-second step before other effects (`sim/opsim/cattle/herd.py`, `_senses`).
Real neck motion and sensor failures need measuring before enabling this on hardware.
Both board builds leave `watch_for_drop` off. The drill only changes sensor inputs, never emits the event.
Cue rules are unchanged.

**RAN** `pytest -s tests/test_herd_move_sim.py -k dropped_collar` with the rebuilt host library.
The sandbox reported one alert at the 31-minute sync after a drop at startup. The other five cows
spent 2,046 cow-seconds lying down in the 70-minute run. None generated a collar-off alert.
The test stops at the ranch API. It does not test a notification on a phone.

**INFERRED (Claude, 2026-12-24)** Longer simulated runs can't say how often this cries wolf. At the model's 2 % a second, a lying cow is still for 30 minutes by chance about once in 10^16 tries, so three quiet
days prove only the formula. The number that matters is how long a real cow's neck stays still, from a real accelerometer (OW-9 has a data set to open). Until then both boards stay off.

## 1. What the boards have now
- **DOC (repo):** `hardware-architecture.md` requires a breakaway link in the strap and recommends one pod on top with chain electrodes hanging under the neck; `SPEC.md` says to do daily skin and fit checks early on, with wool on sheep.
- There is no fit model: no neck size range per species, no strap sizing, no sensor that tells the collar whether it is on, loose or rotated.

## 2. What the outside evidence says about fit and loss
- **Fit decides whether the animal feels the pulse.** Nofence's manual: a loose collar bangs the neck and an animal can get a foot through it; a tight one chafes. On small animals the neck can be too small for the strap, so the chains hang too low and the animal may not feel the pulse; the electrodes must touch the neck (DOC, Nofence manual). Dog-collar makers say the same: loose gives inconsistent stimulation, tight causes pressure sores, and pressure is the main cause (Garmin, PetSafe manuals; DOC, dogs).
- **Loss rates are poorly measured.**
  - A University of Arizona extension table lists eShepherd version 1 silicone straps with a **15% failure rate after 6 months** (DOC, extension factsheet AZ2175; excerpt).
  - In an Alberta Nofence trial **4 cattle lost their collars** and they were recovered; 14 collars had network failures that cleared on reset. The total number of collars was not in the abstract, so no rate (DOC, Harland et al. 2025).
  - A Frontiers 2025 paper cites a 2024 report that improper placement compromised the shock and that in one case **30% of collars detached on day 1** (REP; cited in an ear-tag durability paper, original not read).
  - Arizona's collar-management factsheet keeps a "dropped" virtual herd for non-moving collars with working batteries and says the rate varies with terrain, vegetation, the animal's physiological state and the maker, and is likely higher in shrub or short-tree country (DOC). In other words, vendors rely on the rancher noticing.
- **All four US systems have a breakaway point,** and its force differs by vendor (Arizona). A breakaway is a loss path by design.
- **Size limits.** NDSU extension does not recommend collars on calves under about 500 lb; Nofence says calves, lambs and kids must be big enough first. We have no lamb or kid weight cut-off, and no neck-circumference range for sheep or cattle breeds (not found).
- **Weight.** Collars weigh about 0.7 kg for sheep and 1.4 kg for cattle (Nofence, press); 0.71 kg for Monil and 0.51 kg for Nofence in a 2025 sheep trial. Heavier collars load the strap and may drop sooner, but no source tests that.

## 3. Ways to detect "off", "loose" or "rotated" (what exists)
| Method | Evidence | Fit to this repo | Gaps |
|---|---|---|---|
| Accelerometer orientation or motion: collar unmoving and tilted | A tag-detachment patent application (US20210144965) detects a change in orientation over a set period from a 3-axis sensor (DOC, excerpt). Pet-collar patents also send an alert if the collar falls off | The Wio kit's IMU is unconfirmed (hardware-options.md); sim already has a motion-quiet input (MOTION_QUIET_MS) | Cattle and sheep lie still for hours; a dropped collar and a lying animal look alike for a while (INF). Orientation alone changes with how the collar sits (Frontiers 2023 cattle study found models worked despite varied attachment) |
| Temperature pair on the band (skin side vs outside) | US12302864 describes thresholding two temperature readings to say whether the collar is on the animal, optionally with acoustic pulse/respiration sensors (DOC, excerpt) | Adds parts and a skin-side sensor; no sensor on the planned board | Wool insulation, sun on a dark collar, cold nights; not tested in this repo |
| Electrode impedance before a pulse | US8020522 measures electrode contact; US6327999 compares peak electrode voltage against an expected value, about one third when contact is good (DOC, excerpts) | Fits the stimulus stage, which already reads V_CAP | Needs a small low-energy probe that is safe on animals; patents' status unchecked |
| GPS only: "same spot, no movement for X hours" | Arizona's herd-sorting suggestion (manual) | Free; already in the data | Slow; can't tell a dropped collar from a dead animal or a bedded one; cannot say "loose" |
| Strap-break switch / conductive loop | Not found for livestock in this pass | Would show a broken strap only | Not found; INF only |

## 4. Failure cases to design for (INF unless marked)
1. **Dropped inside the fence.** The collar keeps reporting a still position inside; no alert; the animal is now unfenced. Neither physical board enables the simulated motion check.
2. **Dropped outside.** The collar sees an outside, stationary position and may log ESCAPED; the alert text would blame the animal, not the strap.
3. **Rotated, with electrodes off the skin and solar panel facing down.** Pulses fire but may not be felt; the animal does not learn; the repo's limits (2 pulses per event, 20 per day) then wear down while nothing is learned. The V_CAP-drop check cannot tell this from good contact (see the pulse-stage scope, gap 4).
4. **Too loose for a small animal** (Nofence's own example). Same as 3.
5. **Too tight or worn skin.** Dog makers call for daily checks; nothing equivalent for sheep under wool; growth and shearing change neck size.
6. **Breakaway pulls free in a fence.** By design; the collar should report it fast because it is probably next to a fence line (INF).

## 5. Unknowns and where to get them
| Unknown | Where |
|---|---|
| Real loss rate per month for Nofence, Gallagher, Halter, Monil | Vendor support; extension offices (Arizona, UC, NDSU); the Alberta authors for denominators |
| Neck circumference and range, sheep breeds and cattle classes in TX/NM, wool on and off | Extension animal science; ranch measurements (cheap) |
| Breakaway force that works (releases in a fence, holds in normal life) | Vendor spec sheets; Arizona says the force differs by vendor; I did not see the values |
| Whether the chosen board's IMU supports a still-and-tilted detector | Wio Tracker L1 documentation; bench test |
| Patent status for the detection methods above | Patent attorney or search of the cited numbers (parked) |

## 6. Suggested order (PROPOSED, nothing started)
1. Add a collar-off requirement to `firmware-spec.md` as an open item with the failure cases above (no design).
2. Measure neck sizes at the first ranch and pick a strap range before the mechanical design.
3. Start with the cheapest signal that already exists, IMU still-and-tilted plus GPS stationary, and check it in the simulator against a "cow lying down" model before any new sensor.
4. Treat electrode-contact checking as part of the stimulus stage decision, not a separate feature.

## Sources
https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/assembling-the-collar · https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/safety-instructions · https://extension.arizona.edu/publication/foundations-virtual-fencing-specifics-collar-deployment-company · https://rangelandsgateway.org/sites/default/files/2026-01/az2175.pdf · https://www.extension.arizona.edu/publication/foundations-virtual-fencing-collar-deployment-basics · https://extension.arizona.edu/publication/foundations-virtual-fencing-strategies-collar-management · https://agris.fao.org/search/en/records/6764499a829d7ef70f489df6 · https://doaj.org/article/2ba3b86698224f2d94d423d5da6df218 · https://www.frontiersin.org/articles/10.3389/fanim.2025.1643958/full · https://www.ndsu.edu/agriculture/sites/default/files/2026-06/as2293_0.pdf · https://mlg2026.eaap.org/wp-content/uploads/2026/07/15_Grove.pdf · https://www.Scotsman.Com/country-and-farming/farming-app-pushes-back-boundaries-with-virtual-fencing-3358347 · https://patents.justia.com/patent/20210144965 · https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/12302864 · https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/8020522 · https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6327999 · https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11771061 · https://www.frontiersin.org/articles/10.3389/fanim.2023.1083272 · https://www.petsafe.com/support/policies-and-terms/alerts-and-safety-information/ · https://www8.garmin.com/manuals/webhelp/pro550plus/EN-GB/GUID-2509A014-320B-4493-9DF3-E052A37AAC04.html
