# Base options and deployment: start here

Updated 2026-12-16. **One thing here is decided:** the LILYGO T-SIM7670G S3 is the bench board for an LTE base, bought after a
band check at the pasture (#144, [bench plan](lilygo-bench.md)). The final remote board is open, and so is the rest. This page pulls the base research together for later
decisions, pilots, pricing and code; the linked pages hold the detail. The agents' rankings in them are PROPOSED, not the
owner's picks.

**Why it matters** (owner, 2026-12-15): "if i have a collar that is reliable but no way to reliably deploy it and trust
it, then its a joke."

**What a dead base costs:** the collar keeps fencing with the last fence it holds (#4). The rancher loses locations,
alerts and fence moves until the base is back.

For the alternative with no ranch base, see [direct LTE collar migration and comparison](direct-lte.md).

## Sites
| Site | Internet | Fits best so far |
|---|---|---|
| House or barn, e.g. the owner's | broadband or Starlink | Pi + USB base radio (Wio or T096). Owner: works well as the target here |
| Powered well or barn, far from the house | LTE, or a 5 GHz link to the house | open: Pi + LTE router, or an ESP32 board with LTE |
| No mains, no internet | LTE on solar | open: power decides it, and nothing has been measured |
| No usable internet anywhere on the ranch | none | a local engine and app on the ranch; not built as a product |

## Boards
| | Pi + Wio/T096 | LILYGO T-SIM7670G S3 | Walter | RAK Link.ONE |
|---|---|---|---|---|
| Processor | Linux | ESP32-S3, 8 MB PSRAM | ESP32-S3 | nRF52840, 256 KB RAM |
| LoRa | radio board on USB | none: T096 on a UART (built), or LILYGO's SX1262 shield (no driver yet) | none: external radio on a UART | on the board |
| Uplink | Ethernet, Wi-Fi, any LTE router | Wi-Fi and LTE Cat-1 | LTE-M / NB-IoT (a Cat-1 bis version exists) | LTE-M / NB-IoT |
| Price before radio, box, power | $67.50 listed | $36 listed | ~$80 (owner) | $56 bare, $107 boxed with a cell |
| Our software | runs against the simulator | builds (`firmware/base_esp32/`) | none; also an ESP32-S3, so much of the LILYGO port should carry over (INFERRED) | none |
| Main doubt | power draw (5-8 W box, calculated), SD card | no LTE band 71; power not measured | price, LTE-M coverage | RAM |

- **Link.ONE RAM:** the closest build we have (RAK5010, same processor) uses 70% of RAM for 128 collars, without HTTPS
  and without the radio code a one-board base must add. The owner's read: not enough RAM.
- **Why a separate radio board helps:** it owns the collar's 1 s reply timing and the keys, so a busy modem can't make it
  miss a window. It also lets the same radio work with any host.
- **Nothing has run on hardware**, the Pi included. The T096 and a Wio are ordered; no host board is.

## Reaching the cows and the internet
- **Raise the antenna first,** then a second base; relays last. Choose the base's place by two-way LoRa coverage, then
  find internet for that place.
- **Two LoRa relays break fence downloads today.** In the timing model a short ACK gets through and a full fence misses
  the collar's window. Test any route with a whole fence and its confirmation. Fixing it needs new base timing and a
  bigger frame. [Relay study](repeater-scope.md), `tools/relay_timing.py`
- **Two miles to the house:** a commercial 5 GHz pair is ~$275 of material and needs a clear path: ~3.9 m of clearance at the
  midpoint on top of terrain and trees. [Two-mile link](two-mile-ranch-backhaul.md), `tools/bridge_path.py`
- **LTE band decides the modem.** Find the carrier and band at the mast before buying for a site. Band 71 (rural
  T-Mobile) rules out the SIM7670G. [LTE base](managed-cellular-base.md)
- **Data:** priced at 500 MB a month, one base is ~$5-16 a month by carrier. Not measured on a SIM. Reusing connections cut
  idle traffic 41% in one short lab run. [Pi pilot](pi-cellular-pilot.md), `tools/base_wan_meter.py`

## What can take a remote base down
"Built" means in the code, not proven on a board.
| Failure | Pi agent | ESP32 base | Test before trusting it |
|---|---|---|---|
| Internet drops | reports kept on disk | reports kept in flash, about a day of routine reports at 100 collars | cut it for a day, then count every event |
| Power cut | kept on disk; SD wear and corruption untested | written to survive a cut at any write (host tests) | pull power 50 times under load |
| Software hangs | [Pi agent supervisor](../README.md#a-pi-agent-that-stops-responding) watches the event loop. Host watchdog unverified | watchdog 60 s, stuck request 5 min | force a hang |
| Modem stops answering | depends on the router | reset pin, retried for good | weak signal, SIM pulled, tower lost |
| Connected, but the engine is unreachable | retries | Wi-Fi falls back to LTE; modem reset at 30 min, restart at 6 h | block the engine's address |
| Supply dips while the modem transmits | Pi supply limits | vendor asks for 5 V, 2 A peak | lowest battery, longest cable |
| Bad update | by hand | signed, two slots, rolls back if no contact in 15 min | ship a broken one on purpose |
| Radio board hangs or comes unplugged | app alert | its own watchdog; pinged, app alert after about 5 min | unplug it |
| Nobody notices | app alert after 3 min without the base | the same engine alert | turn it off and time the phone |
| Heat, cold, water, lightning, cattle | not tested | not tested | a season outside |

## What would settle it, cheapest first
1. **Signal:** carrier, band and strength at the likely mast spots (a phone screens it; the real modem settles it).
2. **LoRa range:** the range day in the [bench plan](../../docs/research/collar-energy/bench-and-range-plan.md), Wio and T096.
3. **Pi + T096 at the house:** the first real base. Run it for weeks; log every restart and gap.
4. **The LILYGO + T096 on the bench**, if step 1 passes: [lilygo-bench.md](lilygo-bench.md).
5. **One remote site, 30 days unattended.** Count visits, gaps, data and minutes of support.

## For the business
Support time and site visits decide the service's margin more than the board's price. In the pricing model, 30 minutes more
support a month turns a 30-head ranch's service from +$27 to -$3. All inputs are guesses until a real site.
[Managed ranch economics](../../docs/business/managed-ranch-economics.md), `tools/ranch_quote.py`

## Questions worth an outside agent
The first and last are jobs OW-2 and OW-10 in [docs/outside-work.md](../../docs/outside-work.md).
- Attack the failure table: what is missing, and which "built" claims are wrong?
- Walter vs LILYGO vs another LTE board on certification, supply life, bands and recovery in the field.
- The SX1262 shield on an ESP32 under TLS and flash writes: can it hold the 1 s reply window?
- Whole-box power for an ESP32 + T096 that listens all day, and the panel and battery it needs in January.
How to write one up: [docs/audits/README.md](../../docs/audits/README.md#7-research-prs).
