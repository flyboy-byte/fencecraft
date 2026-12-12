# Cellular base, manufacturing and OpenCollar reuse (2026-12-12)

> **RESEARCH, not a plan.** Nothing decided, ordered or built; no outreach. Rows 3-5 of the owner's priority table (#142):
> embedded cellular base and manufacturing/integration (high), OpenCollar reuse (moderate-high). Builds on
> `base/docs/shared-cellular-backhaul.md`, `base/docs/remote-base-solar-recovery.md` (Codex) and
> `smaller-power-and-packaging-2026-12-12.md`. PROPOSED (Claude).

## 1. Embedded cellular base: the base becomes a collar without GPS or pulse
Today's reference base is a Pi running the agent with a Wio radio on USB, plus an uplink (#136). Codex's power study puts a
5-8 W box at 75-150 W of panel and 450-720 Wh of battery at a solar mast.

**The embedded alternative:** nRF52840 + SX1262 + an LTE-M modem, running `op::BaseRadio` (already C++ in the core, built
for Linux as `libopbase`) on the MCU and posting batches to the engine. Power, INFERRED from datasheet-class figures:
SX1262 in continuous receive ~5 mA, modem mostly in eDRX idle with short uploads, so roughly 10-20 mA at 3.7 V,
**~0.05-0.1 W, about 50-100 × less than the Pi box.** On Codex's sizing rule (1 W → ~15 W panel, ~90 Wh) that is a
1-2 W panel and a few Wh: **one 18650 and a collar-size panel, on a fence post.**

| | Pi + Wio + LTE router | Embedded base |
|---|---|---|
| Power at the mast | 5-8 W (Codex, calculated) | ~0.05-0.1 W (INFERRED) |
| Solar kit | 75-150 W panel, 450-720 Wh | collar-class panel and cell |
| Outage behaviour | local engine and SQLite keep working | frames queue in flash; app needs the internet |
| Engine | on the Pi at the base | hosted: a VPS, or a Pi at the house (still self-hostable) |
| Data | ~87-162 MB/month as JSON (Codex) | batched binary frames, ~17 MB/month at 100 collars (INFERRED: 14,400 × ~40 B/day) |

- **Off-the-shelf prototype exists:** RAK Link.ONE (RAK10715): nRF52840 + SX1262 + Quectel BG77 (LTE-M/NB-IoT), US915,
  $56 bare, $107 with an IP65 100 × 75 × 38 mm box and a 3,200 mAh cell
  ([RAK store](https://store.rakwireless.com/products/link-one-lte-m-nb-iot-lorawan-device-based-on-nrf52840-sx1262-and-bg77-arduino-ide-compatible)).
  Same MCU and radio as the Wio, so `firmware/base_l1/` should port; a BG77 driver in Zephyr is unchecked. Buying it: owner.
- **What it costs us:** three days of queue at 100 collars is ~1.7 MB of raw frames, more than the nRF52840's 1 MB flash:
  add a QSPI flash. The agent's "ACK only after a durable commit" rule moves into firmware. The ranch key lives on the MCU.
- **Audit 2026-12-12 (Claude): self-hosting gets harder.** Today the engine runs beside the radio at the base. An
  embedded base posts over LTE, so a self-hosted engine (a Pi at the house) must be reachable from the internet: an
  open port or a tunnel, with its own security cost. A hosted engine avoids that but puts the app behind our server.
  Containment is unaffected either way: fences run on the collar (#4). Decide which before buying a Link.ONE.
- **Doesn't change the collar** (#136 stands): it shrinks the base, not the collar.
- **To confirm:** LTE-M signal at mast height on the owner's pastures (already PLAN Next item 5, phone locked to LTE);
  whole-box current of a Link.ONE in receive with the modem in eDRX; downlink delay from server to collar.

## 2. Manufacturing and component integration
**Today's collar is four sourced assemblies:** a bought Wio, the v1 pulse board (JLC), T2 (no part), cells and panel in a
printed shell, wired by hand between inferred Wio pads (02, 29, 09, 10).

**One carrier board (after #139's measurements, not before):**
| Block | Part (candidate) | What it removes |
|---|---|---|
| MCU + LoRa | RAK4630 module, 15 × 23 × 3 mm, FCC/ISED/CE certificates listed ([RAK](https://docs.rakwireless.com/product-categories/wisduo/rak4630-module/datasheet/)) | the Wio, the board-to-board wires, the pad guesswork |
| GNSS | u-blox MAX-M10S | the L76K's ~41 mA (power note) |
| Charger | a charger rated for the panel's 7.3 V open circuit (OpenCollar uses a bq24074) | the Wio's 5 V input clamp (#103 F1) |
| Motion | accelerometer on board | the Grove add-on; enables the still-gate |
| Pulse | v1 circuit with a ceramic store (shrink note #2) | the two hand-soldered film caps |
Bench header J2 and the charged lamp go (already planned for the collar version). Left by hand: T2 and the cell leads.

- **T2 is the manufacturing long pole.** The one custom part: a winding house needs a spec (from #137's energiser
  measurement), a sample, NRE and a minimum order. Pot T2 alone; potting the whole unit kills repair (buy-once, repairable).
- **Test per unit:** a pogo-pin fixture plus a firmware self-test: charge to the lowest level, read VCAP, dump; a GNSS fix;
  a LoRa round trip to a test base; one pulse into a dummy load.
- **Certification** is parked while personal/friends only (AGENTS baseline). Certified modules help later, but the finished
  collar still needs its own unintentional-emitter testing.
- **To confirm:** quotes (JLC assembly with the RAK4630 and M10 placed; one T2 winding house), and the first Wio + v1
  bench build's real wiring and fit problems, which tell us what the carrier must fix.

## 3. OpenCollar reuse
**Their collar** (`competitor-openpasture-2026-12-01.md`): nRF9151 LTE-M, **u-blox MAX-M10S**, IMU, **bq24074 charger**, 2 × 1.2 W
panels, 2 × 26650 LiFePO4, 170 × 126 × 55 mm, arched underside, no pulse. Firmware Zephyr / nRF Connect SDK.

| What | Use to us | Licence note |
|---|---|---|
| MAX-M10S driver, configuration and power scheduling (Zephyr) | The receiver our power note points to, on our RTOS | Apache-2.0 per `sim/docs/gap.md`; `prior-art-github.md` reports AGPL for openpasture.dev. **Check each file's header before copying** |
| bq24074 charger circuit | The solar charge path the Wio lacks | CERN-OHL-W-2.0 hardware: reuse keeps their notice; changes to their files are shared under it |
| Strap standard, clamp bars, arched underside (R 300 mm) | Already our strap interface; the arch answers our "base sits on a crest" | Dimensions are facts; copying CAD files brings CERN-OHL-W |
| Their measured power budget | The comparison we lack for M10 in a real collar | Needs contact: owner only |
| Their size | Evidence that cellular in the collar costs volume (2 × 26650 and 2.4 W of panel) | |

Apache-2.0 code can come into our GPL-3.0 repo; our GPL code can't go into theirs unless they relicense it. Not reusable:
their pulse (none), their LTE collar link (#136 chose LoRa).

## Where this points
1. The receiver swap (power note) and OpenCollar's M10 + bq24074 work point the same way: read their schematic and driver
   before designing our carrier.
2. An embedded base is the cheapest big win at the mast. A Link.ONE on the bench answers it (owner's buy).
3. The carrier board waits for the first Wio and v1 measurements; T2's spec waits for the energiser.
