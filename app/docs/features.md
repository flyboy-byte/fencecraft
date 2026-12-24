# Features: target and where each stands (gaps rechecked 2026-12-23)

The owner wants the full feature set commercial vendors offer, not just fencing (2026-11-26). Cattle first, sheep later
(#73). Vendor names show where a feature is seen. This page says what exists; **what's next is only in
[ROADMAP.md](../../ROADMAP.md) (then PLAN §3)** (#79).

✅ built, tested in software (sim and demo only, never on hardware) · 🚧 partial · ❌ not built
**[collar]** runs on the collar, **[server]** in the app and engine.

## 1. Fencing and movement control
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Draw, edit, move fences on an aerial map from a phone (all vendors) | Fence editor, USGS aerial photos, delivery shown per collar, earlier fences can be reused | |
| ✅ | Keep-out zones | Up to 8, checked before sending | |
| ✅ | Paddock size: acres and fence length | Live while drawing; on the fence card and move preview (live 2026-11-30) | |
| ✅ | Water, gates and other marks on the map | Warns when a fence leaves out all marked water; the sim marks its troughs (live 2026-11-30) | |
| ✅ | Switch a fence on later | One scheduled fence; the collar switches on its own clock | |
| 🚧 | Boundary zone sized from measured GPS error **[collar]** | Zone width is set per fence (5-50 m); no GPS measurements yet | |
| 🚧 | Audio, then pulse; vibration prompts (Halter) **[collar]** | Audio and pulse logic in firmware; no pulse hardware; no vibration | |
| ✅ | Escape state, re-enables when back inside **[collar]** | | |
| ✅ | Training mode, sound only | A setting from the app; a guided training week (settle, sound then full cues) with per-cow warning and pulse counts | |
| ✅ | Warning sound length, pulse level, report and GPS intervals from the app | Admin login on the demo | |
| 🚧 | **Walk the herd** to a new paddock on a schedule (Halter) | **Move herd** (#87, #89): draw the new paddock, the fence opens, then closes behind each cow (or a guided move closes in behind the herd). A start time; chains of moves come from a rotation plan (row below). Nobody is cued along. Tried only on simulated cows | A6 |
| ✅ | Groups: sick, weaning, breeding (Halter) | A group gets its own fence (`groups.py`, `/api/groups`); moves leave grouped cows out; put a group in a paddock from a tap list | A7 |
| ✅ | Replace a dead collar with a spare | Her name, tag, notes, group, fence, off-fence state and training place move to the spare; earlier collars stay linked (`swap.py`, 2026-12-04/05) | |

## 2. Location and movement history
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Live position of every animal, map and list | | |
| ✅ | Track per animal | Up to 31 days; breaks at GPS gaps instead of drawing a straight walk | |
| ✅ | Where and when each animal was pulsed (#86) | Tap a cow: every pulse with its time, spot on the map and the fence in force then | |
| ✅ | History playback (#86) | The herd over the last 6 h to 31 days with pulses and fence changes; dots glide between reports | |
| 🚧 | Distance per day | Point to point between reports, so it reads low; across a gap nothing is counted, and a day with no covered stretch says so | |
| ❌ | Time resting, grazing, walking **[collar IMU + GPS]** | The protocol has an ACTIVITY message; nothing sends it | OW-32 (from positions) |
| ✅ | Lost or stationary too long | "Not heard", and "Hasn't moved" (still 8 h while the herd moved) | |
| 🚧 | Collar off or strap broken | Works in the simulator (30 min without motion); off on the boards until measured on a real cow | OW-9 |

## 3. Grazing management
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Heat map of where the herd has grazed | Last 24 h | |
| ✅ | Time per paddock, days since grazed, rest tracking | Paddocks with rest days, ready/resting (`paddocks.py`) | |
| ✅ | Grazing planner: layouts drafted from the pasture, water and real fences | Strips, lanes and wedges, compared; saves as ordinary paddocks ([ranch-planner](../../server/docs/ranch-planner.md)) | OW-5 |
| ✅ | Rotation planning and schedules | A chain of paddocks and days (`rotation.py`), checked before it starts (lanes, water, the walk to step 1); lanes drawn from the plan; strips within a paddock (`strips.py`) | with A6 |
| ✅ | Guided move: the fence closes in behind the herd (#100) | v6, trend-based; map draws cow trends and the back line ([guided-move](../../sim/docs/guided-move.md)) | |
| ✅ | Off fence / Back on per cow (#106) | Firmware FENCE_OFF message; she gets no cues and no move alerts | |
| ✅ | Has she learned the fence? | Per cow, from warnings and pulses (`learning.py`) | |
| ❌ | Pasture and biomass estimates (Halter, Vence) | Later; may need satellite or drone imagery | |
| 🚧 | Grazing records for NRCS / EQIP plans | Grazing record CSV (each paddock's fence stretches, animals reporting, warnings, pulses, water), per ranch or paddock; no agency format | E3 |

## 4. Animal welfare and health
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Warnings and pulses per animal, with caps **[collar]** | Counted on the collar and shown in the app | |
| 🚧 | Welfare alerts: repeated pulses, stuck at a line, separated from herd | "Many pulses today", "escaped" and "hasn't moved" only | OW-31 |
| ❌ | Activity and rumination alerts (Halter, Monil) | | #62 |
| ❌ | Heat and calving alerts (Halter heat; Monil calving) | Targets written (cow-model §4F) | #62 |
| 🚧 | Heat stress | Collar over-temperature alert; no body temperature | |
| ❌ | Time since last water visit (Vence) | Water can be marked; visits are not worked out | OW-30 |

## 5. Device and system health
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Battery and solar per collar **[collar]** | Simulated values | |
| ✅ | GPS quality, last heard, signal strength | | |
| ✅ | Alerts, with phone push (web push, or ntfy) | Urgent first, bundled when many, each alert shows whether it reached phones; escapes checked against the fence (at the line vs outside). Push is not turned on for the demo | |
| 🚧 | Network health | Base and radio offline alerts; no repeater | C6 |
| 🚧 | Firmware version and remote updates | The collar reports its build at boot, shown on her page; no remote update | C1, C7 |
| 🚧 | Records kept on the collar when out of range **[collar]** | Events queue (64) and resend; no full log or bulk pull | |

## 6. App and platform
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Self-hostable server | Docker Compose (laptop) and native VPS install (live) | |
| ✅ | Open API and export (CSV, GeoJSON) | | |
| ✅ | Public demo with explainer and feedback form | demo.fencecraft.flyboybyte.com; view only since 2026-11-30 | |
| ✅ | **Sandbox: your own ranch per browser** (#64-#67, #82) | Live at `/mine`: presets, full app, speed, fast-forward, all settings; 4 run at once, others queue; fault drills ("Break something"), the collar inspector and the simulator on the map; not load tested | A10 |
| 🚧 | Herd movement view (what the modelled cows are doing) | Sandbox only; the map still shows collar reports | |
| ✅ | Separate logins: owner, hand, viewer | Made and removed by the owner on a private ranch ([first-ranch.md](../../docs/first-ranch.md#give-someone-their-own-login)); no email | |
| ❌ | Several real ranches in one account | One server, one ranch | |
| ✅ | Works with poor signal | Opens offline with the last herd seen and its age; the map pictures need a signal the first time | |
| ✅ | Setting up a new ranch | A checklist worked out from what the ranch reports; `op-base-agent --check`; [first-ranch.md](../../docs/first-ranch.md) | |
| 🚧 | Android app (TWA) | Web app installs; Android association prepared; no package or signing | A8 |
| ❌ | Sheep and cattle in one account (Nofence, Monil) | Sheep later (#73) | |
