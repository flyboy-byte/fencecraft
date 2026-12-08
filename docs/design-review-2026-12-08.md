# Design review, 2026-12-08: the product's reasoning, not its rulings

A conversational review of the collar, base and business with the owner. It records **where each subsystem leans and
why**, so later sessions don't re-derive it. **Nothing here is a decision.** It is kept out of the "Live now" list in
`decisions.md` on purpose (owner: "project reasoning ... without locking it all in as my explicit ruling").

Labels: **LEANING (owner)**: his answer in the review, a lean, not a ruling. **PROPOSED (Claude)**: my call, open to
challenge. **OPEN (test)** / **OPEN (specialist)**: can't be settled on paper. Prices and figures carry their source;
"est" is my estimate.

## 1. How the collar talks to the ranch
- **Lean:** LoRa collar to one base on the ranch, base to the internet. Keep the fence logic independent of the radio
  so a cellular collar is a board swap later, not a rewrite. PROPOSED (Claude).
- **Why:** cell signal "varies a lot by ranch" (LEANING, owner). A base needs signal at **one** spot (or Starlink or
  home internet); a cellular collar needs it everywhere a cow walks. Also: a few dollars a collar vs a modem and a SIM
  each, and no carrier approval (openpasture estimates $15-40k, unverified).
- **Against it:** the base is the hardest part of an install and the likeliest support call; LoRa range on panhandle
  ground is unmeasured, so bases per ranch are unknown. Openpasture went cellular (nRF9151).
- **Industry:** base: Halter, Vence ($10,000 base), Gallagher base variant ($5,500 a station). Cellular: Gallagher's
  variant, OpenCollar, Nofence (I believe; unchecked). Figures: NDSU Feb 2026 via PR #79.
- **Settles it:** OPEN (test) range with two Wio L1s; OPEN (specialist) certification cost.

## 2. Brain board
- **Lean:** Wio Tracker L1 Lite ($28.90, Seeed 2026-11-27) for the bench and first pilots only; the product is our
  own board around a pre-certified radio module. PROPOSED (Claude).
- **Why:** Zephyr support exists (our firmware builds for it); all three radios on one board. But it lacks an IMU,
  a loud buzzer, a solar input above 5-6 V and latching connectors: every add-on is a wire a cow shakes all day.
- **Alternatives:** RAK WisBlock (certified module, clip-in GPS/IMU/charger; ~$50-70 est), Heltec Wireless Tracker
  (ESP32 sleeps worse), our own board, nRF9151 cellular.
- **Who designs the custom board:** not decided (owner). Nothing needs it before the bench tests.
- **Settles it:** OPEN (specialist) whether a certified module keeps the collar on the lighter FCC path.

## 3. Power
- **Lean:** solar stays: gathering cattle to swap batteries is a no (LEANING, owner: "lean more to no ... we still need
  solar"). Two 18650 Li-ion (~22 Wh) + Voltaic P123 (0.6 W, 66 x 66 mm) for now. PROPOSED (Claude).
- **Against it:** 22 Wh is a third of Nofence's 72 Wh; my 39-142 mAh/day budget is paper only. Li-ion must not charge
  above ~45 °C or below 0 °C (typical cell datasheets): Texas summers and panhandle winters both cross that, and the
  L1's charger may not watch cell temperature (unchecked). LiFePO4 (openpasture's pick) tolerates heat but can't use
  the L1's charger. The P123's 7.0-7.3 V open circuit exceeds the L1's "max 6v" charger. The 5-year quote leaves out
  battery replacement.
- **Next size up:** P124 (1.2 W, 113 x 66 mm) needs a longer top unit.
- **Settles it:** OPEN (test) real draw on an L1 with an INA219; a ~$10 temperature logger in a light-grey box in the
  sun. Chemistry then: PROPOSED (Claude) to recommend, owner to approve (it changes the board).

## 4. GNSS
- **Lean:** the L76K on the L1 now; a single-band chip (L76K or u-blox MAX-M10S) is likely enough for the product.
  PROPOSED (Claude).
- **Why:** a wider warning zone is fine: "a strip is fine" (LEANING, owner) over false beeps. That removes the need
  for dual-band (MAX-F10S) at launch.
- **Against it:** the antenna (>= 25 x 25 mm patch on a 50-70 mm ground plane, facing up) likely matters more than
  the chip, and it only faces up if the collar rides upright. The firmware sleeps the GPS hard (GPS is ~77 % of the
  paper power budget), so **time to fix after sleep** is the critical unknown. Walk the fence measures the phone, not
  the L76K.
- **Settles it:** OPEN (test) an L1 in the pocket during a phone walk, both tracks against photo-tapped corners.

## 5. The physical collar
- **Lean:** everything on top, plain steel counterweight below, bought strap; strap mount on OpenCollar's standard;
  print first (owner has an Ender S1 Pro, open frame, HTPLA Pro), MJF PA12 for the first 100-500, moulds only after
  ~800-3,000 collars ($10-40k tooling vs ~$13 saved each, openpasture's figures). PROPOSED (Claude).
- **Why:** no harness to chew or snag; a rancher repairs it with four screws.
- **Against it:** steel is 290 g of dead weight; if the bench shows Nofence-sized energy is needed, the battery-as-
  counterweight layout (cable along the strap) wins. The v0 CAD has a flat underside on a round neck and sharp top
  edges: both to fix (saddle, rounding). HTPLA is for fit tests only (creeps in sun); PETG for longer outdoor tests.
- **Settles it:** OPEN (test) a dummy collar on a cow for a week (rides, rotates, rubs); submersion of a printed
  box (porous PA12 vs an O-ring). OPEN (test + specialist) breakaway force: welfare.

## 6. Repair and support
- The base is the support load. Firmware is updated over USB only today: a post-sale bug fix means catching cattle.
  Over-the-air firmware is possible (nRF52840) but risky on a device that pulses. Owner's call eventually; specialist
  review before any pulse ships.

## 7. Business
- **Lean:** "fence or nothing" (LEANING, owner): no tracking-only first product; pilots stay free until the pulse
  stage is designed, measured and independently validated. So the **pulse stage is the business's critical path**.
- **Costs:** ~$99 a collar finished at ~100 (13 of 15 BOM lines estimates), pulse stage not included. The quote leaves
  out certification: at ~$100 margin, the first 100-300 collars only pay an FCC bill of $10-30k (openpasture's figure).
  OPEN (specialist) a lab quote, and whether modules, kits or pilots lighten it.
- **Why a rancher picks us:** lower 5-year cost, no required subscription, owns system and data, works offline,
  repairable. **Why not:** unproven, no dealer, no pulse yet.

## Cheapest tests that settle the most
1. Walk the fence (phone, $0): warning-zone width on real ground.
2. Temperature logger in a light-grey box in sun (~$10): Li-ion or LiFePO4.
3. Dummy collar on a cow for a week (HTPLA + steel): ride, rotation, rubbing.
4. Two Wio L1s ($58): real draw, GPS fix time after sleep, LoRa range.
5. Specialists later: certification quote; welfare validation of the pulse.

## 8. The pulse stage (later the same day, with ChatGPT reviewing)
Reasoning, not rulings. The owner's actual calls from this discussion are recorded where they belong: 1 J stored
(#113), slower current-limited charging and the rev A bench board (`hardware/stimulus/STATE.md`). Everything below is
tentative. **ChatGPT (independent reviewer)** marks its ideas; nothing here is the owner's unless it says so.
- **What the owner said:** 1 J stored, caps swapped up or down from there; a visible spark is enough bench evidence;
  firmware limits are enough (no hardware rate limit); no welfare trial (the "independent validation" wording was
  ChatGPT's); enclosure, strap and electrodes wait for real hardware; reliable, slower charge over a fast one.
- **Evidence kept apart:** a spark (works), electrical characterisation (needs a scope), fault behaviour (only the
  faults tested), field performance (cows). None proves another. (ChatGPT and Claude agreed.)
- **Three kinds of failure** (ChatGPT): containment (she crossed), equipment (the collar or network didn't work),
  conditioning (it worked, she didn't respond). The app half-sorts these today by accident (escape alerts, fault and
  stale-GPS alerts, the training card). PROPOSED, not built.
- **Equipment accountability:** a nightly self-test (charge a little, check, drain) reports "pulse electronics OK";
  a current sense on the electrode side might report "current flowed" (OPEN (test): hypothesis). Never claim "the cow
  received it". PROPOSED (Claude), tempered by ChatGPT.
- **Panic vs pushing:** the firmware can't tell a frightened run from a deliberate push; there's a minimum speed for
  "heading out" but no maximum. ChatGPT: running isn't panic, so no speed cutoff without understanding it. OPEN
  (owner): how he'd want the two handled, from his livestock experience. Also OPEN (owner): could a virtual fence ever be
  a ranch's outside boundary? `SPEC.md:98` says keep a physical perimeter, provenance not recorded.
- **Conditioning records** (Claude, ChatGPT): telling a rancher about his cattle, not only where they are; competing
  explanations (GPS error, faults, herd pressure, water) must be ruled out first. A question for ranchers.
- **A separate pulse module** (Claude; ChatGPT: bigger than the topology): electrically neutral already (power, ARM,
  FIRE, cap voltage). For: repairs, collar generations. Against: an extra sealed connector, cost. Physical interface not
  decided (owner: waits for hardware).
- **OpenPasture:** OpenCollar has a LoRa "Starling" collar and a "Protocol v2 draft for LoRa-first herds" (checked
  2026-12-08), so LoRa isn't what sets us apart. Compatible products in one open ecosystem (ChatGPT) is an idea, not a
  plan; a read-only protocol comparison is the first step.
- **Reusable parts:** let modularity come from real reuse, not from maintaining speculative interfaces (agreed).
