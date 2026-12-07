# Fencecraft: product thesis and deep-research handoff

2026-12-07 · Discussion synthesis / research brief · PROPOSED, not a decision.

This is a cross-room review, not a new project plan. PLAN.md remains the sole state and work queue; docs/decisions.md controls accepted choices. Do not deploy, purchase hardware, change firmware safety limits, contact upstream, or merge this proposal without the owner's direction. The project is public; omit personal customer information.

## 1. Intent and working thesis

Fencecraft is an open-source virtual-fencing system, with a prospective commercial cattle collar and ranch infrastructure. A working FOSS prototype and a commercial agricultural product have different acceptance criteria. The owner sees potentially substantial local demand in the Texas Panhandle/eastern New Mexico if a reliable and affordable product can be built and adapted to ranches. This is a hypothesis, not a sales forecast.

Working thesis: become the architect and integrator of an owner-controlled, open agricultural system; reuse existing technology where appropriate and take ownership of hardware designs only when measured requirements or economics justify it. A business can sell tested equipment, installation, replacement parts, repairs and optional managed service while the software remains open and self-hostable. Do not assume a unique radio, ownership model, or FOSS license is a competitive moat. Other developers may have reached similar conclusions.

Owner leanings from discussion:
- LoRa-first may reduce per-animal connectivity costs and simplify collar electronics. LTE is not rejected. Both transports deserve a fair comparison, including hybrids.
- OpenPasture is a peer with substantial common ground, not an adversary. The owner reports prior openness to collaboration and that OpenPasture supports LoRa and LTE; distinguish documented intentions, implementation, and tested deployment.
- Dedicated broadband/Starlink at each remote base is unattractive; use existing internet where available, investigate shared LTE-M/Cat-1 or other IoT cellular backhaul. Walter and a locally developed LTE board are candidates; the latter has no specifications available here.
- Additional battery capacity is acceptable if the collar remains comfortable and reliable. Do not optimize board size in isolation from enclosure, fit, power, weight and serviceability.
- Local customization is desirable, but a separate hardware revision or firmware fork per customer is likely unsustainable.
- FOSS development, collaboration, and commercial development overlap; do not reorganize repositories prematurely.

## 2. Read the actual project before researching

Repository: https://github.com/flyboy-byte/fencecraft

Start with [PLAN](../../PLAN.md), [AGENTS](../../AGENTS.md), [SPEC](../../SPEC.md), [ROADMAP](../../ROADMAP.md), [decisions](../decisions.md), [business plan](../business/business-plan.md), [validation](../business/validation.md), [hardware architecture](../../firmware/docs/hardware-architecture.md), [hardware options](../../firmware/docs/hardware-options.md), [electrical architecture](../../firmware/docs/electrical-architecture.md), [battery estimate](../../firmware/docs/battery-estimate.md), [protocol](../../firmware/docs/protocol-spec.md), [collar fit](../../firmware/docs/collar-fit-scope.md), [base scope](../../base/docs/base-station-scope.md), [OpenPasture research](../research/competitor-openpasture-2026-12-01.md), [actual simulator bridge](../../sim/docs/opencollar.md), [lab audit](opus-lab-2026-12-07.md), [GPS/parity research](../research/gps-and-gallagher-parity-2026-12-04.md).

Baseline from the reviewed Dec 7 plan: software demo, firmware compiled for Wio Tracker L1/Zephyr, simulated herd, base agent, backend, rancher app, and OpenCollar/OpenPasture integration exist. No collar board purchased or physical prototype validated; no independent rancher use established. Recheck HEAD and date each finding. Do not treat archived decisions or proposal numbers as current truth.

## 3. Deep Research scope and questions

### A. OpenPasture / OpenCollar: collaboration versus duplication

Read https://openpasture.dev and the actual repositories https://github.com/open-pasture/openpasture and https://github.com/open-pasture/opencollar. Inspect latest releases, code paths, protocol, licenses and hardware design files, not just marketing. Establish cellular, LoRa, anchor/node, gateway and hybrid support by evidence; describe what is planned, implemented, bench-tested or field-tested.

Fencecraft runs their pinned C core in its simulated ranch and bridges simulated cattle to their server. The Dec 7 report documents successful configuration delivery in limited runs and a stalled herd move in another. Audio-only comparison was effectively a tie in the simulator; this cannot establish relative real-world performance. Do not extrapolate from flawed earlier comparison geometry or uncalibrated animal response.

Compare collaboration options: upstream bug fixes; reusable simulation adapters and test fixtures; common device schema and protocol semantics; shared hardware interfaces; co-developed components; using their server or collar firmware as a dependency; full consolidation. Consider API compatibility, license obligations (GPL/AGPL/Apache/hardware licenses and actual files), maintainer governance, roadmap dependence, project duplication, independent fallback and shared maintenance. Avoid assuming a commercial partnership exists. Recommend the smallest meaningful contribution and a proposed larger contribution, with clear upstream approval gates; send nothing. Determine whether a shared device abstraction could support both backends and transports without redundant protocol stacks.

### B. LoRa, LTE and hybrid network architecture

Compare:
- Existing direct LoRa star, fixed repeaters only where needed.
- Multi-channel LoRa base with fixed repeaters, or additional IP-backed gateways.
- LoRaWAN versus existing custom authenticated protocol.
- Direct LTE-M/NB-IoT/cellular collars, with no local gateway.
- Hybrid LoRa collars + LTE backhaul; selective cellular collars/anchors where useful.
- Existing internet (Pi, Wi-Fi/Ethernet), embedded Walter-style base, embedded Linux concentrator gateway, and a solar remote base.

The distinction is transport versus control semantics. A cellular collar can receive instructions directly from the server but must still act autonomously with validated local state when the link fails. A LoRa gateway aggregates devices, potentially reducing recurring fees while adding shared infrastructure and failure domains. Cellular removes some infrastructure but not coverage, modem power, provisioning or SIM management. Neither is intrinsically superior.

Examine SX1262 single-radio constraints versus SX1302/1303 concentrators (e.g. Seeed WM1302, RAK2287/5146), exact supported PHYs, SPI/USB/HAL and OS needs, simultaneous demodulation versus transmit capability, half-duplex limitations, compatibility with current SF8/BW250 and SF9/BW500, downlink scheduling and channel plans. Do not assume eight channels means eight simultaneous downlinks or that a LoRaWAN gateway directly understands Fencecraft packets. Compare Walter/ESP32-S3 compatibility with concentrator firmware to embedded Linux and integrated commercial gateways. Verify carrier coverage and actual modem/SIM compatibility for US rural sites.

Model 25, 100, 300, 500 and 1,000 collars at ordinary 10-minute reporting and active-move/alert traffic. Use real frame sizes, airtime calculator, ACK/retry overhead, correlated alerts, retransmissions, repeaters, channel distribution, receive windows, fence chunk delivery, gateway duty and regional regulations. Baseline repository approximation: 46-byte STATUS ~82 ms; 100 collars every ten minutes ~1.37% uplink airtime; 300 every minute ~41%. This is not delivery probability. Recalculate from actual parameters and verify any inconsistency. Determine requirements for command completion latency (including last collar), not merely average uplink bandwidth. Compare fixed-repeaters versus collar mesh; account for energy, failure, coverage and maintenance. Evaluate data compression and batch backhaul.

Quantify cellular data with reports, overhead, commands, retries and updates. Example 100 collars x 144 reports/day x 30 days x 128 effective bytes = 55.3 MB/month before extra traffic; compare current 1NCE, Hologram and other suitable US IoT tariffs, activation, expiration, minimums and coverage. Model shared base versus per-device costs over five years; compare existing broadband at marginal cost zero versus a dedicated $50/month assumption. Do not present those assumptions as quotes. Include base and repeater capex, antennas, installation, replacement, maintenance and outages.

### C. Positioning: accuracy versus actual containment

Investigate current L76K, low-power u-blox M10, dual-band F10/F11 or alternatives, and RTK-capable receivers. Verify actual board interfaces, fix rate, antenna requirements, precision metrics (CEP versus 95th percentile), open-sky vs obstructed/on-animal performance, drift, multipath, outage recovery, power, costs at 1/50/500, module life cycle. Explore fixed-base local RTK corrections only as an option; measure bandwidth, antenna/reference requirements, convergence and feasibility of correction delivery. Compare standard and precision variants, not a predetermined RTK product.

Define tests: surveyed/reference locations and boundary tracks, static/walking/rotated/obstructed antenna conditions; error distribution and false crossings; repeat across days and conditions; quantify 95th/99th percentile and worst credible failure. Mapping, fix age, movement detection and animal behavior matter independently of GNSS accuracy. Define safe behavior when uncertainty or connectivity rises. Do not claim a three-foot virtual boundary or replacement of physical perimeter fencing without evidence.

### D. Hardware make versus buy: four maturity levels

Level 1: complete off-the-shelf development boards (Wio L1, Pi, existing gateway). Level 2: purpose-built carrier using certified radio/processor modules, GNSS modules and known power components. Level 3: integrated board with greater control over BOM, size, connectors and power. Level 4: chip-level RF design only when the benefit outweighs RF engineering and certification burden.

For each collar/base subsystem compare purchase, adapt and custom alternatives: compute, LoRa, GNSS, IMU, solar charging, battery management, audio, wiring/connectors, carrier, enclosure, strap, base modem, concentrator and antennas. Identify actual part numbers, source/manufacturer, price tiers, lead times, lifecycle, documentation, certifications and integration constraints. No obligation to design one's own radio. Existing module certification is not automatic approval of the finished product.

Recommend custom work only if a measured performance/fit/power/reliability limit, assembly labor, cost or supply-chain problem warrants it. A carrier can eliminate wiring and assembly variability even before material savings justify an integrated board. Distinguish software/architectural modularity from physical removable modules; excess connectors and seals cause failures. Consider standardized service modules rather than requiring every customer to perform board repairs.

Build make-or-buy economics at 1, 5, 25, 50, 100, 500, 1,000 and 5,000 units. Include NRE, engineering time, prototypes/respin, tooling, testing/certification, assembly, rejects, repairs, supply risk, working capital. Break-even quantity = incremental fixed costs / incremental savings per unit, if savings positive. Illustrative $6,000 NRE and $18 saving -> 334 units, not an estimate or vendor quote. Compare contract manufacturing versus in-house final assembly/test, and make clear where liability and quality accountability remain with Fencecraft.

### E. Power, mechanics, enclosure, production

Review Wio L1/Lite exact SKU, pin budget, charger input maximum, physical dimensions and expansion. Prior chat identified a possible 5 V max versus repo 5–6 V panel discrepancy; verify vendor docs, including panel open-circuit voltage. Confirm battery protection and charge-temperature controls rather than assume firmware is sufficient. Measure actual current by operating mode and recovery states. Compare single and multi-cell professionally qualified packs, usable capacity, seasonal solar, on-animal orientation, shade/mud, temperature and battery longevity. Existing 45/107 mAh/day estimates and 53/22 day no-sun projections are unmeasured. Illustrative 3 Ah 45 g cells, 80% usable; two cells add ~45 g before protection and housing. Do not specify unsafe pack construction.

Compare commercial collar mechanical references: Nofence, Monil, Gallagher, Halter, Vence and OpenCollar. Investigate one-pod versus split housings, self-righting, strap geometry/size, breakaway, weight distribution, animal comfort, solar orientation, RF clearance, seals and pressure equalization, abrasion, cleaning, UV, temperature, ingress, vibration and impact. Document evidence and mechanical validation needs; do not copy a protected design. Determine realistic cattle-only first form factor, fit and service requirements. Compare prototype FDM, outsourced SLS/MJF, casting/bridge tooling and injection molding at actual volume and quotes. Include gasket compression, material/process qualification, tolerances, tooling cost, repair strategy, QA and end-of-line fixtures. Distinguish a printed fit mockup from a field-qualified enclosure.

Safety-critical stimulus hardware is a separate independently validated subsystem. Do not generate a circuit, optimize pulse delivery, choose an animal stimulus dose or treat an electric-fence energizer standard as proof that an animal-worn collar is safe. Research applicable standards, independent laboratory and veterinary/animal welfare requirements, and validation gates; existing firmware limits and simulations are not safety certification. No animal use without qualified review and appropriate controlled protocol. Preserve local autonomy and no remote firing as invariants. First tracking prototype should be non-stimulating.

### F. Business and market validation

Assess regional target customers, existing systems, real competitor quotes and five-year total cost of ownership at 30/100/300/500 head. Include direct cellular and LoRa competitor variants, base costs, financing, subscriptions, network, hosting, downtime, warranty, spares, labor, service and replacement. Verify current published pricing separately from customer quotes. Compare $100 manufacturing cost hypothesis versus retail price; the repo proposes ~$199 retail and ~$70–125 BOM, not measured COGS. Build sensitivity scenarios for realistic volumes and demand uncertainty; do not infer actual sales from local interest.

Compare hardware sales, installed kits, paid service/repairs, spare collars, optional flat ranch-level hosting and self-hosted free software. Avoid promising lifetime free managed service. Define customer customization as supported configuration and installation options, not per-ranch software forks. Consider product liability, insurance, documentation, warranty reserve, regulatory obligations, qualified review and supplier/contract manufacturer selection before sale. Investigate local pilots, credible commitments and demand validation without taking deposits prematurely.

### G. Evidence-driven transition

Propose decision gates, not a replacement PLAN: independently assess prototype requirements -> non-stimulating tracking/radio/power bench -> remote base and enclosure mockups -> validated pilot hardware -> controlled independent welfare/safety review -> qualified production and service model. Identify research that can proceed without buying hardware and tests that cannot. Preserve existing firmware/app work; only recommend changes with a demonstrated rationale.

## 4. Required deliverables from Deep Research

1. Evidence register, with URL, date, source type, precise claim, confidence, and counterevidence. Prefer manufacturer datasheets, source code/releases, standards/official regulators and peer-reviewed or extension research. Mark vendor marketing and estimates distinctly. No invented part prices or current specs.
2. Current architecture inventory and comparison of OpenPasture and Fencecraft; collaboration matrix and recommended boundary. Distinguish source inspection from claims or planned support.
3. Network alternatives and quantitative capacity/backhaul/cost model, including reproducible assumptions and calculations and failure modes. Separate radio protocol from transport, safety and business constraints.
4. Make-versus-buy and component candidate matrix, production economics with sensitivity, actual quotations or explicit quote-needed markers, mechanical process selection criteria and product-service architecture.
5. Field validation design, power/GNSS/radio/enclosure acceptance criteria, independent safety/regulatory review needs and what cannot be concluded from the simulator.
6. Commercial feasibility and customer discovery: five-year ownership cost, actual versus hypothetical demand, operating margin and service workload, realistic pilot gates.
7. Final thesis alternatives (at least three: independent full stack, interoperable commercial integrator, deeper shared platform); steelman each; rank by cost, independence, engineering burden, customer outcomes and reversibility. Recommend an initial direction and identify evidence that could change it.
8. A concise owner-facing synthesis plus detailed appendix. Identify which existing decisions, spec or PLAN entries could merit revision after review; do not rewrite them. Preserve unresolved questions and explicitly flag any material conflict with existing choices.

Research objective is convergence on a defensible thesis, not a maximal feature list or more AI-generated architecture. The useful result is fewer uncertainties, better evidence, and a clear basis for selecting the next physical experiment. No claims of field readiness, partnership or proven economics without evidence.
