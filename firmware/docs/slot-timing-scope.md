# Uplink slots vs the GPS-time dependency (scoping, 2026-11-27)

Status: **PROPOSED** (Claude). Research and gap list only. Tags: **DOC** = datasheet/paper/forum with a source, **REP** = second-hand,
**INF** = Claude's arithmetic or reasoning, **CODE** = read from this repo today.

## 1. What the plan says and what the code does
- **Spec** (`protocol-spec.md` §3): each collar transmits in `slot = hash(collar_id) mod N_SLOTS`, "synced to GPS time", ±200 ms jitter. TIME_BEACON (0x13, 8 B, own key) is "also used when GPS is weak".
- **CODE** (`collar.cpp`): time is `fix_.time_s + (now - fix_.at_ms)/1000`. It is set only from a valid GNSS fix (`have_time_ = true`, never cleared) and extrapolated on the HAL clock. Slots are 500 ms steps over `2 × report_interval` positions plus 0 to 200 ms random, re-hashed every interval. With no time yet, the next uplink is one interval plus 0 to 30 s of jitter.
- **CODE:** `MT_TIME_BEACON` exists as an enum value only; **no code handles it**. Events stamp `time_s` from the same clock, so anything queued before the first fix is stamped **0**.
- Time also drives: the scheduled fence switch (`active_from`), the rolling 24 h pulse window (G9), event timestamps for the welfare log (G14), and the daily counters.

## 2. How much does slotting buy at this scale? (INF, computed)
- One STATUS frame is about 82 ms (protocol-spec §7). 100 collars every 10 min offered load G = 100 × 0.082 / 600 = **0.0137**.
- Unsynchronised (pure ALOHA) success per frame is about e^(-2G) = **97.3%**; so slotting can recover at most about 2.7 points at 100 collars. At 600 collars G = 0.082 and success is about **85%**. Retries and the ack path (alerts retry up to 3 times) already cover this.
- Literature agrees with the shape: slotted ALOHA roughly doubles peak capacity but needs tight sync, and LoRaWAN Class B gets it from gateway beacons (Dossa and Amhoud 2024; arXiv 1809.02234, 1902.09468). Class A, the common mode, is plain ALOHA.
- **Slot width vs time error:** slots are 500 ms apart; a frame is 82 ms. Collar time is whole seconds (`uint32_t time_s`, floor of elapsed ms), and the fix timestamp carries the GNSS serial latency. So two collars can disagree by up to about 1 s or more (INF, from the code), which is two slots. The synchronisation that slotting needs (well under one slot) is not what the code provides. Nothing is wrong at today's load; the point is the benefit is unproven and the dependency is real.

## 3. How good is the collar's clock between fixes?
| Source | Number | Tag |
|---|---|---|
| 32.768 kHz crystal, typical | ±20 ppm is about 1.7 s per day; ±100 ppm about 8.6 s per day; ±250 ppm about 21.6 s per day | DOC (Silicon Labs RTC note) + INF |
| nRF52 RC oscillator (no crystal) | ±500 ppm, and ±3.2% uncalibrated in a newer part's table; ±250 ppm after calibration at constant temperature (within ±0.5 °C, every 8 s) | DOC (Nordic docs) |
| Real LoRa nodes | One STM32WL5 integrated LSE ran about 100 to 120 ppm off in a 2026 forum report; a bare crystal at −20 °C measured about −36 ppm in a bench test | REP |
| Low-cost LoRa devices over 10 h | Drift model 3.6 ppm with about ±11 ms noise | DOC (Chasserat, LAAS) |
| In this repo | Idle fix interval 15 min (`GPS_IDLE_INTERVAL_MS`): at 100 ppm that is 90 ms between corrections, fine; with GPS lost for a day, 8.6 s at 100 ppm | INF |

- **Unconfirmed:** whether the chosen board has a 32.768 kHz crystal wired up and whether the HAL clock keeps counting through deep sleep. Nordic's default low-frequency source is the RC unless the crystal is selected. Check the board and the HAL; this decides whether the numbers above are ±20 or ±3.2%.
- A 3.2% error over 10 min is 19 s (INF); that would put slotted uplinks anywhere.

## 4. How long to get time, and what it costs
- The repo's GNSS part is the Quectel **L76K** on the Wio Tracker L1 (hardware-options.md). I found family numbers for the L76/L76-L only: with AGNSS cold start under 15 s, warm under 5 s, hot under 1 s; without AGNSS cold under 35 s, hot under 1 s; about 19 to 22 mA tracking and 25 to 29 mA acquiring at 3.3 V, 7 µA backup. L76K figures I could not retrieve (the vendor's own spec is a Chinese-language PDF). Treat as unverified for the K.
- Hot start needs the backup domain powered. Quectel's hardware guide says with no backup power the module cold-starts at power-up; a forum answer says tie V_BCKP to VCC if no backup battery is used. **Whether the Wio board powers V_BCKP while the module is switched off is unknown.** If the fix interval is long and the module is fully powered off, every fix is a cold start.
- Reference for the same job on a newer part: u-blox MAX-M10S, 24 to 29 s cold, 1 to 2 s aided/hot, about 25 mW continuous, about 12 to 15 mW in LEAP mode; AssistNow predictive data lasts up to about 35 days and gives 5 to 20 s TTFF (u-blox). That needs a way to upload the data, which our base could provide over LoRa in principle (INF, not designed).
- Generic figure: about 0.5 mAh per cold fix at 30 mA × 60 s vs 0.025 mAh hot (a 2025 developer article, REP, rough).
- **Field fix quality matters more than the datasheet.** On cattle in boreal forest, static precision error was 3.3 m and mobile accuracy error 10.8 m, with closed canopy raising errors (Hessle et al., Animal Biotelemetry 2024). A wildlife study found terrain exposure and tall overstory are the main drivers of fix success and that body position changes antenna orientation (Ironside et al. 2017, USGS). Texas and New Mexico ranges will have both open and brush country; no number for sheep head-down collars was found.
- **Time needs less than a position.** A receiver can output valid time before it has a position fix. u-blox timing modules can give time from one satellite when the position is assumed (LEA-4T notes); standard navigation parts may not offer this mode, so check before relying on it. The repo's `have_time_` is set only on a full valid fix, so a collar in weak sky has no time even if the receiver does (CODE).

## 5. Alternatives other systems use (what to compare)
| Option | What it needs | Evidence |
|---|---|---|
| Unsynchronised uplinks with random offset (LoRaWAN Class A style) | nothing | Fine at G of about 1.4%; simplest |
| Base-sent beacon with timestamp (Class B / TIME_BEACON) | collars listen; base has trusted time (own GPS or NTP) | LoRaWAN Class B; academic slotted-LoRa MACs use beacon sync plus guard times; drift sets the guard time (Zorbas 2020) |
| Sync to the uplink's ack (the downlink window already exists after each uplink) | ack carries base time; no extra listening | INF; only needs an 8-byte time in ACK |
| Broadcast time from another source, e.g. FM RDS | extra receiver | arXiv 2012.07480; not suited here |
| Keep GPS time, add the PPS pin | PPS wired to MCU; ±1 s error disappears | L76 family spec lists 1PPS accuracy of 10 to 100 ns; the board's pinout unchecked |

## 6. Gaps and risks (not decisions)
1. **Time is not cue-neutral.** The spec says TIME_BEACON "carries nothing that affects cues", but time drives `active_from`, so a forged or wrong beacon could change when a fence moves. The beacon key's scope (one per ranch?) is not stated (INF from spec and code).
2. **Events before the first fix are stamped 0** (CODE), which breaks the welfare-log purpose in G14 for the first minutes after boot or after any reset. **Mostly fixed 2026-12-05:** the first fix dates this boot's untimed events from their uptime (`Collar::date_untimed`, test `collar_dates_events_queued_before_the_first_fix`). Still 0: one already sent (a resend must repeat its time) and ones from before a reset; the engine stamps those with the time the base heard them.
3. **A collar that never gets a fix never gets a slot,** it falls back to interval-plus-jitter, which is fine, but nothing tells the base that time is missing beyond `SF_GPS_VALID`.
4. **Clock drift while sleeping is untested** and the HAL's behaviour across deep sleep is unknown.
5. **The 2.7% benefit at 100 collars** has never been compared against the cost of the time dependency; the sim could run that (collisions with and without slots, with realistic time error).

## 7. Unknowns and where to get them
| Unknown | Where |
|---|---|
| Does the board have an LFXO crystal; does the HAL clock run in deep sleep | Board schematic; HAL code; bench with a scope on a GPIO toggling every 10 min |
| L76K hot-start behaviour and V_BCKP wiring on the Wio | Seeed schematic; bench test with the module power-cycled between fixes |
| Real time-to-first-fix under brush and on a moving animal | T1/T2 field test in the Phase 1 plan; add TTFF logging |
| FCC dwell/hopping implications of any beacon design | Existing parked regulation notes; the lora-network scope (PR #6) |

## 8. Suggested order (PROPOSED, nothing started)
1. Run the simulator with and without slots using the code's real time error (integer seconds, ± drift) at 100 and 600 collars, and report the success rates.
2. Log time-to-first-fix and "time valid but no position" during the first hardware GPS test.
3. Decide whether collar time comes from GPS only, from GPS plus an ack/beacon time, or not at all for uplinks; keep GPS time for scheduled fence switches either way.

## Sources
https://docs.silabs.com/wiseconnect/4.1.0/wifi-siwg917-rtc-management/rtc-drift-management · https://docs.nordicsemi.com/r/bundle/ps_nrf52840/page/clock.html · https://docs.nordicsemi.com/r/jji3tsD71OQEGmAf3zhPOQ/~HkpFlA~Rvuvle4kiWrM~A · https://community.st.com/stm32-mcus-products-25/rtc-temperature-calibration-20ppm-all-temperatures-feasible-161824 · https://community.st.com/stm32-mcus-wireless-35/stm32wl5moc-integrated-rtc-lse-consistent-100-120-ppm-drift-confirmed-after-ruling-out-software-causes-167470 · https://www.irit.fr/journees-lpwan-2022/wp-content/uploads/2022/09/01_chasserat.pdf · https://www.arxiv.org/pdf/1809.02234 · https://arxiv.org/pdf/1902.09468 · https://www.arxiv.org/pdf/2405.14740 · https://arxiv.org/pdf/2012.07480.pdf · https://cora.ucc.ie/bitstreams/52ce4aee-b50b-4916-bb22-44006933008a/download · https://lora-developers.semtech.com/library/tech-papers-and-guides/lorawan-class-b-devices · https://enpanel.quectel.com/wp-content/uploads/2021/03/Quectel_L76_GNSS_Specification_V1.6.pdf · https://www.mouser.com/datasheet/2/1052/QWSC_S_A0011628513_1-2576216.pdf · https://www.manualslib.com/manual/2527798/Quectel-L76.html?page=24 · https://forums.quectel.com/t/l76k-without-battery-backup/45957 · https://www.u-blox.com/zh/technologies/agnss-assistnow · https://content.u-blox.com/sites/default/files/MAX-M10S_DataSheet_UBX-20035208.pdf · https://www.cnx-software.com/2025/10/24/u-blox-max-m10n-gnss-module-supports-low-energy-accurate-positioning-leap-mode-firmware-upgrades/?amp=1&noamp=mobile · https://dev.to/applekoiot/gnss-cold-start-vs-hot-start-why-ttff-is-the-silent-battery-killer-in-iot-trackers-5h93 · https://www.fierceelectronics.com/components/gps-module-from-u-blox · https://doaj.org/article/278df063fd2540c283776bdfbe36673d · https://pubs.usgs.gov/publication/70187611
