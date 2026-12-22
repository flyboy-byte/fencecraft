# Gemini: direction, collar gaps and open-work audit, 2026-12-22

**Verdict:** Software breadth is strong, but before hardware hits cattle there are concrete gaps in `gnss_mode 2` (too-tight rest margin and no stuck-accelerometer fallback), collar BOM/integration completeness (missing pulse stage, electrodes, power safety hardware), silent NV-save failure on events, and base failure-table coverage.

**Commit:** `6f258d8` · **Reviewer:** Gemini (Antigravity) · **Time spent:** ~15 min

## Coverage
| Area | Covered? | How (ran / read / skimmed) |
|---|---|---|
| `gnss_mode 2` (OW-1) | yes | read `firmware/common/src/collar.cpp`, `include/op/limits.hpp`, grep `tests/test_collar.cpp` |
| Event durability / flash (OW-7) | partly | read/grep `save_events` and `nv_save` call sites in `firmware/common/src/collar.cpp` |
| Base failure table (OW-2) | partly | read `base/docs/base-options.md`, `firmware/base_esp32/src/{main,uplink}.cpp`, `firmware/base_host/src/main.cpp` |
| Collar BOM & integration (OW-4, OW-11) | yes | read `hardware/collar/README.md`, `hardware/collar/bom.py`, `hardware/stimulus/docs/cost-v1-2026-12-11.md`, `docs/system-integration.md` |
| Audio cue loudness & pitch (OW-8) | yes (research) | web search |
| Neck accelerometer datasets (OW-9) | yes (research) | web search |
| FCC import & test-lab rules (OW-12) | yes (research) | web search |
| ESP32 + T096 January power (OW-10) | yes (model) | arithmetic from `base/docs/remote-base-solar-recovery.md` NASA POWER inputs |
| `NV_PULSES` / `NV_FC` durability | yes (spot-check) | read `firmware/common/src/collar.cpp:400-475` — confirmed clean (NV-before-FIRE checked; `fc_` check safe) |
| Security (OW-3) | no | skipped (private disclosure only per `SECURITY.md`) |

## Findings (most severe first)

### F1. `gnss_mode 2` allows resting 1 zone width from the fence
- **Severity:** RISK
- **Evidence:** READ + INFERRED
- **Where:** `firmware/common/src/collar.cpp:233-236`, `firmware/common/include/op/limits.hpp:67-69`
- **What's wrong:** `Collar::still()` returns `true` whenever `fe_.margin_m > fence_.zone_width_m()` (e.g., 10.1 m from the line), sleeping GPS for up to `STILL_FIX_MS = 120000` (2 min). Starting from `activity_ = 0.0`, it takes 4 consecutive moving seconds for `activity_` to pass `STILL_ACTIVITY = 0.10` (`1 - (29/30)^4 = 0.129`), or `STILL_WAKE_S = 6` s to force `1.0`. At a 3 m/s trot, a cow moves 12 m in 4 s (18 m in 6 s) — past the line before GPS powers on.
- **How to see it:** Read `still()` and `track_activity()` in `collar.cpp`; compare against `gnss_mode 1`'s `2.0f * zone` continuous band (`collar.cpp:192`).
- **Smallest fix (proposal):** Require `fe_.margin_m > 2.0f * fence_.zone_width_m()` (or higher) in `still()`, and add a unit test in `test_collar.cpp` for a trotting wake near the margin.
- **Assumptions:** 10 m zone width, 3 m/s trot (already cited in `collar.cpp:209`).

### F2. `gnss_mode 2` has no stuck-accelerometer check
- **Severity:** BUG (design gap; documented as a TODO before cattle wear it)
- **Evidence:** READ
- **Where:** `firmware/common/src/collar.cpp:220-266`, `firmware/common/include/op/collar.hpp:34-36`
- **What's wrong:** If `hal_->imu_moved()` stays `false` (dead sensor, loose I2C wire), `still()` stays `true` indefinitely whenever `fe_.margin_m > zone_width_m()`, locking GPS to 2-minute intervals even when a fresh GPS fix shows real displacement or `f.speed_mps > MOVING_SPEED_MPS`.
- **How to see it:** Inspect `handle_gnss()` (`collar.cpp:238-266`); nothing compares fix displacement/speed against `imu_moved()` or `last_motion_ms_`.
- **Smallest fix (proposal):** In `handle_gnss()`, if consecutive fixes show displacement above noise (or `speed_mps > 0.5 m/s` on a good fix) while `imu_moved()` stayed `false` for that interval, queue a fault event and fall back to `gnss_mode 1` until motion resumes.
- **Assumptions:** None.

### F3. `Collar::save_events()` ignores `nv_save()` failure
- **Severity:** BUG / RISK
- **Evidence:** READ
- **Where:** `firmware/common/src/collar.cpp:178-179` (contrast with `457` and `691`)
- **What's wrong:** `save_events()` discards the return value of `hal_->nv_save(NV_EVENTS, ...)`, so a flash write failure silently loses durability for queued alerts (e.g., escapes, faults). Elsewhere (`NV_FC`, `NV_BASE_FC`), failures are checked explicitly.
- **How to see it:** Read `collar.cpp:178-179`.
- **Smallest fix (proposal):** Return `bool` from `save_events()` and retry / avoid advancing/dropping the queue on failure, consistent with `NV_FC`. Also tracks OW-7 (append-only event log instead of rewriting the whole `evq_` struct).
- **Assumptions:** None.

### F4. Collar BOM and integration docs omit hardware required for a real cow
- **Severity:** RISK (planning / cost accuracy)
- **Evidence:** READ
- **Where:** `hardware/collar/bom.py:43-77`, `hardware/stimulus/docs/cost-v1-2026-12-11.md:25-42`, `docs/system-integration.md:24-38`
- **What's wrong:** `bom.py` still models v0 ($99 finished @100, 683 g, no pulse stage). `cost-v1-2026-12-11.md` adds $3.35 @100 for LCSC parts only — excluding **T2** (likely the single costliest and heaviest part), PCB fabrication, assembly/hand-soldering, and HV potting/insulation. Also missing from `bom.py` and `system-integration.md`: (1) **electrode bars, HV feedthroughs, strain relief, and wet sealing**, (2) **physical on/off switch / remote shutoff**, (3) **cell-temperature charging cutoff below 0 °C** (MCU temp is not cell temp), (4) **backup battery protection IC**, and (5) **solar input current sensing** (flagged in `PLAN.md` from sidewinderzz).
- **How to see it:** Compare `bom.py` lines 43–77 against `cost-v1-2026-12-11.md` and `PLAN.md` ("Collar power").
- **Smallest fix (proposal):** Create a single rolled-up first-100 cost table (quoted vs guessed) that includes v1 LCSC parts, PCB, assembly, T2 placeholder, and electrode hardware (OW-11), and add the missing interfaces to `docs/system-integration.md`.
- **Assumptions:** None.

### F5. Base failure table misses key failure modes and `base_host`
- **Severity:** RISK
- **Evidence:** READ + INFERRED
- **Where:** `base/docs/base-options.md:53-64`, `firmware/base_esp32/src/main.cpp:226-245`, `firmware/base_esp32/src/uplink.cpp:36`, `firmware/base_host/src/main.cpp:326-441`
- **What's wrong:** Both ESP32 and Zephyr bases confirmed to have watchdogs (`esp_task_wdt_add`, `task_wdt_add`), 5 min stuck-request limit (`kStuckRequestMs`), and `ContactWatch` modem reset / 6 h restart. However: (1) on ESP32, `esp_task_wdt_reset()` is called unconditionally in the main loop (stuck-request recovery lives inside the HTTPS task); (2) `base_host` (Zephyr) has no column in the table and still lacks HTTPS; (3) the table omits **flash/SD outbox full or corrupted**, **LTE SIM data cap / carrier throttling**, and **clock loss after reboot with no internet**.
- **How to see it:** Compare `base-options.md:53-64` against `firmware/base_esp32/src/main.cpp:226-245` and `firmware/base_host/src/main.cpp`.
- **Smallest fix (proposal):** Add a `base_host` column (marking HTTPS missing) and rows for outbox full, SIM cap/throttle, and reboot clock loss.
- **Assumptions:** None.

### F6. Replacing the Wio RP-SMA whip with a U.FL flex antenna triggers FCC check
- **Severity:** RISK (before commercial sales)
- **Evidence:** UNCHECKED (regulatory; general web search)
- **Where:** `hardware/collar/bom.py:49-50`, `docs/business/business-and-regulation-scope.md` §1 (OW-12)
- **What's wrong:** `bom.py` plans to replace the included RP-SMA whip with a U.FL 915 MHz flexible antenna. Under FCC Part 15 modular rules, changing the antenna type from the module's grant can require permissive changes or Part 15B re-testing. Separately, the FCC's reciprocity/"Bad Lab" overhaul sets a **December 1, 2028** cutoff for test reports from non-reciprocal foreign labs (e.g., mainland China) on new authorizations, and closes the modular loophole for Covered List entities.
- **How to see it:** Check the exact FCC ID grant for the Seeed Wio Tracker L1 and Heltec T096 modules once in hand; confirm antenna constraints and supplier status.
- **Smallest fix (proposal):** Keep OW-12 open until the exact FCC IDs and antenna gain/type limits are checked on the FCC OET database, and plan any future pre-scan/certification at an FCC-recognized US or reciprocal-economy lab.
- **Assumptions:** General FCC rules verified via web search; specific module FCC IDs not yet checked.

## Ideas beyond the brief (optional)
- **OW-8 (audio cue target, web research, `UNCHECKED` on hardware):** Cattle hearing spans ~23 Hz–35 kHz, peaking around **7–8 kHz** (strong 1–8 kHz). Commercial virtual-fence collars (Vence, Nofence, Halter) typically use **2.7–4 kHz** tones at **75–84 dB at ~1 m** (~95–104 dB at 10 cm by inverse-square law). Wind noise is mostly ≤ 500 Hz, so 3–4 kHz cuts through well, but collar twist/orientation under the neck drops ear-level volume. Next: pick 2–3 piezo/transducer parts rated ≥ 95 dB @ 10 cm around 3–4 kHz and test outdoors.
- **OW-9 (neck accelerometer, web research, `UNCHECKED` on our collar):** Literature reports **95–99%** accuracy for lying vs standing (static gravity tilt), **85–99%** for grazing, and **80–92%** for ruminating at 10–12 Hz. Open dataset to evaluate: **Zenodo `10.5281/zenodo.4064802`** (University of Edinburgh / Hamilton et al., neck-mounted tri-axial accelerometer on cattle).
- **OW-10 (ESP32 + T096 + LTE January power, `INFERRED` / `UNCHECKED`):** Using the NASA POWER figures already in `base/docs/remote-base-solar-recovery.md` (Amarillo Dec–Feb mean 3.30 PSH/day, worst 3-day window 2.20 PSH total, 65% net factor, 80% usable battery):
  - Estimated continuous box load (unmeasured): ESP32-S3 active ~0.3–0.4 W + T096 continuous LoRa RX ~0.03–0.05 W + SIM7670G Cat-1 idle/burst ~0.1–0.25 W + buck losses (~85%) ≈ **0.6–1.0 W** (**14.4–24 Wh/day**), vs 5–8 W (120–192 Wh/day) for a Pi + LTE router.
  - At **1.0 W (24 Wh/day)**: a **20 W panel** yields `42.9 Wh/day` mean (1.8× load) and hits a **43.4 Wh deficit** over the worst 3-day window; a **100 Wh nominal LiFePO₄ battery** (80 Wh usable) clears that with ~36 Wh margin. A **30 W panel** yields `64.4 Wh/day` mean (cuts recovery time roughly in half). Measure real box current on the LILYGO + T096 bench setup before ordering solar parts.

## Triage (filled in by the owner or his agent)
| Finding | Status | Where it went / why |
|---|---|---|
| F1 | taken | true, and a reason not to switch mode 2 on. Job OW-19 |
| F2 | taken | known gap, now a job: OW-19 |
| F3 | taken | the queue stays in RAM and the next event saves it again, so it is lost only if power goes first. Part of OW-7 |
| F4 | taken | cost: OW-11 (#199). Missing parts: PLAN "Collar power" and the T2 / electrode items |
| F5 | open | the three missing rows and a Pi-free-base column: what is left of OW-2 |
| F6 | open | needs the FCC IDs off the boards in hand: what is left of OW-12 |
