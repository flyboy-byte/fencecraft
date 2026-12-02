> **Archived 2026-12-01 (#102).** ROADMAP.md before the rewrite: Scale 0-3 pictures, Order 1/2, the shocker track and chunks C1-C… History only; the live road is [ROADMAP.md](../../ROADMAP.md). Links below are relative to the repo root.

# Roadmap: hardware, later

> **Not what's next:** that is only in [PLAN.md](PLAN.md) §7 (#79). This pictures the hardware path at each scale.
>
> **Direction, 2026-11-27 (owner, #58, #66):** current work is the public demo and its sandbox
> ([PLAN.md](PLAN.md)). The scales below picture the hardware path, which is paused, not cancelled. It is still where
> this is headed: real collars to sell, cattle first (owner, 2026-11-28, #70, #73).
>
> Scales 0-3 only (owner: thinking past that is too big). Scale 0 carries the most steps.
> A picture, not a plan. It doesn't set gates, deadlines or dates. It shows what the whole thing looks like at each
> size, what stays the same, what changes, and roughly what it costs, so every design choice can be checked against
> where it's going. Written by Claude (2026-11-26) from the repo's docs. Owner's framing: build it as cheaply as possible;
> the idea is solid enough to work; the shocker is the hardest part and the biggest commitment.
> Numbers are estimates (INF) unless the linked doc says otherwise. Decisions and their status live in `docs/decisions.md`.

## What stays the same at every size
- **The collar fences on its own.** GPS, fence check, audio, then a capped pulse only if the animal keeps going.
  No network in the loop, ever.
- **Safety lives in hardware and compile-time limits.** The energy ceiling is set by parts; nothing over the air can
  fire a pulse or raise a limit.
- **One codebase per layer**: one collar firmware (collar / repeater / base-radio modes), one backend engine that runs
  on a Pi 4 or a server, one app.
- **Outbound-only ranch links**, so it works on Starlink, LTE or home internet without port forwarding.
- **Buy what exists, build only what doesn't.** Off-the-shelf brain board and repeater; the pulse stage is the one
  custom piece until volume justifies more.

---

## Scale 0: the bench, done in two orders. Most of the work is here
**The owner's plan (decision #49):** code first, because code is cheap and easy. Then the shocker, which decides
whether the whole project goes on. Real-hardware power and accuracy work comes after both.

### Order 1: firmware, simulator harness, GPS and cow testing (no hardware at all)
| Step | What | Shows when it works |
|---|---|---|
| 1.1 | ~~**Firmware core** with host unit tests~~ DONE 2026-11-26/27 (37 tests) | Every safety rule holds in tests |
| 1.2 | ~~**Sim HAL**~~ DONE (libopsim; whole herds, not one scripted cow) | The firmware runs unchanged against simulated GPS, buzzer and pulse board |
| 1.3 | ~~**Cow model** + **GPS model**~~ DONE 2026-11-27: herd rhythm, leaders, trained responses, memory; checked vs studies (docs/sim/cow-model.md). Plus fence experiments and a web page | Learning shows up; invariants hold |
| 1.4 | ~~Radio model + sim base radio; **base agent → engine → ranch app**~~ DONE in software 2026-11-27 (docs/design/engine.md). Not yet left running on the VPS | The backend runs on real frames from the firmware |
| 1.5 | ~~Fake owner + 100 cows; fake owner through the real API~~ DONE 2026-11-27 (10-30 cows through the API; 100 only with the stand-in). Long VPS runs: started with the live demo | Fence delivery, acks and alerts under real airtime |
| 1.6 | **Long run on the VPS**: days to a week, 100 cows | Containment, pulses per cow over time, 0 safety violations, engine load, early mAh/day. Started: 30-cow live demo since 2026-11-27 |
| 1.7 | **Renode**: the real nRF52840 binary on an emulated collar, same scenarios | Chip-level bugs the host build can't show |
Detail: `docs/sim/simulator.md`. Spend: $0 (the VPS is already running).

### Order 2: the shocker, full bore, then the go/no-go
| Step | What | Shows when it works |
|---|---|---|
| 2.1 | **Pulse board design** through the pcb-design flow: requirements, parts, generated schematic, ngspice sim of charge/discharge/turn-off/interlock | A design that passes its own checks before any money |
| 2.2 | **Bench parts in hand**: CDI coil as the transformer, 500 Ω load, meter (scope question open) | Ready to test the day boards land |
| 2.3 | **One audit round, then order**: JLC makes 5 PCBs minimum and can assemble just 1-2 of them | 1-2 assembled boards for ~$50-90 (INF) |
| 2.4 | **Bench test**: every abuse test (stuck pins, held FIRE, reset mid-charge, brown-out, ESD, OV) into 500 Ω, driven by the sim harness or a dev board | The trigger is as close to perfect as the bench can show |
| 2.5 | **Measure the output**: peak voltage, width, energy | Real numbers for the collar transformer and the ceiling |
| 2.6 | **Go / no-go for the whole project**: does the shocker work, and is it profitable? | The owner decides. Proposed criteria below |
Detail: `hardware/stimulus/` (SCOPE, DESIGN, STATE). A perfboard version (#48) becomes optional: the owner's plan goes
straight to an ordered board.

**Proposed go/no-go criteria (PROPOSED, Claude; owner to set before the boards arrive, so results can't be argued after):**
- *Works:* all abuse tests pass; measured stored energy ≤ the ceiling at every level and variant; output into 500 Ω
  within the target band; 0 uncommanded discharges in a long unattended run.
- *Profitable:* the pulse stage at a batch of ~50 fits a full collar at or under the ~$100 target (#47); the current
  estimate gives it ~$15-20 of that.

### After both orders: real hardware for power and accuracy
Buy the brain boards, map the pins, then GPS accuracy (T1/T2), power draw (T3), solar and heat (T4) and range (T5).
Each one replaces a simulator model with measured numbers, so the sim gets better too.

**What Scale 0 looks like done:** a simulator that has run 100 cows for a week with zero safety violations, a backend
that kept up, an ordered pulse board that passed every bench test with measured output, a go/no-go answer, and then
real power, GPS and range numbers. That makes Scale 1 a build, not a design.

## Scale 1: personal (the owner's own herd, ~10-50 head)
**What it is:** real collars on real animals inside a physical perimeter fence, one base on a mast, the app on the
owner's phone.

| Piece | Looks like |
|---|---|
| Collar | Brain board + pulse board v1 (JLC-assembled, 2 layers, ~25-30 parts) in a first enclosure; species variant by storage cap (cattle 10 µF, sheep 6.8 µF) |
| Shocker | PCB v1 with the LT3750 charger; collar transformer specced from the CDI-coil bench data; output measured before any animal; audio-only sessions first, then the lowest pulse level |
| Base | Pi 4 + base radio in a box at the mast, PoE or Wi-Fi + power; outbound link to the engine |
| Backend | The engine on an existing VPS (or the Pi behind a tunnel) |
| Radio | Star from one mast, 2-5 km planning range; a solar repeater only if a dead spot shows up |
| Cost | ~$102/collar at batches of 5; base ~$165 with the Pi on hand; 25 head ≈ $2,700 all-in |
| Feels like | The owner moves fences from a phone, gets an ntfy buzz on an escape, sees where the herd grazed |

## Scale 2: family and friends (a handful of ranches, 50-300 head each)
**What it is:** the same collars, built in batches of ~50; one engine serving several ranches.

| Piece | Looks like |
|---|---|
| Collar | Same design; batch economics bring it to ~$74; provisioning by USB at a bench, a few minutes each |
| Shocker | Unchanged board; per-board output check on the bench before shipping a collar |
| Base | One kit per ranch (~$165-220), set up in person |
| Backend | One multi-ranch engine on a small VPS. Even 10 ranches × 300 head is ~5 messages/s: tiny |
| Ops | Spare collars, a simple repair swap, battery checks; knowing who to call |
| Cost | 50 head ≈ $79/head all-in, running cost near zero |
| Changes from Scale 1 | Batch builds, a provisioning tool, multi-ranch accounts in the engine, a short setup guide |

## Scale 3: a small business (tens of ranches, hosted service)
**What it is:** kits sold beyond friends, the hosted service as the default, self-hosting still possible (FOSS).

| Piece | Looks like |
|---|---|
| Collar | One merged custom board (MCU + LoRa module + GPS + pulse stage) replaces brain board + pulse board. A pre-certified LoRa module keeps radio certification simpler. Cost per collar drops to roughly $45-60 at a few hundred (INF) |
| Shocker | Same topology on the merged board, collar transformer from a winding house; a published stimulus spec (a trust point: most vendors don't publish one) |
| Enclosure | Moulded instead of printed once volume pays for tooling (INF: thousands of dollars one-off) |
| Base | A packaged kit: box, antenna, PoE, base board, pre-imaged SD/SSD |
| Backend | Hosted multi-tenant engine on a modest server (INF: tens of dollars a month for hundreds of ranches); backups, monitoring |
| What turns on here | The parked items: licences chosen, the product renamed, regulations revisited (radio certification, stimulus standard, battery shipping), welfare guidance for customers |
| People | More than one person: someone on support and builds |

---

## The shocker track (the hardest part, and the biggest commitment)
It runs alongside everything else. It's the only piece with no open design to copy, the only one that needs special
measurement, and the only one that touches the animal's welfare directly.

| Step | Looks like | What it takes |
|---|---|---|
| Perfboard | SCR + cap + CDI coil + our trigger rules, firing into 500 Ω | Iron, multimeter, ~$20-40 of parts |
| Proven trigger | Every abuse test passes: stuck pins, held FIRE, reset mid-charge, brown-out, ESD | Bench time |
| Measured output | Peak voltage, pulse width, delivered energy into 500 Ω | A scope + HV probe, or a lab: the one real gear commitment |
| PCB v1 | The same circuit at collar size, JLC-assembled | One small board order, one audit round |
| Collar transformer | Small, light, specced from the CDI-coil numbers | Sourcing or winding: the biggest unknown |
| On animals | Audio-only sessions, then lowest pulse level, inside a physical fence, owner present, stop on distress | The welfare protocol in `docs/research/welfare-and-stimulus.md` |
| Merged board | Pulse stage folded into the one custom collar board | Scale 3 |

## Chunks to scope
Most chunks are Scale 0 work (steps 0.1-0.14 above draw on them). The work, split into pieces that can each be scoped into bigger detail on their own, in any order unless "Needs"
says otherwise. Each chunk gets its own scope doc when it's picked up (like `hardware/stimulus/SCOPE.md`). Nothing here
is a gate or a deadline.

| # | Chunk | What it covers | Needs | Scoped so far | Biggest open question |
|---|---|---|---|---|---|
| C1 | **Firmware core + simulator** (Order 1) | Fence engine, cue state machine, limits, codecs; sim HAL, cow/GPS/radio models, fake owner, VPS runs, Renode | none | firmware-spec, simulator.md, gap audit | Zephyr vs Arduino (simulator.md §1) |
| C2 | **Pulse stage** (Order 2) | PCB design → order 1-2 → bench → measure → go/no-go | none | `hardware/stimulus/` (SCOPE, DESIGN) | Collar transformer; measurement gear |
| C3 | **Brain board** | Pick the board, map its 8 pins, bring-up (GPS, radio, buzzer, sleep current) | one board in hand | hardware-options, hardware-architecture §4 | Does the Wio Lite expose the pins? |
| C4 | **Radio and protocol** | Frames, crypto, slots, fence download, base-radio mode; range test | C3 | protocol-spec, electrical-architecture §6 | Radio profile (SF8/BW250 vs SF9/BW500) after T5 |
| C5 | **Power and solar** | Energy budget, panel size, cell, charging limits, pod heat | C3 | electrical-architecture §2-3 | Real GPS current and solar in (T3/T4) |
| C6 | **Base station** | Pi base agent, base radio link, mast box, PoE, antenna, surge | C4 | system-integration, hardware-architecture §7 | Antenna-site power |
| C7 | **Backend engine** | Ingest, database, API, jobs, alerts; Pi performance targets | none (fake data) | backend-engine, data-model | None blocking |
| C8 | **App** | Map, fence editor, alerts, history, grazing views | C7 | features.md | Scope of v0 screens |
| C9 | **Tools** | Provisioning, airtime calc, log decoder, replay tool, HIL rig | C1, C3 | hardware-architecture §9 | |
| C10 | **Collar mechanics** | Pod, strap, electrodes, breakaway | later ("a long ways from now") | hardware-architecture §1 (options only) | Deferred by the owner |
| C11 | **Field and animal tests** | T1-T9, welfare protocol, audio-only then pulse sessions | C1-C5 | phase1-bench-plan, welfare-and-stimulus | Measurement gear before any pulse on an animal |

## Where to read the detail
| Topic | Doc |
|---|---|
| System spec | `SPEC.md` |
| Decisions and who made them | `docs/decisions.md` |
| Electrical architecture, budgets, comms, cost rollup | `docs/design/electrical-architecture.md` |
| Hardware layout, pin budget, test rig | `docs/design/hardware-architecture.md` |
| How the pieces join, failure modes | `docs/design/system-integration.md` |
| Backend engine on a Pi | `docs/design/backend-engine.md` |
| Parts menu and per-collar cost | `docs/hardware/hardware-options.md` |
| Pulse board | `hardware/stimulus/` (`docs/research/original-scope.md`, `DESIGN.md`, `STATE.md`) |
| Firmware and protocol | `docs/design/firmware-spec.md`, `docs/design/protocol-spec.md` |

## Older outlines, kept for history
Superseded by the owner's order (#49) and then by the demo-first direction (#58).

Hardware phases (was SPEC.md §8):

| Phase | Goal |
|---|---|
| 0 | Scoping and spec (this repo) — in progress |
| 1 | Bench + field prototype on cheap boards: GPS, power, mesh, on-collar fence, pulse stage on the bench |
| 2 | Animal sessions inside a physical fence: audio first, then capped pulse; Pi base station and backend v0 |
| 3 | Real collar on nRF52840 board, purpose-built pulse stage, custom PCB, sheep and cattle variants |
| 4 | Small run for family and friends; hosted service |
| 5 | Wider sales; revisit regulations, licensing, certification |

First build steps (was in AGENTS.md):
1. `firmware/common`: geofence engine, cue state machine, STATUS/EVENT codecs, native tests.
2. Board bring-up on the chosen dev board: GPS fix, SX1262 with RadioLib, buzzer.
3. Collar to base-radio link with the frame format and AES-CCM.
4. Pi base: serial reader, local buffer, simple map.
5. Bench stimulus stage in `hardware/stimulus` (measure before any animal use).

Feature build order (was in docs/design/features.md):

1. Fencing + escape state + cue logging + battery logging (Phase 1)
2. Live map, track history, distance, collar health (Phase 1-2)
3. Grazing heat maps, days-since-grazed, rest tracking (Phase 2)
4. Activity/rumination, welfare alerts, separation alerts (Phase 2-3)
5. Rotation planning, remote shifting, heat detection (Phase 3+)
6. Pasture biomass, water monitoring (later)
