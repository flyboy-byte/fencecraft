# LoRa network: scope check against existing designs, and a sensor-network idea (2026-11-27)

Status: **PROPOSED** (Claude) for the review and gaps; the sensor idea in section 5 is the **owner's** (LEANING, decision #63).
Nothing here changes a design rule. Sources at the end are claims from vendors, standards bodies and community write-ups.

## 1. What is built vs what is designed (checked in the repo)
- **Built, tested in simulation:** star link: slotted uplinks, acks, burst fence download, base radio over USB. 42 firmware tests pass (2026-12-02).
- **Not built:** repeater mode. `F_REPEATED` exists in `proto.hpp` but nothing sets or reads it; `base_radio.cpp` writes a "via repeater"
  byte as 0. The simulator has no repeater hop, though `sim/docs/simulator.md` plans one.
- **Not specified:** `protocol-spec.md` has three lines on repeaters (section 1) and nothing on forwarding.
- **Not run:** the real-radio range test (T5 in `phase1-bench-plan.md`). No board code exists (#51 open).

## 2. How existing designs do it
| Design | Topology | Fits herd collars? |
|---|---|---|
| **LoRaWAN** | star of stars, gateways to a network server, single wireless hop | Closest match to ours. Halter, Vence and Gallagher's base-station version use LoRa/LoRaWAN towers |
| **LoRaWAN Relay (TS011-1.0.0)** | optional one-hop extender for gaps in gateway coverage; the relay is itself a Class A end device, one relay serves up to 16 devices, gateways need no change | The standard version of our "1 to 2 repeater hops". Worth reading before specifying ours |
| **Meshtastic** | managed flood, hop limit 3 to 7; next-hop routing only for direct messages since 2.6, broadcasts still flood | Rejected in #22; the reasons still hold |
| **MeshCore** | flood once to find a path, then source-route through dedicated repeaters; clients never repeat; up to 64 hops | Nearer our "repeaters only" idea than Meshtastic, but built for messaging |
| **Nofence HerdNet** | Bluetooth LE collar-to-collar; one connected collar passes updates to the others | Solves a different problem (collars with no cell signal); short range |

**Verdict:** the scope (a star plus a few fixed repeaters, no flooding) matches how the LoRa-based vendors deploy. Nothing in current mesh designs says
a herd needs a general mesh. Fence logic and the stored fence stay on the collar, so a gap in coverage loses reports, not containment (NRCS says the
same of the commercial systems).

## 3. Gaps to specify before any repeater hardware is bought (PROPOSED)
1. **Forwarding rules:** what a repeater forwards, in which direction, and what `F_REPEATED` means.
2. **Loops and duplicates:** how a repeater avoids re-sending its own or a repeated frame; counter and replay handling when a frame arrives twice.
3. **Window timing:** the collar listens 500 ms starting 1 s after its uplink. Collar to repeater to base and back must fit, or the window must move.
4. **Acks and beacons:** do repeaters relay acks, the `more` burst for fences, and TIME_BEACON.
5. **Collisions:** repeaters share the airtime; SPEC.md already estimates about 2.8% channel use with one hop. Needs a slot plan.
6. **Power:** a repeater listens all day, unlike a collar. Budget it on the solar node (hardware-architecture section 8).
7. **Test it in the simulator first:** add the hop to `firmware/sim` and measure delivery and latency with and without it.

## 4. Radio rules to know before choosing parameters (not a legal opinion; regulations are PARKED)
- FCC Part 15.247 allows digital modulation on 902 to 928 MHz with a minimum 6 dB bandwidth of 500 kHz; hopping systems fall under separate channel and dwell-time limits.
- The current default is SF8 / BW250. By the digital-modulation rule above, BW250 would be treated as a hopping system, not a 500 kHz one. The bench plan already tests SF9 / BW500 (T5), which is the clean case.
- LoRaWAN US gateways send downlinks on 500 kHz channels in this mode.
- Before sale, confirm with a test lab or the chip vendor's FCC notes.

## 5. Idea (owner): the network can carry more than collars
Owner, 2026-11-27 (paraphrased): if this becomes a business and ranches get deployed, the LoRa network is already there, star or mesh; sensing
modules for water, remote gate control, rain gauges and similar would then be a short step. The real design is a separate piece of work; he wants it recorded as an idea.
- **It matches what LoRaWAN is used for on ranches:** stock-tank and trough water level, rain gauges (NDSU), gate and fence-voltage sensors and
  valve actuators (Robustel), and out-block water and fence checks (Agriculture Victoria). An Australian trial used four solar LoRaWAN base stations
  for 5 trough sensors, 5 tank sensors, 5 gate sensors and 2 rain gauges (MLA).
- **Airtime is cheap for sensors:** a tank level every 15 minutes is far lighter than a collar report; it would fit inside the current budget.
- **The one-codebase plan already helps:** ROADMAP says one firmware with collar, repeater and base-radio modes; a sensor mode is a fourth.
- **Open questions, not decided:**
  - *Protocol:* our own (sensors must run our firmware) vs also speaking LoRaWAN so off-the-shelf sensors join. Our protocol is deliberately not LoRaWAN (#22), and a single-channel base radio is not a LoRaWAN gateway. Both are Claude readings, to check.
  - *Gate control:* anything that moves a gate must follow the same rule as the pulse: authenticated, within compile-time limits, with the state confirmed back (PROPOSED).
  - *Sensor trade-off:* off-the-shelf sensors are cheap and tested; own-firmware sensors are more work but fit the one authenticated network.
  - *Power and certification:* each new device type needs its own power budget and its own radio testing.
- **Where it sits:** after the collar path (Order 2); no code or spec changes now.

## Sources (read 2026-11-27)
LoRa Alliance TS011-1.0.0 Relay: https://resources.lora-alliance.org/home/ts011-1-0-0-relay · The Things Network on relays: https://www.thethingsnetwork.org/docs/lorawan/lorawan-relay/ ·
Limits of LoRaWAN (star of stars): https://arxiv.org/pdf/1607.08011 ·
Meshtastic managed flood: https://meshtastic.org/blog/why-meshtastic-uses-managed-flood-routing/ · Meshtastic 2.6 next-hop: https://meshtastic.org/blog/meshtastic-2-6-preview/ ·
MeshCore vs Meshtastic: https://xebia.com/blog/meshtastic-to-meshcore/ · https://d-central.tech/meshtastic-vs-meshcore/ ·
Nofence HerdNet: https://www.agtechnavigator.com/Article/2025/09/03/nofence-upgrades-virtual-fencing-tech-to-collar-rural-area-connectivity · https://www.beefmagazine.com/livestock-management/nofence-launches-n3-virtual-fencing-cattle-collar ·
NRCS virtual fence factsheet: https://www.nrcs.usda.gov/sites/default/files/2024-12/NRCS_Virtual%20Fence%20Systems%20for%20Managing%20Livestock_Factsheet_111224.pdf ·
FCC 15.247: https://www.law.cornell.edu/cfr/text/47/15.247 · https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-15/subpart-C/subject-group-ECFR2f2e5828339709e/section-15.247 · Helium FCC notes: https://docs.helium.com/hotspot-makers/fcc-compliance ·
NDSU LoRa for ranching: https://www.ndsu.edu/agriculture/ag-hub/publications/basics-lora-technology-crop-and-livestock-management · MLA Goanna Ag: https://www.mla.com.au/contentassets/c8b28959d9aa41f993e4e15251cf7458/v.dig.2022-goanna-ag-windy-final-report.pdf ·
Robustel: https://robustel.com/?p=28216 · Agriculture Victoria: https://agriculture.vic.gov.au/support-and-resources/funds-grants-programs/on-farm-demonstrations-program/lorawan

## Research pass 2 (2026-11-27): evidence for the sensor-network idea (section 5)
Tags: **DOC** = report/paper/catalogue, **REP** = second-hand, **INF** = Claude's reasoning.

- **Ranch LoRaWAN has been tried in New Mexico (REP).** A 2020 three-month trial on a southwest New Mexico ranch combined 43 GPS trackers on lactating beef cows with a rain gauge and a trough water-level sensor, on a 915 MHz gateway mounted on a feed-mill tower (SRUC and NMSU records). I could not load the full paper, so its coverage, delivery and cost numbers are **not read**; that paper is the nearest real-world precedent for exactly the collar-plus-sensor mix the owner described.
- **What producers value (DOC).** Meat & Livestock Australia's 2023 project on farm sensors over LoRaWAN found the network reliable enough for any IoT sensor but said topography limited coverage from one installation, and that producers rate **water trough and water tank monitoring** as the top value; sensors must survive livestock contact and weather. A Welsh farm case study reports a LoRaWAN system that cut water use by about 30,000 to 50,000 litres a year by finding leaks, and enabled a new tank and trough network on a grazing block.
- **Price anchor for the buy-vs-build question (DOC).** A state AgTech catalogue in New South Wales lists a LoRa trough and tank water-level sensor for **$315.47** (currency not shown; the site is Australian, so likely AUD) and says it avoids a SIM card per device. A Nebraska Extension piece says water monitors usually add a cell or satellite subscription, and camera-based options run $400 to $700. An own-firmware sensor on our network has to beat this on cost or on fitting into one authenticated system (INF).
- **Cost recovery is claimed, not independent (REP).** A South Australian AgTech page for one tank sensor shows 447% and 659% of costs recovered in its two scenarios, using $50 per hour of labour and $0.72 per km of vehicle cost; these are the vendor-side scenarios, not a study.
- **The uses match the owner's list (DOC).** NDSU Extension names stock-tank water level and rainfall among LoRaWAN ranch uses; Agriculture Victoria lists tank and trough water sensors, electric-fence sensors on out-paddocks, weather stations and soil moisture probes; the MLA project also deployed five gate and door sensors.
- **Gate control is the odd one out (INF).** The sources above are all monitoring. No source in this pass covers remote-controlled gates over LoRa; that is an actuator with safety rules, not a sensor, and stays as the note in section 5.

Additional unknowns: the NM trial's numbers; prices and subscription levels for US trough sensors; whether TX/NM ranchers rank sensors above collars (customer discovery, see PR #10).

Pass 2 sources: https://pure.sruc.ac.uk/en/publications/deployment-of-a-lora-wan-near-real-time-precision-ranching-system/ · https://pmc.ncbi.nlm.nih.gov/articles/PMC10451644 · https://mla.com.au/research-and-development/reports/2023/understanding-the-value-of-farm-specific-sensors-with-lorawan · https://www.mla.com.au/contentassets/c8b28959d9aa41f993e4e15251cf7458/v.dig.2022-goanna-ag-windy-final-report.pdf · https://businesswales.gov.wales/farmingconnect/node/13621 · https://www.agtech.dpi.nsw.gov.au/collections/vendor-agtech360/products/lora-water-sensor · https://beef.unl.edu/beefwatch/2024/modern-water-monitoring-technology-ranch · https://pir.sa.gov.au/research/agtech/find_solutions/products/gotank · https://www.ndsu.edu/agriculture/sites/default/files/2022-02/ae1999.pdf · https://agriculture.vic.gov.au/support-and-resources/funds-grants-programs/on-farm-demonstrations-program/lorawan
