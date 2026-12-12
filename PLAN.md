# PLAN: where Fencecraft stands

**Updated 2026-12-11.** The one state file (#114): what is true now and what is next. Done work leaves this file; it is
in git and [docs/history/](docs/history/) (the full plan up to today: [plan-to-2026-12-11.md](docs/history/plan-to-2026-12-11.md)).
Decisions: [docs/decisions.md](docs/decisions.md). The order of phases: [ROADMAP.md](ROADMAP.md).

## Now
- **Live demo:** `2fa6b53` (2026-12-11), https://ranch.flyboybyte.com, private ranches at `/mine`. `main` is ahead with
  collar firmware changes not yet released: every FIRE edge spends the pulse budget (`1a2b1bc`), board faults skip one
  pulse unless dangerous (#131), lockout at the energy ceiling (#132).
- **Hardware is active (#133).** Nothing bought yet. The pulse module comes first (#117).
- **Pulse board v1** (collar size, file letter B): released to `hardware/stimulus/fab/B/` at `d5a124e` (PR #117's fixes, then the logo on the back silkscreen), **not ordered**.
  Manufacturing data checked; an experimental bench build; full voltage unproven until T1's winding capacitance is
  measured on a real board. Readiness table: `hardware/stimulus/docs/readiness-v1.md`. Room state: `hardware/stimulus/STATE.md`.
- **Phone collar app** (`app/android/`): 0.3.0 released on GitHub (`phone-collar-v0.3.0`, not latest), two modes
  (collar firmware; GPS logger). Not yet installed on a phone.
- **No rancher has used it.** openpasture issue #35 posted 2026-12-07, no reply as of the last check.

## Next, in order
1. **Pulse board v1 order call (the owner's; still open to changes, 2026-12-11).** Re-released at d5a124e (logo, silk only) after sidewinderzz PR #117 (GND pour 0.2 mm from
   HV pads, DANGER label off the edge, a stray track; AUDIT round 8). The outside assessment is done: Codex ran it twice (PRs #115, #116),
   both "yes-after", every condition fixed or triaged; Claude's self-review found no order-killer. Order steps:
   `hardware/stimulus/ORDERS.md` (money: his call). Buy a Wio Tracker L1 with
   it: bring-up runs on a Wio with the collar firmware (console `vcap`, `charge`, `pulse`, `run`, `fire`, `stop`).
2. **T2 reference (#137):** measure the owner's existing fence energiser. Its transformer measurements and output into a known load give v1 an electrical comparison for #50.
3. **Safety rules: cue behaviour is parked until hardware** (#135, 2026-12-11). Evidence, models and the tests that
   settle it: `firmware/docs/cue-behaviour-open.md`. Nothing to do now except keep hardware neutral to it. Still to
   walk with the owner: the exposure caps and the fault/equipment layer (SPEC §7).
4. **Phone collar on a phone:** the owner sideloads 0.3.0 and carries it for a day; we read the report.
5. **Wio tracker, no pulse (settles comms, #136):** two Wio L1s ($58; one collar, one base radio on USB, `firmware/base_l1/`) for GPS,
   current and range (SF9 vs SF8). Order list: `hardware/collar/bom.py`. Check the Wio pads (HIT, VCAP, ARM, FIRE)
   in hand; then add HIT and the pads to `hardware/stimulus/pinmap.csv`. At the same spots, log LTE signal at collar height (phone locked to LTE).
6. **Ranchers see the demo:** 3-5 walked through `docs/business/rancher-walkthrough.md` (add: buy outright or pay for
   service; what they would not give up; time to a working replacement; who fixes it). Write-ups in `docs/interviews/`.
7. **App polish, screen by screen** (390 and 412 px): cow sheet, Move herd, private-ranch start and 412 px still to walk.
8. **Inert collar mock-up print** (Codex #99, #103-#105): floor clearance, seal, antenna, strap balance, tones at the
   ear, wet and thermal; before any CAD change. Solar input over the Wio's 5 V limit (#103 F1): pick the panel/charger
   path before the lid is frozen.

## Open, smaller
- v1: T1 winding capacitance (40 pF stalls below 312 V in sim; only a board shows it); CP2 HIT sim still 0.5 Ω;
  release manifest needs the all-severity DRC record and source hashes at the next release (B-R1).
- Codex findings not yet acted on: #90 F1 (a fallback battery or temperature reading can clear a real alert), #91 F1
  (walk replay motion mode 0 vs the Wio's 1), #89 F3 (first-100
  cost leaves out the pulse stage), #108 F5 (v8 smoothing reopens ground; v8 experimental), #94 (escape-alert
  freshness target, real modem trial), #98 (log landed cost, yield, rework on the first order).
- Simulator and `tools/battery_budget.py` still model SF8/BW250; collar and base default to SF9/BW500.
- On `3310ad7`, the local rebuild in `pytest tests/test_walk_wasm.py` differed from the checked-in collar WebAssembly.
- Overnight lab (`runs/lab-2026-12-08`) energy and charge figures predate v1 (15 µF, 312 V); re-run only when a decision
  depends on it.
- openpasture: check #35 for a reply; a device-message boundary on paper (`server/docs/device-messages.md`, not written yet) waits for
  their answer or an LTE collar (#115).

## Open for the owner (asked through the question tool when it matters)
- 1 J per pulse or per shock (#113; as built: per pulse).
- Outside boundary, panic vs push, welfare shut-off: parked with cue behaviour (#135); researchers recommend a physical
  outer boundary (see the cue-behaviour doc).

## This week's goals (owner, 2026-12-07, to 2026-12-13)
App ready to send (polish); collar firmware clean and safe moving fences; sim with openpasture both ways; collar
hardware, circuits and business; enclosure research (done as `hardware/collar/` concept); the three-part split
(leaning).

## Later
Wrapping fence v8, road sides, urgent alerts, more cow-model work (all wait for a real GPS track) · Android app
packaging · shared ranch logins · offline herd data · backup restore practice · collar event queue rewrites ~1 KB of
flash twice per event (`firmware/common/src/collar.cpp`, append records instead) · **delete old database dumps holding
visitor IPs by 2026-12-30.**

## Last session (2026-12-11)
Pulse board v1 readiness and Codex PRs #111-#116 triaged; v1 re-released at `92ce20b`; bring-up moved onto the Wio
collar firmware; #131 and #132 built (not released). Then the docs simplification (#134): PLAN, ROADMAP, decisions,
SPEC, AGENTS, CONTRIBUTING and the pulse-board STATE cut to current state; everything removed is verbatim in
`docs/history/*-to-2026-12-11.md` and `hardware/stimulus/archive/STATE-to-2026-12-11.md`. Next: item 1.
