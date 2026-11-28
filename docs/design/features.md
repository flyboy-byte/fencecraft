# Features: target and where each stands (status checked 2026-11-28)

The owner wants the full feature set commercial vendors offer, not just fencing (2026-11-26). Cattle first, sheep later
(#73). Vendor names show where a feature is seen. This page says what exists; **what's next is only in
[PLAN.md](../../PLAN.md) §7** (#79).

✅ built, tested in software (sim and demo only, never on hardware) · 🚧 partial · ❌ not built
**[collar]** runs on the collar, **[server]** in the app and engine.

## 1. Fencing and movement control
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Draw, edit, move fences on an aerial map from a phone (all vendors) | Fence editor, USGS aerial photos, delivery shown per collar, earlier fences can be reused | |
| ✅ | Keep-out zones | Up to 8, checked before sending | |
| ✅ | Switch a fence on later | One scheduled fence; the collar switches on its own clock | |
| 🚧 | Boundary zone sized from measured GPS error **[collar]** | Zone width is set per fence (5-50 m); no GPS measurements yet | |
| 🚧 | Audio, then pulse; vibration prompts (Halter) **[collar]** | Audio and pulse logic in firmware; no pulse hardware; no vibration | |
| ✅ | Escape state, re-enables when back inside **[collar]** | | |
| ✅ | Training mode, sound only | A setting from the app | |
| ✅ | Warning sound length, pulse level, report and GPS intervals from the app | Admin login on the demo | |
| ❌ | **Walk the herd** to a new paddock on a schedule (Halter) | First missing feature (#75); design not written | A6 |
| ❌ | Groups: sick, weaning, breeding (Halter) | One herd: every collar gets every fence | A7 |

## 2. Location and movement history
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Live position of every animal, map and list | | |
| ✅ | Track per animal | | |
| 🚧 | Distance per day | Point to point between reports, so it reads low | |
| ❌ | Time resting, grazing, walking **[collar IMU + GPS]** | The protocol has an ACTIVITY message; nothing sends it | A4 (from positions), #54 |
| 🚧 | Lost or stationary too long | "Not heard" alerts only | |
| ❌ | Collar off or strap broken | The app has the alert; the firmware never raises it | C5 |

## 3. Grazing management
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Heat map of where the herd has grazed | Last 24 h | |
| ❌ | Time per paddock, days since grazed, rest tracking | No paddocks | |
| ❌ | Rotation planning and schedules | | with A6 |
| ❌ | Pasture and biomass estimates (Halter, Vence) | Later; may need satellite or drone imagery | |
| 🚧 | Grazing records for NRCS / EQIP plans | CSV and GeoJSON export; no report format | E3 |

## 4. Animal welfare and health
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Warnings and pulses per animal, with caps **[collar]** | Counted on the collar and shown in the app | |
| 🚧 | Welfare alerts: repeated pulses, stuck at a line, separated from herd | "Many pulses today" and "escaped" only | A2 |
| ❌ | Activity and rumination alerts (Halter, Monil) | | #62 |
| ❌ | Heat and calving alerts (Halter heat; Monil calving) | Targets written (cow-model §4F) | #62 |
| 🚧 | Heat stress | Collar over-temperature alert; no body temperature | |
| ❌ | Time since last water visit (Vence) | Water can't be marked on the map | |

## 5. Device and system health
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Battery and solar per collar **[collar]** | Simulated values | |
| ✅ | GPS quality, last heard, signal strength | | |
| ✅ | Alerts, with phone push through ntfy | Push is not turned on for the demo | |
| 🚧 | Network health | Base and radio offline alerts; no repeater | C6 |
| ❌ | Firmware version and remote updates | | C1, C7 |
| 🚧 | Records kept on the collar when out of range **[collar]** | Events queue (64) and resend; no full log or bulk pull | |

## 6. App and platform
| | Feature | Where it stands | Plan |
|---|---|---|---|
| ✅ | Self-hostable server | Docker Compose (laptop) and native VPS install (live) | |
| ✅ | Open API and export (CSV, GeoJSON) | | |
| ✅ | Public demo with explainer and feedback form | ranch.flyboybyte.com | |
| ❌ | **Sandbox: your own ranch per browser** (#64-#68) | Scoped ([sandbox-scope](../scope/sandbox-scope.md)) | A10 |
| ❌ | Multiple users and roles; accounts and several real ranches | One admin password | after the sandbox |
| 🚧 | Works with poor signal | The app opens offline; herd data is not cached | |
| ❌ | Android app (TWA) | | A8 |
| ❌ | Sheep and cattle in one account (Nofence, Monil) | Sheep later (#73) | |
