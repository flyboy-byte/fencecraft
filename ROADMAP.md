# Roadmap: what Open Pasture looks like at each realistic scale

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

## Scale 0: the bench (one person, no animals)
**What it is:** a table with two or three brain boards, a perfboard pulse stage firing into a 500 Ω resistor, a Pi 4
with a base radio, and a laptop replaying GPS tracks into the firmware.

| Piece | Looks like |
|---|---|
| Collar | Brain board (one bought first and pin-mapped), buzzer, 18650; no box |
| Shocker | Perfboard: camera-flash charger, storage cap, BT151 SCR, scooter CDI coil as the transformer, our trigger/interlock/dump circuit |
| Base | Pi 4 + base radio on USB, on the desk |
| Backend | The engine on the Pi |
| Proves | Fence engine and cue logic (host tests + replay), pulse board abuse tests on a multimeter, power and GPS numbers (T1-T4) |
| Spend | ~$100-250 in boards and loose parts; measurement gear for the pulse (scope + HV probe, or a lab visit) is the open item |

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

## Scale 4: wider (hundreds of ranches)
**What it is:** a product line. Mentioned so early choices don't block it, not to plan it.
- Collar variants tuned per species and herd size; maybe tracking-only tags for animals that don't need a stimulus.
- Base options: multiple masts per large ranch, LTE bases where there's no internet.
- Contract manufacturing of collars, a refurbishment loop (batteries last several years, INF).
- Grazing features (heat maps, rotation planning, NRCS records) become the reason people stay, not just the fence.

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
The work, split into pieces that can each be scoped into bigger detail on their own, in any order unless "Needs"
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
| C12 | **Business and parked items** | Name, licences, regs, pricing, hosted service | Scale 3 | market-and-funding, regulations (parked) | Parked by the owner |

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
