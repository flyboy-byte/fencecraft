# Base station: power and uptime scope (2026-11-27)

Status: **PROPOSED** (Claude). Scoping only: it marks the area, what is unknown and where to get it. It designs nothing and changes
no rule. Figures marked *(est.)* are my arithmetic from sourced numbers and assumed sun hours.

**Why this item:** the base is the one box every collar depends on for visibility, and SPEC.md lists "is there power where the antenna
goes, or does it need solar" as open. The repo's power line covers the Pi and radio but not the box's internet link, which turns out to be the big load.

## 1. What the repo has now
- Base = Pi 4 + base radio + USB SSD, about 3 to 5 W continuous (inferred); "PoE or mains. Solar would need roughly a 100 W panel and a big battery (not recommended)" (`electrical-architecture.md` section 7).
- Antenna on a mast, 2 to 5 km planning range, weatherproof box with surge arrester and grounding (`hardware-architecture.md`, `ROADMAP.md`).
- Uplink options named: home internet, Starlink or LTE (AGENTS.md). Nothing sizes the uplink's power.
- If the base is down: collars keep fencing, cueing, logging and queueing alerts (`system-integration.md`); gap filled from collar queues on reconnect.
- Backups: nightly dump script in `deploy/`; restore "not tried".
- Not written anywhere: power-loss handling for the Pi, a watchdog, enclosure heat, how long a collar can queue before it overwrites.

## 2. Findings
1. **The uplink dominates the power budget, not the Pi.** Pi 4 idles at about 2.9 W and a Pi 5 at about 3 W; the Raspberry Pi whitepaper puts the Pi 4 minimum at 3 to 4 W.
   A Starlink Mini is rated about 25 W average, 60 W peak in snow-melt mode, and field reports say 20 to 40 W active, about 15 W idle. So a satellite-linked base is roughly
   8 to 10 times the Pi's load. If the ranch has no internet at the mast, the "solar base" question is really a Starlink-on-solar question.
2. **The repo's 100 W solar estimate is large for the Pi alone and small for the Pi plus Starlink** *(est.)*. Using a common sizing rule (panel watts about daily Wh divided by sun hours times 0.7):
   - Pi + radio + SSD at 5 W: 120 Wh/day → about 43 W of panel at 4 sun hours.
   - Pi + radio + SSD + Starlink Mini at about 30 W: about 840 Wh/day → about 300 W of panel and a battery for the night and for cloudy days.
   Sun hours for the Texas / New Mexico sites are not looked up here.
3. **Power-loss damage to storage is the classic Pi failure.** Field write-ups say SD card corruption on power loss is a flash characteristic, not a software bug; the fixes are boot from an SSD, a read-only root with
   a writable data area, and a hardware watchdog. The repo uses a USB SSD for data, but nothing says what the OS boots from, whether root is read-only, or whether a watchdog is on.
4. **The restore path is untested.** The backup script exists; `README` says restore was not tried. For a base that holds the only copy of the ranch's history (if hosted on the Pi), that is a gap.
5. **A hosted-server design changes the picture.** Under the "Pi at the ranch + cloud engine" option the Pi only buffers; under "everything on the Pi" it holds the data. Which one decides how much the Pi's storage and uptime matter (`system-integration.md`).

## 3. Info still missing, and where to get it
| Unknown | Why it matters | Where to get it |
|---|---|---|
| Is there mains power or PoE at the antenna site, and how far from the house | Decides solar or not | The owner's site visit; the first real ranch |
| Which uplink the ranch will use (home internet, LTE, Starlink) | Sets the load by 8 to 10 times | Per-ranch survey; LTE router and modem draw not looked up here |
| Real draw of the actual base (Pi + base radio + SSD + any HAT) in a box | The 3 to 5 W figure is inferred | Bench power meter (T3 style) |
| Sun hours at the chosen sites, winter and summer | Solar sizing | NREL data or a measured logger |
| Enclosure temperature in West Texas / New Mexico sun | Pi 4 throttles or fails when hot; bare Pi 4 reaches about 78 °C under stress in one review | A test box with a logger |
| How long a collar can queue before data is overwritten (event queue is 64 deep; fix ring size not given) | Sets how long a base outage is safe | Firmware spec and sim; the flash size of the chosen board |
| Whether an unplanned reboot of the Pi loses data or leaves the radio link stuck | Uptime | A power-cut test on the bench |

## 4. Suggested order (PROPOSED, none started)
1. Put the three power cases in front of the owner: mains or PoE at the mast, solar for Pi only with a separate internet source, and solar plus Starlink (the large case).
2. Bench-measure the real base box and log it.
3. Decide root-on-SSD, read-only root and a watchdog as a deployment checklist item before any ranch install.
4. Try a restore from `backup.sh` once, then note the result.

## Out of scope here
Choosing parts or brands, the uplink service plan, solar installation, and any change to fence or pulse rules.

## Sources
Raspberry Pi thermal and power whitepaper: https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-010139-WP-1-Use-case-specific%20thermal%20performance%20of%20Raspberry%20Pi%20SBCs.pdf ·
Pi power table (2026): https://raspberry.tips/en/raspberrypi-tutorials/raspberry-pi-power-consumption-update-2026-all-models-compared · https://raspberry.tips/?p=9083 ·
Pi 4 vs Pi 5 heat and idle: https://bret.dk/?p=7614 ·
Starlink Mini power: https://www.rvmobileinternet.com/elon-teases-starlink-mini-details-cheaper-hardware-and-subscription-cost/ · https://www.4wdtalk.com/?p=31060 · https://www.ecoflow.com/us/blog/starlink-mini-power-consumption ·
Solar sizing rule: https://udpwr.com/blogs/portable-power-station-knowledge/how-much-power-does-starlink-use ·
Pi in the field: https://dev.to/ranaweerasupun/deploying-production-systems-on-raspberry-pi-lessons-from-the-field-1i4k · https://mender.io/blog/raspberry-pi-in-production · https://pip-assets.raspberrypi.com/categories/685-app-notes-guides-whitepapers/documents/RP-003610-WP-2-Making%20a%20more%20resilient%20file%20system.pdf ·
In the repo: `docs/design/electrical-architecture.md`, `docs/design/hardware-architecture.md`, `docs/design/system-integration.md`, `docs/design/firmware-spec.md`, `deploy/README.md`, `SPEC.md`.

## Research pass 2 (2026-11-27): conflicts in the power numbers, and one missing item
- **Pi idle figures disagree between sources (REP).** The Raspberry Pi whitepaper lists a Pi 4 minimum of 3 to 4 W and a Pi 5 at 4 to 5 W. One 2026 table says Pi 4 idles at about 2.7 to 2.9 W and Pi 5 at about 3 W headless; a second article by the same site gives Pi 4 idle as about 1.0 W and Pi 5 about 2.7 W. Jeff Geerling measured a Pi 5 at 1.8 W idle on the official supply and up to 3 W on another supply; a forum user reports about 4 W. The spread is 1 to 4 W for the same board. **Use the repo's 3 to 5 W planning number only until the real box is metered.**
- **Load figures (REP):** Pi 4 about 6.4 to 7 W and Pi 5 up to 8.8 W under full CPU load in different tests; Pi 5 up to about 16 W with a USB SSD and video. A base that runs the engine, Postgres and the PWA is somewhere between idle and load; nobody has measured it (INF).
- **Missing item: the Pi 4 has no real-time clock; the Pi 5 does (with a coin cell) (REP).** After a power cut with no internet, a Pi 4 base does not know the time until the network returns. If the base is ever the source of collar time (see the slot-timing scope), this matters; Starlink or home internet normally gives NTP, a dead uplink does not.

Additional unknown: whether the base needs its own GNSS time source for collar time, which would add a part and a cable.

Pass 2 sources: https://raspberry.tips/en/raspberrypi-einsteiger/raspberry-pi-5-vs-pi-4-comparison-upgrade · https://raspberry.tips/en/faq/raspberry-pi-power-consumption-update-2026-all-models-compared · https://www.jeffgeerling.com/blog/2023/answering-some-questions-about-raspberry-pi-5/ · https://forums.pimoroni.com/t/pi-5-power-consumption/23959 · https://hn.nuxt.dev/item/46745922 · https://www.tomshardware.com/raspberry-pi/how-to-reduce-raspberry-pi-5-4-standby-power-consumption
