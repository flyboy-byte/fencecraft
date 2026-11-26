# Roadmap: what Open Pasture looks like at each realistic scale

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

## Scale 0: the bench (one person, no animals). Most of the work is here
**What it is:** a table with brain boards, a perfboard pulse stage firing into a 500 Ω resistor, the Pi 4 with a base
radio, and a laptop replaying GPS tracks into the firmware. Everything at Scales 1-3 grows out of what's proven here.

Steps in a sensible order. Most can overlap, and none is a gate. Each says what it shows when it works.

| Step | What | Uses | Shows when it works | Spend (INF) |
|---|---|---|---|---|
| 0.1 | **Firmware core on the PC**: fence engine, cue state machine, hard limits, codecs, host tests | Laptop only | Every safety rule holds in tests: no pulse without a full audio cycle, caps, escape, never a standing animal | $0 |
| 0.2 | **GPS-track replay harness**: recorded and synthetic tracks through 0.1 | Laptop | The logic behaves on real-shaped data, including GPS jitter and dropouts | $0 |
| 0.3 | **Buy one brain board, map its pins** (the 8 needed), first bring-up: USB, LED, buzzer | 1 board | The board can carry the collar (or the next board is picked) | ~$33 |
| 0.4 | **GPS on the board**: static 24 h on a post (T1), walk a known line (T2) | Board + power bank | Real GPS error → the zone width | $0 |
| 0.5 | **Power numbers** (T3): sleep floor, GPS fix cost, radio cost, with an INA219 logger | Board + INA219 + 18650 | Real mAh/day, replacing the estimate in electrical-architecture | ~$15 |
| 0.6 | **Two boards talking**: our frame format, AES-CCM, slots, ACKs | 2nd board | The radio protocol works end to end on the bench | ~$33 |
| 0.7 | **Base mode on the Pi**: base radio on USB, base agent → engine → database → simple map | Pi 4 + 3rd board | Collar positions show on a map | ~$33 + SSD ~$25 |
| 0.8 | **Collar firmware on the board**: fence + audio cues, walked by a person (T6) | Board + buzzer | Cues start, escalate, stop on turn-back; escape and return work outdoors | ~$2 |
| 0.9 | **Pulse perfboard**: charger, storage cap, BT151, CDI coil, ARM pump, FIRE one-shot, interlock, OV cut, dump | Iron, multimeter | Charges to V_MAX and no further; fires into 500 Ω; T1-T9 abuse tests pass on the meter | ~$20-40 |
| 0.10 | **Brain + pulse perfboard together** (T7) | 0.8 + 0.9 | The full chain: walk out, audio, pulse into the load, escape; caps hold | $0 |
| 0.11 | **Bench test rig (HIL)**: PC feeds GPS tracks into the board's GPS input, pulse fires into the load | 0.2 + 0.10 | Hundreds of crossings, dropouts, resets and fence swaps, unattended | ~$5 |
| 0.12 | **Measure the pulse** (T10): peak V, width, energy into 500 Ω | Scope + HV probe, or a lab | Real output numbers → spec for the small collar transformer | open: buy, borrow or lab |
| 0.13 | **Outdoors**: solar for a week with pod heat logging (T4); range from the Pi on a mast (T5), both radio profiles | Panel, mast | Real solar margin, cell temperature, km of range | ~$10 + antenna ~$40 |
| 0.14 | **Pulse PCB v1**: the perfboard circuit at collar size through the pcb-design flow (sim, one audit, order 5) | JLC | A collar-sized pulse board that passes the same tests as the perfboard | ~$50-90 |

**What Scale 0 looks like done:** a collar-shaped bundle (board, cell, buzzer, pulse PCB) on the bench that has passed
every abuse test, measured pulse numbers, real power, GPS and range numbers, and a map on the Pi showing it. Total
roughly $300-400 plus measurement gear (INF). That's what makes Scale 1 a build, not a design.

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
| On animals | Audio-only sessions, then lowest pulse level, inside a physical fence, owner present, stop on distress | The welfare protocol in `docs/welfare-and-stimulus.md` |
| Merged board | Pulse stage folded into the one custom collar board | Scale 3 |

## Chunks to scope
Most chunks are Scale 0 work (steps 0.1-0.14 above draw on them). The work, split into pieces that can each be scoped into bigger detail on their own, in any order unless "Needs"
says otherwise. Each chunk gets its own scope doc when it's picked up (like `hardware/stimulus/SCOPE.md`). Nothing here
is a gate or a deadline.

| # | Chunk | What it covers | Needs | Scoped so far | Biggest open question |
|---|---|---|---|---|---|
| C1 | **Firmware core** | Fence engine, cue state machine, hard limits, codecs; host tests + GPS-track replay | none | firmware-spec, gap audit | None blocking; can start any time |
| C2 | **Pulse stage** | Perfboard → PCB v1 → measured output → collar transformer | none | `hardware/stimulus/` (SCOPE, DESIGN) | Collar transformer; measurement gear |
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
| Electrical architecture, budgets, comms, cost rollup | `docs/electrical-architecture.md` |
| Hardware layout, pin budget, test rig | `docs/hardware-architecture.md` |
| How the pieces join, failure modes | `docs/system-integration.md` |
| Backend engine on a Pi | `docs/backend-engine.md` |
| Parts menu and per-collar cost | `docs/hardware-options.md` |
| Pulse board | `hardware/stimulus/` (`SCOPE.md`, `DESIGN.md`, `STATE.md`) |
| Firmware and protocol | `docs/firmware-spec.md`, `docs/protocol-spec.md` |
