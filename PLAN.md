# PLAN: where Fencecraft stands

**Updated 2026-12-24.** The one state file (#114): what is true now and what is next. Done work leaves this file; it is
in git and [docs/history/](docs/history/) (the full plan up to today: [plan-to-2026-12-11.md](docs/history/plan-to-2026-12-11.md)).
Decisions: [docs/decisions.md](docs/decisions.md). The order of phases: [ROADMAP.md](ROADMAP.md).

## Now
- **OpenPasture parity (#141), live on the demo at abc4099 (2026-12-12, full check passed):** paddock import from KML/KMZ/GeoJSON (simplified to 64 corners),
  herd records (retire with a reason and date, herd list CSV export and import), chute day records (collar fit checks,
  grass heights per paddock), phone alerts by web push from the More tab beside ntfy. Each used at phone width on the
  local ranch (2026-12-12). Web push is not yet tried on a real phone; the server reaches the push
  services (checked reachable from the VPS, 2026-12-12).
- **Paddock removal (#140):** used paddocks archive out of active planning while keeping sent-fence links and grazing exports; unused drafts delete. Live on the demo at fa2cf51 (2026-12-12, full check passed): Codex PRs #132-143 plus the training double-listing fix.
- **Website:** https://fencecraft.flyboybyte.com (publish: `tools/deploy_site.sh`); the old GitHub Pages site and `ranch.flyboybyte.com` are gone (2026-12-12).
  Trimmed for ranchers the same night (owner): network diagram and feedback first, no pricing, fee or failure-mode wording, collar picture viewer. Owner keeps wording: change it only on his word. The demo's nginx sends the app shell `no-cache`; the two latest demo deploys (ranch-start screen CSS) went through `ship.sh` with no test receipt.
- **System map** (2026-12-12): interactive flow chart, system → collar → pulse board, at https://fencecraft.flyboybyte.com/system.html (builders menu).
  Source `tools/system_map/`; the public copy drops dose counts and owner decisions; the owner's copy builds with `--owner`.
- **Live demo:** updated 2026-12-21, full check passed (the commit: `/opt/open-pasture/DEPLOYED_COMMIT` on the server), https://demo.fencecraft.flyboybyte.com, private ranches at `/mine`.
  Has the firmware from #124 and #131/#132, spare collars, grazing records from sent fences, unknown sensor readings.
  Live vhost: the app's files have their own rate limit (owner OK, 2026-12-12; backup in `/var/backups/open-pasture/`), so a
  fresh visit's first `/api/state` is no longer 429.
- **Direction: smaller** (owner, 2026-12-12: "keep the getting smaller mood"; #138: "If anything, shrink it"). Every
  hardware step asks what it does to size. Ideas, research only: `docs/research/shrink-ideas-2026-12-12.md`,
  `docs/research/smaller-power-and-packaging-2026-12-12.md` (a low-power receiver makes one cell plausible).
  Cellular base, manufacturing, OpenCollar reuse: `docs/research/base-manufacturing-opencollar-2026-12-12.md`. Biggest
  lever is the 1 J ceiling (#113): Halter caps at 0.45 J; v1's 0.25 / 0.5 / 1.0 J levels on real cows would answer it.
- **Boards in hand (owner, 2026-12-23), both running our firmware since 2026-12-25:** a Wio Tracker L1 and a Heltec Mesh Node T096 (nRF52840 + SX1262 + GNSS; US 902-928 MHz SKU). The L1 runs our builds as they are; the base radio and a bench-only collar (no buzzer) also build for the T096 (`FC_BOARD=heltec_mesh_node_t096 tools/build_collar.sh [base]`, own board file checked against Heltec's schematic, not on a board). A Wio collar with a T096 base runs our own range check with one of each.
- **Standalone base (2026-12-13):** the base agent in portable C++ for a base with no Pi (`firmware/base_agent/`):
  outbox in flash that survives power cuts, store-then-ACK, engine sync by polling (new `GET /api/agent/downlinks`).
  Two chips, PROPOSED (Claude); owner 2026-12-13: "build what u lean to". The Wio L1 radio board on a UART (`FC_AGENT_UART=y`) plus a
  host chip with a modem running `firmware/base_host/` (Zephyr). The firmware runs on native_sim against the real
  engine; it builds for an nRF52840 + BG95 cellular board at 70% RAM for 128 collars. Nothing run on hardware; no
  host board chosen.
- **Base and deployment research (2026-12-15, PRs #148-#157 merged):** where a base can go, which boards, and what can take one
  down are in [base/docs/base-options.md](base/docs/base-options.md). Chosen 2026-12-16 (#144): the LILYGO T-SIM7670G S3 is the bench board
  for an LTE base; the final remote board stays open. **Next: the owner checks the LTE band at the pasture, then buys one**
  ([bench plan](base/docs/lilygo-bench.md)). The work to carry on while the boards ship
  (owner: "the board ideas and research are valid and very important"). An ESP32 base with LTE is in `firmware/base_esp32/`.
- **Hardware is active (#133).** Pulse board v1 **ordered 2026-12-15** (JLCPCB, 5 assembled, $228.38 paid; LCSC loose parts WM2612150302, $31.09). Placement approved 2026-12-21, in production. 2026-12-23: bare boards made and past JLC's electrical test, assembly at setup, JLC's estimate to finish 2026-12-24 05:00 (their page's time). LCSC parts reached Hong Kong airport 2026-12-21, USPS for the last leg. The Wio and T096 are here.
- **Pulse board v1** (collar size, file letter B): released to `hardware/stimulus/fab/B/` at `d5a124e` (PR #117's fixes, then the logo on the back silkscreen), **ordered 2026-12-15**.
  Manufacturing data checked; an experimental bench build; full voltage unproven until T1's winding capacitance is
  measured on a real board. Readiness table: `hardware/stimulus/docs/readiness-v1.md`. Room state: `hardware/stimulus/STATE.md`.
- **Phone collar app** (`app/android/`): 0.3.0 released on GitHub (`phone-collar-v0.3.0`, not latest), two modes
  (collar firmware; GPS logger). Not yet installed on a phone.
- **No promotion before something physical exists** (owner, 2026-12-13): docs get small accurate fixes only.
- **No rancher has used it.** openpasture issue #35 posted 2026-12-07, no reply as of the last check.

- **Plug it in and it works (owner, 2026-12-23: "minor debugging only ... we're not building whole systems"):** one path from boxes to a fenced herd, [docs/first-ranch.md](docs/first-ranch.md).
  The Docker install had been broken since the cow model moved to its own folder; it now runs from a clean copy (`tools/install_check.sh`, and on GitHub for a server and an ARM
  machine like a Pi's). A new ranch gets a setup checklist on the map, and `op-base-agent --check` says why a base won't connect. Never done with real boards.

## Next, in order
Ordered by #142 (depth in the physical product; GNSS/power and packaging first). The v1 order call stays first: the pulse board is the go/no-go (#50, #117).
Outside check (ChatGPT, 2026-12-12; owner: "these seem pretty accurate"): critical = pulse stage validation, GNSS power, T2 sourcing;
high = enclosure, LoRa range, manufacturing cost; low = more app features. Same order as #142. Claude adds the 25 kV insulation
inside T2 (`hardware/stimulus/CANDIDATE.md` blocker 3) as its own pass/fail, not part of the enclosure.
1. **Pulse board v1: in production; on arrival, bring-up** (`hardware/stimulus/docs/bringup-v1.md`), driven by a Wio running the collar firmware built with
   `FC_PULSE_BOARD=y` (console `vcap`, `charge`, `pulse`, `ilock`, `hold`, `run`, `fire`, `stop`; never run on a board). Read `hardware/stimulus/docs/handling-v1.md`
   first. How it got here: `hardware/stimulus/STATE.md`, `ORDERS.md`.
2. **First field test passed (2026-12-25): the T096 on battery sent its GPS position to a Wio on the laptop over our own radio code (`ping`, a bench test, not the fence protocol).** Both boards run our collar firmware and report no failed parts. On a 4-minute walk beside the owner's phone running the Android collar app: 42 of 42 packets heard (weakest -92 dBm), T096 and phone positions a median 6 ft apart, 24 ft at worst (31 matched moments). Then 2 h 45 min still, in a box outdoors: 1,914 of 1,980 packets heard, position a median 8 ft from its middle, 95 % within 16 ft, 19 ft at worst, no jumps (`docs/research/collar-energy/bench-and-range-plan.md` B). Not shown yet: the Wio's own GPS fix (its module talks, no fix indoors), maximum range, pairing. Next with just these two boards, while the pulse board ships (PROPOSED, Claude, 2026-12-25; owner said log them):
   (a) a real fence walk: Wio as the base on the laptop, T096 as the collar on battery, paired, a fence sent over the air, its white LED standing in for the tone; (b) maximum range, out until packets stop and back; (c) GPS off for a while, then time to a position again, the way to cut the GPS's battery use; (d) 20 minutes each under trees, beside metal, and worn on a body; (e) both boards side by side outside for an hour, which also gives the Wio its first position; (f) T096 run time: first run done, over 23 h 25 min on one charge and still going when unplugged (`bench-and-range-plan.md` B); a run to empty from a known full charge is still open, with the board reporting its battery level.
   **Wio tracker, no pulse (settles comms, #136): boards in hand 2026-12-23.** One Wio L1 (collar) and one Heltec T096
   (base radio on USB, `FC_BOARD=heltec_mesh_node_t096 tools/build_collar.sh base`; or a second Wio) for GPS,
   current and range (SF9 vs SF8). Order list: `hardware/collar/bom.py`. Check the Wio pads (HIT, VCAP, ARM, FIRE)
   in hand against `hardware/stimulus/pinmap.csv` (INFERRED there). First thing on the bench: its GPS current (`firmware/collar/README.md`, `gps on|off`, `gps`). Side-by-side plan for the two boards, with an INA219 logger (the sensor and test batteries are not ordered): `docs/research/collar-energy/bench-and-range-plan.md`. At the same spots, log LTE signal at collar height (phone locked to LTE).
3. **T2 reference (#137):** measure the owner's existing fence energiser. Its transformer measurements and output into a known load give v1 an electrical comparison for #50. Its weight also tests the
   2026-12-13 estimate that our T2 is 150-300 g (`hardware/stimulus/sim/t2_size.py`): on top it would push the collar to ~1.0-1.3 kg
   with its counterweight, under the throat ~0.7 kg (`docs/research/smaller-power-and-packaging-2026-12-12.md` §2).
   Gear: the owner has a Fluke 87 only, no scope and no LCR meter, and won't buy a scope. The test uses inductance ratio (L_sec/L_pri = n²),
   leakage, resistance and store-voltage drop; one handheld LCR meter (~$100, price unchecked) is the only buy. Sizing: the saturating-core
   sim says N·Ae 40-60 may do (`hardware/stimulus/docs/t2-core-2026-12-10.md`), so the stolen part is bigger than needed. Test sheet written
   2026-12-12: `hardware/stimulus/docs/t2-energiser-reference.md` (Fluke-only ratio, core and output; leakage needs the LCR meter).
   Quotes, if the owner says go: maker spec `hardware/stimulus/docs/t2-spec.md`, Alibaba step by step and one message per kind of maker `hardware/stimulus/docs/t2-rfq.md` ([Tianwang](hardware/stimulus/audit/t2-quotes/tianwang-ee57.md) supplied TW-G-EE57 data, owner sent follow-up 2026-12-19, ratings and quote pending).
4. **RESUMED (owner, 2026-12-24): printing and enclosure, then one board (T096 or Wio) in the box.** Start at `hardware/collar/mockup/README.md`: print `radio-tray` first, then check that flat-top cells touch in the holder. Nothing printed yet. **Radio box, then dummy collar box: drawn 2026-12-23, ready to print on the owner's Ender 3 S1 Pro in HT-PLA Pro** ([hardware/collar/mockup](hardware/collar/mockup/README.md), PROPOSED Claude). Plug lid with a 3 mm cord, six side screws, vent, wire exits, strap clamps, stand-in
   parts, same 75 × 141 × 58 mm. The radio box comes first (owner's idea): same seal, less cord, and it houses the Wio or T096 for GPS and range day. Tests in its README. Drawing it found that the restyled case with 14 mm corners can't hold its parts, and
   that the pulse board's J1 opens into the transformer (use J2 on v1). First units charge over USB with the box open, no solar until a cow (#146). Still open before the collar's own lid is final: the solar input. The panel gives 7.3 V open, ~8.2 V in the cold, and the Wio takes 5 V
   (OW-15): never connect them directly; ways to join them are job OW-48.

5. **Safety rules: cue behaviour is parked until hardware** (#135, 2026-12-11). Evidence, models and the tests that
   settle it: `firmware/docs/cue-behaviour-open.md`. Nothing to do now except keep hardware neutral to it. Still to
   walk with the owner: the exposure caps and the fault/equipment layer (SPEC §7).
6. **Phone collar on a phone:** first GPS log read (2026-12-11, 13 h, 5-minute interval, phone in a pocket, mostly no sky view: 133 of 158
   attempts timed out with 0 satellites). Sky-view fixes: median 3.9 s to a fix (p90 12 s), 0 of 21 at 5 m or better (best 7.1 m, phone-reported
   accuracy, phone has network help). Not a collar test. Next: a few hours outdoors with sky view, ideally walking a real fence. The raw log
   stays out of the repo (it holds real locations).
7. **Ranchers see the demo:** 3-5 walked through `docs/business/rancher-walkthrough.md` (add: buy outright or pay for
   service; what they would not give up; time to a working replacement; who fixes it). Write-ups in `docs/interviews/`.
8. **App polish, screen by screen** (390 and 412 px): cow sheet, Move herd and private-ranch start walked 2026-12-21; Alerts, More, Herd and the planner 2026-12-24. Rest: OW-13.
## Open, smaller
- `tests/test_e2e.py::test_sim_agent_engine` failed once in the full check (2026-12-21, machine busy with another build), passed alone and on the rerun. Job OW-26.
- **Board prep from Codex's handoff (#181, 2026-12-21):** `docs/audits/codex-claude-board-handoff-2026-12-20.md`. Done in software:
  a collar takes `provision` only when blank and waiting at boot, with refusal tests for the pairing tool (F1); each build variant has
  its own folder and a labelled image in `runs/images/` (F2, `tools/bench-pair.md`); a position sent inside after the final fence
  but before it switches on counts toward finishing a guided move, an older one or one without GPS doesn't (F3, test only). Left
  for the boards: the firmware's own refusals on a Wio and T096, five real collars through the Check collars screen, and base recovery
  over LTE (F4). #180 (pulse-board copyleft) stays a draft (owner, 2026-12-21).
- **Dropped collar (OW-22, 2026-12-24):** the simulated IMU can now trigger an inspection alert after 30 minutes of stillness.
  Both boards leave it off. Measure real resting motion and sensor faults before trusting this rule (`firmware/docs/collar-fit-scope.md`).
- **Outside work:** jobs for other models by track and size: `docs/outside-work.md`. People and paid help, with messages ready to send: `docs/outside-people.md`.
- **Codex: planner work is yours (owner, 2026-12-21).** Pieces 1-3 are merged. The rest, in order: `server/docs/ranch-planner.md`, "Next for Codex".
- **Ranch planner (LEANING, owner 2026-12-16: "we need to just work toward that"):** give it the map, the real fences and how you graze; it drafts the
  paddocks and schedule to adjust and approve. Built: equal-area strips on two axes and wedges round one trough (every wedge reaches the water), then an editable rotation. Merged 2026-12-21 (Codex #182-#187): trough clearance, shared water lanes, physical fence lines that block a crossing plan, offline trials (`sim/opsim/planner_trial.py`), a setup guide from an empty map, name and capacity checks before saving. Then #188-#191: layouts too narrow for a herd move to confirm are dropped, a finished guided move says how many cows are on ground shared with the old paddock, and two trial tools (`--each-start`; `tools/planner_move_trial.py`). Remaining scope: [`server/docs/ranch-planner.md`](server/docs/ranch-planner.md).
- **Ranch data for tuning moves (2026-12-16):** `tools/vps-pull.sh`, then `tools/ranch_moves.py`. First pull: 13 moves, 7 guided to the end, on
  simulated cows. To act on, in order (PROPOSED, Claude):
  1. **Live demo batteries (2026-12-21): cause found.** GPS is ~99 % of a simulated collar's use; sound, radio and sleep are 1-4 mAh a day together.
     Use was 110-160 mAh/day on battery-saving GPS in most runs and 230-320 on continuous, against 70-130 from the panel in December sun. The simulator also
     carried one cell and a 0.5 W panel; it now has the chosen two cells and 0.6 W P123 (#138). Live since
     2026-12-21: 17 % to 44 % average at once (the same mAh used, out of twice the battery), then 51.5 % once every
     collar had reported, and flat to slightly down since (51.3 % on 2026-12-22 11:00). Break-even as expected, not recharging. The model's 25 mA receiver may be 41 on a real Wio (#139: measure).
     Trial `gnss_mode` 2 (off by default): GPS rests while the accelerometer says she lies still. 3 herds x 2 days, 50 head: 106 vs 125 mAh/day, 2 escapes each.
     Resting while she stands or chews too gave 75, but 4 escapes and cows up to 48 m out: rejected. Before a cow wears it: catch an accelerometer stuck on "still".
  2. **"Guided in" doesn't look again at the herd:** guided completion now waits for each collar to run the fence and report inside after the final send. Replay on
     the original traces (14 of 30 and 4 of 50 cows walked back out) is still open.
  3. ~~Holding a shrunk fence costs more than shrinking it~~ Dropped 2026-12-21: long holds had no more warnings than each ranch's normal rate. Three short
     steps carry the extra cost (`server/docs/ranch-planner.md`, "Guide fixes"): look at those first.
  0. **Two stalled moves fixed (2026-12-22).** The demo waited from 2026-12-20 15:48 behind one escape: after giving up nothing guided again. Now it does once the herd has been
     settled for 2 h, doubling each time to 24 h (PROPOSED, Claude). And with a shared water lane the guide had nothing to close (Codex #195). After Gemini's
     attack (OW-20, five faults fixed 2026-12-23), most simulated herds finished a water-lane rotation. Since #205 (a 140 m lane, 2026-12-23) all 15 runs tried do, with
     97 % fewer warnings and 93 % fewer pulses. Still open: herds stay on the lane, for four days too
     (OW-50: 63-76 % of the time, 2026-12-24). The planner now ranks lane layouts last; a trough in each paddock works.
  4. Live warnings per cow-hour rose from ~0.6 to ~2.5 in the 4.3 ha north-east paddock. Cause not checked (grass, size, battery). Job OW-25.
- Base, before one is trusted at a remote site: a frozen Pi agent now restarts itself (#212, tried on a computer); the Pi's own hardware watchdog still has to be set up and tried. The ESP32 base now recovers from hours
  with no engine contact and notices a quiet radio (2026-12-16, host tests only, never on a board). Full list: `base/docs/base-options.md`. The Zephyr host (`firmware/base_host/`)
  still lacks HTTPS; it now restarts itself on a hang and takes its APN on the console (2026-12-21, native_sim only).
- Solar vs GPS (#122, `docs/research/collar-energy/`, calculated, not measured): within 3 zones of a fence the receiver runs
  continuously, so a 200 × 200 m paddock is ~380 mAh/day of GPS alone vs ~203 mAh/day from the P123 at 2.5 sun-hours
  (`tools/battery_budget.py` assumes 46). Measure useful-fix energy on the first build before trusting #138.
  2026-12-12 (Claude, `docs/research/collar-energy/options.py`): Seeed lists the L76K at ~41 mA, not 25; no schedule change
  closes the gap on it, a ~7.5 mA receiver does, an accelerometer still-gate halves what is left. First Wio: measure its GNSS mA.
  #139: decide only on measurements.
- v1: T1 winding capacitance (40 pF stalls below 312 V in sim; only a board shows it); CP2 HIT sim still 0.5 Ω;
  release manifest needs the all-severity DRC record and source hashes at the next release (B-R1).
- Codex findings not yet acted on: #108 F5 (v8 smoothing reopens ground; v8 experimental), #94 (escape-alert
  freshness target, real modem trial), #98 (log landed cost, yield, rework on the first order).
- Demo privacy (peer audit 2026-12-11, owner: not now): the visitor table keeps IP + browser for 30 days (`OP_VISITOR_DAYS`, PROPOSED), nginx logs 14 days,
  and 3 pre-deploy DB dumps (147 MB, root-only, VPS) hold visitor rows. The demo shows no notice of this. Also open: an egress limit for the `pasture` user
  (confirm nothing needs the internet first).
- PR #120 (merged locally, 2026-12-11): OpenPasture parity audit. F1: a README fix for their `collar-sim farm` command is
  prepared, **not sent** (needs the owner's OK); F2: shared move fixture waits on their simulator marker.
- Overnight lab (`runs/lab-2026-12-08`) energy and charge figures predate v1 (15 µF, 312 V); re-run only when a decision
  depends on it.
- openpasture: check #35 for a reply; a device-message boundary on paper (`server/docs/device-messages.md`, not written yet) waits for
  their answer or an LTE collar (#115).

- Collar power, from the owner's cousin (sidewinderzz, North Valley telemetry board, 2026-12-15; outside input, not decided):
  a real on/off (his first revision had none: pull the battery), push-and-hold on/off with a click for network status,
  firmware and remote shut-off, a battery-protection chip as backup to the cell's own, no charging below about 0 °C
  (cell temperature, not the chip's), and measuring the current coming in from the panel, not only battery voltage.
  The last two are already in `docs/research/collar-energy/README.md`, not built: the Wio reports only a charging
  flag and the MCU's own temperature. Belongs to the collar, not
  v1: v1 is a bench board whose J3 plug is its switch (`hardware/stimulus/docs/bringup-v1.md` T7). Check what the Wio
  Tracker L1 already has (button, charger, protection) when it is in hand.

## Open for the owner (asked through the question tool when it matters)
- 1 J per pulse or per shock (#113; as built: per pulse).
- Outside boundary, panic vs push, welfare shut-off: parked with cue behaviour (#135); researchers recommend a physical
  outer boundary (see the cue-behaviour doc).

## Research, separate from the product path
- **Hybrid pulse board (#143), `hardware/hybrid/`:** no output transformer; 0.594 J stored delivers ~0.55 J into 400 Ω
  (sim). Two boards laid out from code: main (≤ 442 V) and a potted trigger head (two 12 kV diodes, the coil). ~$6.97
  of parts + a $2.90 coil. Sheep/goat collar costed (`smallcollar/bom.py`, LEANING). Lives or dies on whether a few
  kV breaks cattle hair (bench test T5). Never carried into v1. State: its `STATE.md`.

## Later
Wrapping fence v8, road sides, urgent alerts, more cow-model work (all wait for a real GPS track) · Android app
packaging · offline herd data · collar event queue rewrites ~1 KB of
flash twice per event (`firmware/common/src/collar.cpp`, append records instead) · **delete old database dumps holding
visitor IPs by 2026-12-30.**
