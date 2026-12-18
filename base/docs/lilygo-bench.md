# LILYGO T-SIM7670G S3: band check, then bench

2026-12-16. The role is the owner's choice (#144): one board, for the bench, bought after the band check. The remote base's
final board stays open. The steps and limits below are PROPOSED (Claude), set before any result so a weak one can't be argued
into a pass. Firmware, wiring and build: [firmware/base_esp32](../../firmware/base_esp32/README.md).

## 1. Band check at the pasture (before buying)
At each likely base spot, with Wi-Fi off and the phone locked to LTE, write down carrier, band and RSRP. Samsung: dial
`*#0011#`. Other Android phones: an app such as CellMapper. Try a second carrier's phone if one is around.

| Spot | Carrier | Band | RSRP (dBm) | Note |
|---|---|---|---|---|
| | | | | |

- **Buy:** any spot shows band 2, 4, 5, 12, 13, 25, 26 or 66 (the US bands LILYGO lists).
- **Don't buy for that site:** only band 71 or 14 from every carrier. Look at another modem instead.
- A phone only screens. It may pick a different band than this modem, and the carrier must also accept the modem's IMEI.

## 2. What to buy, if it passes
- One **T-SIM7670G S3, H707, 16 MB flash / 8 MB PSRAM** (listed $36.02 before shipping). Not the "S3 Standard" H802: its
  pins differ.
- A 5 V supply good for at least 2 A, an LTE antenna if none is in the box, and a SIM for the carrier that passed.
- The INA219 and cells in the [collar bench plan](../../docs/research/collar-energy/bench-and-range-plan.md) are not ordered
  yet; the INA219 also serves step 5 here.

## 3. Order of work
There is one T096, so the Pi base goes first: radio and agent get proven on the simpler host. Then the same T096 moves here.

## 4. Function and recovery
| # | Do | Pass |
|---|---|---|
| 1 | Power the T096 first, then the LILYGO; then the other way round | radio and engine both connect, each order |
| 2 | Send a full fence to a collar and get its confirmation, on Wi-Fi, then on LTE | delivered and confirmed on both |
| 3 | Turn Wi-Fi off with both links set up | reports continue on LTE with nobody touching it |
| 4 | Unplug the internet for a day, then restore it | every event arrives exactly once |
| 5 | Pull the SIM or antenna for an hour, put it back | back online by itself |
| 6 | Block the engine's address with LTE still up | modem reset at 30 min, board restart at 6 h, back by itself once unblocked |
| 7 | Unplug the T096's UART | app alert in about 5 min; waiting fence delivered after replugging |
| 8 | Pull power 50 times under load | no lost or repeated event, always restarts |
| 9 | Signed update: a good one, one cut off midway, one broken on purpose | good one stays, the others end on the old version |

## 5. Power
Measure the whole base (LILYGO + T096) at its 5 V input: the average over 24 h, and whether it resets while attaching on weak
signal. Use the longest cable planned for a site. The INA219's shunt drops about 0.2 V at 2 A, so repeat the attach test
without it.

| Result | Means |
|---|---|
| 1 W or less on average | solar is practical: about a 15 W panel and 90 Wh of battery by the rule in [remote-base-solar-recovery.md](remote-base-solar-recovery.md) |
| 1-3 W | powered sites; solar only with a larger kit |
| Over 3 W | little gained over a Pi: reconsider |
| Any reset during attach on a good supply | fails until fixed |

## 6. After the bench
- **All pass:** run it for 30 days at a remote site, counting visits, gaps, data and support minutes. Then choose the board.
- **Modem, band or power fails:** try Walter. It is also an ESP32-S3, so most of the code should carry over (INFERRED); the
  modem part is new work and LTE-M coverage needs its own check.
- **The ESP32 itself fails:** Pi + LTE router, as in [managed-cellular-base.md](managed-cellular-base.md).

## Compare the same pasture over five years

Proposed by Codex, December 18, 2026. [LILYGO lists the S3 modem as LTE Cat 1](https://wiki.lilygo.cc/products/t-sim-series/t-sim7670g-s3/).
Keep LTE-M as a separate candidate until an exact module, service plan and field result exist.
A Pi can use a Cat 1 modem too. To isolate the host, compare on the same operator and antenna site,
then compare the complete installed options that actually work.

```sh
mkdir -p runs
python -m tools.site_cost --template > runs/sites.json
# Fill the private copy, including head count.
python -m tools.site_cost runs/sites.json
```

Keep one option per hardware, site layout and tariff. Duplicate options under new names as needed.
Use the same herd and time period. Fill every cost, including explicit zeros.

- **Per station** enter installed cost including activation, power, radio, mounts, travel and labor.
  Use the station count needed to cover the same paddocks. Enter the monthly line price, included MB,
  billed decimal MB each month, overage per MB and other monthly costs such as power and support.
  Use the carrier bill including retransmissions and updates. For a pooled or tiered tariff enter
  the effective average line cost for the scenario and zero overage. Rerun for a busy month.
- **Per ranch** enter total expected service trips over the term. Use a fully loaded cost per visit.
  The default $400 matches the managed quote example. Do not also count the same trips in monthly costs.
  Compare the one-extra-visit result. Hardware savings of $300 disappear with one additional $400 visit.
- Set **site_verified** only after coverage, command delivery, power recovery and outage catch-up pass
  at that site. Record the evidence beside the private worksheet. Missing costs stay missing.
  Comparison covers backhaul alone. Carry the selected costs into the managed quote once.

The [embedded sync](../../firmware/base_agent/include/base/engine.hpp) schedules idle uploads and
polls every 15 seconds. At nominal cadence that is 345,600 exchanges in 30 days. An illustrative
500 MB bucket allows about 1,447 bytes per exchange before additional traffic. At 2,000 bytes per
exchange that is 691.2 MB. A hypothetical $1 line plus $0.03 per MB with zero included costs $21.74
per month, or $704.16 more over 60 months than a compatible $10 flat line. Neither is a current bid.
Check actual portal usage against the [Pi meter](pi-cellular-pilot.md) and the embedded HTTP counters.
The Pi uses a WebSocket for updates. Do not apply the polling estimate to it or infer usage from radio category.

Check the arithmetic with `python -m pytest tests/test_site_cost.py`.
