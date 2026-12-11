# Codex audit of Gallagher parity and ranch operations

Reviewed Fencecraft main at `f3f245b3d02a0293044e6169a7e942406c6fad1e` on 2026-12-05. The API and GPS probes ran on `de8c821`. The relevant engine, map and GPS paths were unchanged at the reviewed revision.
This extends the [GPS and Gallagher notes](../research/gps-and-gallagher-parity-2026-12-04.md) and checks the published G1 and G3 work and the spare-collar proposal in G5. Evidence comes from current code, two local API probes against PostgreSQL/PostGIS, a synthetic GPS model check, and public sources. Field accuracy, hardware availability, installation effort and recovery time still need measurement.

**Assessment.** A no-subscription system with a spare on the ranch could compete on ownership cost and time to get a cow back on the map. The current software can demonstrate ranch workflows. Matching commercial field accuracy or promising a fast swap requires more work. The next useful comparison is a replacement drill plus a measured GPS baseline, with current hardware and support costs.

## High · A spare collar doesn't restore the cow's record

The same device ID keys discovery, reports, events and the animal's name, tag, notes and group. The edit endpoint manages that row directly. First contact from a different ID creates a blank row. Retirement hides the old row from active animal statistics. Sources at the reviewed revision are [schema.sql:15](../../server/engine/schema.sql#L15), [schema.sql:144](../../server/engine/schema.sql#L144), [ingest.py:33](../../server/engine/ingest.py#L33), [api.py:773](../../server/engine/api.py#L773) and [api.py:1033](../../server/engine/api.py#L1033).

**Reproduced.** Using the engine test fixture, report from device 1, add ear tag 207 and a note, retire it, then report from device 2. Device 1 retained the tag and note. Device 2 appeared as `#2` with both fields empty. The active animal report only listed device 2. A rancher can re-enter the tag, but that's a separate row and won't join the histories or carry over the group. A warranty replacement or a spare from the shelf triggers the same product problem.

**Proposal.** Keep animal identity and group membership stable across dated device assignments. Attribute historical events to the assignment in effect when they occurred. Keep hardware service and telemetry history tied to the serial ID. Expose one owner action to assign the spare, show whether there is a fresh valid report, and show fence confirmation separately where relevant. Preserve the previous device as retired or unassigned. An initial implementation can focus on replacing one device at a time and preserving the previous assignment.

**Check.** Simulate a dead collar on a grouped cow and assign a previously unused spare. Verify one current cow, the original tag and notes, correct group, both device assignments in history, and a stale/pending indication until the spare reports. Replay a late report from the removed device and verify it cannot become the cow's live location or confirm the spare's fence. Repeat using the app on a phone and record time from discovering the failure to confirmed tracking, including any setup and provisioning.

## Medium · A GPS gap becomes both a walk and a zero

The cow's daily query joins consecutive valid positions even when invalid reports lie between them. The herd query instead leaves invalid positions in the sequence and omits distances adjacent to them. Neither limits how much time can pass across an otherwise valid pair. The track endpoint removes invalid positions and the map draws one continuous line. Sources are [api.py:800](../../server/engine/api.py#L800), [api.py:816](../../server/engine/api.py#L816), [api.py:1033](../../server/engine/api.py#L1033), [map.js:293](../../app/web/map.js#L293), and [report.js:44](../../app/web/report.js#L44).

**Reproduced.** Send two valid fixes 6 hours and 1.8466 km apart with an invalid fix in between. The daily endpoint assigned `1846.6` m to the day of the second fix. The 24-hour herd report gave `0` m. The track API returned the two endpoints as adjacent points for the map. Neither result tells the rancher how far the cow walked.

**Proposal.** Give the map, cow page and exports one rule for continuous track segments. Break on invalid fixes and on a gap beyond the expected reporting cadence. Make the transport and tracking gaps visible. Display distance as an estimate over covered segments, alongside coverage, and mark insufficient data when there are no usable segments. Keep raw locations available for replay. Keep denominators in herd summaries tied to observed animals and time.

**Check.** Use the same input for all surfaces and include consecutive good fixes, a missed report, an explicit no-fix, a duplicate, and an interval across midnight. Verify track breaks and agreement over the same covered hours.

## Medium · The GPS sweep and the field benchmark use different units

Gallagher publishes approximately ±1 m within 20 m of a virtual line. Its explainer gives no percentile for that figure and describes lower precision farther away. The ES-1 study reports preliminary radial errors of 2.5 m at the 50th percentile and 5.3 m at the 95th percentile for the neckbands it tested. The publication declares no conflicts and reports USDA funding. Those two sources describe different measurements under different conditions. Neither supplies a Fencecraft field accuracy result. [Gallagher GPS explainer](https://eshepherd.com/explained/gps-accuracy-and-outages) · [ES-1 study, methods and funding](https://academic.oup.com/tas/article/doi/10.1093/tas/txag138/8790346)

The G1 sweep's `sigma_m` is the per-axis standard deviation of the slow component. Independent 0.5 m white noise is added on each axis by default. Bad periods and local conditions can multiply both. I sampled the actual model once with 200,000 independent synthetic receivers, seed 45, stationary at the origin, 1 s step, default white noise and bad periods and dropouts disabled. These values are open-sky synthetic errors:

| G1 `sigma_m` | Radial p50 | Radial p95 | Absolute cross-track p95 on a straight axis-aligned line |
|---:|---:|---:|---:|
| 1 m | 1.32 m | 2.74 m | 2.20 m |
| 1.5 m | 1.86 m | 3.87 m | 3.10 m |
| 3 m | 3.57 m | 7.44 m | 5.96 m |

A second variable is firmware mode. The five named ranch configurations currently select `gnss_mode=1`. The Wio L1 entry point leaves the default `0`. Mode 1 requests continuous fixes based partly on time to the line. Mode 0 uses a fixed multiple of the zone width. This changes sampling and power use. The current simulator injects its position errors separately. Sources are [world.py:186](../../sim/opsim/world.py#L186), [run.py:388](../../sim/opsim/run.py#L388), [live.toml:23](../../sim/ranches/live.toml#L23), [collar.hpp:32](../../firmware/common/include/op/collar.hpp#L32), [main.cpp:132](../../firmware/collar/src/main.cpp#L132) and [collar.cpp:155](../../firmware/common/src/collar.cpp#L155).

**Review of the newly logged G1 run.** The write-up already distinguishes per-axis input from modeled radial CEP50. It shows a useful within-layout trend in warnings far inside the virtual line. It does not isolate the effect of width because the strip and open paddock use the same herd on different acreage, and it gives no realized cross-track tails at the line. The raw runs and script are recorded as local to the owner's laptop. Keep a small reproducible manifest with the commit, scenario, mode, seeds, and per-seed summary. Match stocking density in a second comparison or vary it independently from strip width. The logged counts cannot establish a real-cow response to a false warning. [G1 run notes](../research/gps-and-gallagher-parity-2026-12-04.md#simulated-gps-error-g1-run-2026-12-04)

**Check.** For the next G1 run, report realized errors and valid-fix coverage. Keep the headline metrics in metres and seconds. For a surveyed line, log signed cross-track error and wrong-side or unavailable positions separately from radial error, and show how long wrong-side episodes persist. Record the firmware mode, fix age, sample counts, and power draw. For G2, do the stationary test and repeat walks with open sky, obstructions and different antenna orientations before deciding whether to buy an upgraded module. Use time-stamped reference positions for a moving test. The useful question is whether the actual receiver can keep the intended lanes and strips distinguishable on the target ranch.

## Medium · The five-year estimate needs the same quote assumptions on both sides

The business plan uses a flat $300 eShepherd collar, $2 every month and a $5,000 base where applicable. Gallagher says its connectivity charge applies to active months and gives a ranch-specific quote. An extension comparison gives a second usable scenario with $250 collars at 60+ head, a $6,000 first LoRaWAN base, and annual charges starting in year two. These are published comparison figures and an interview scenario. Use a current matched quote before making a customer savings claim. [Fencecraft business plan](../business/business-plan.md#against-gallagher-eshepherd-2026-12-04-after-the-first-rancher-data-point-figures-rep-not-quoted) · [Gallagher pricing](https://www.eshepherd.com/explained/what-does-virtual-fencing-cost) · [UC Cooperative Extension/NRCS comparison, p. 11](https://ucanr.edu/sites/default/files/2026-05/Virtual%20Fencing%20Primer%20%E2%80%93%20UC%20Cooperative%20Extension%20%26%20NRCS.pdf#page=11)

| Five-year equipment and connectivity, before labor or extras | 30 head | 100 head |
|---|---:|---:|
| Interview scenario, $300 plus 60 months at $2, cellular | $12,600 | $42,000 |
| Same monthly scenario, six billed months per year, cellular | $10,800 | $36,000 |
| Extension table, cellular, four years at $24 | $11,880 | $34,600 |
| Extension table, LoRaWAN, one first base, four years at $18 | $17,160 | $38,200 |
| Fencecraft target retail, $199/collar and one $300 base | $6,270 | $20,200 |

The smaller cellular gap at 100 head is still $14,400, or $144/head over five years before extras. That is the room for **net additional costs borne by the rancher** in this example, across labor, spares and replacements, coverage, backhaul, self-hosting, taxes and downtime. Separately, the Fencecraft business has about $99 per collar between its tentative $199 sale price and $100 unit cost before other seller expenses. Measure the two budgets separately. An allowance for warranty, stock and support comes out of seller economics even when the rancher pays no monthly charge.

Gallagher's current policy gives three years for neckbands and bases against qualifying defects and includes optional advance replacement and vendor-approved self-repair. Ranchers can therefore already get some parts and advance swaps under its policy. Turnaround varies by case. Fencecraft's spare-on-site proposal should compete on measured recovery time, parts availability and known charges. An unsupported promise of a longer warranty adds liability without demonstrating availability. [Gallagher warranty, sections 2, 4–6](https://www.eshepherd.com/warranty)

## What to do first

1. **Before the next rancher demo:** show a dead collar and a replacement on the same cow. Repair the track and report semantics so gaps are clear. This gives the rancher something concrete to compare with the system they already use.
2. **Before buying a different GNSS receiver:** use the G1 sweep to identify sensitive workflows, log realized error in a repeatable run, and get the G2 baseline on the chosen board. Treat any modeled difference as a hypothesis for field measurements.
3. **Before settling the price or warranty:** get two comparable ranch quotes, one for usable cellular coverage and one that needs a base. Record the active season, covered failures, spare logistics, time to first valid report, effective range and labor. Price the spare and support commitment into the no-subscription offer.
