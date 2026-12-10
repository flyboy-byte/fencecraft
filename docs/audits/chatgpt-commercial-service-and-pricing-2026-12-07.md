# Fencecraft — commercial thesis, competitive pricing and managed service

2026-12-07 · PROPOSED follow-up to [PR #78](https://github.com/flyboy-byte/fencecraft/pull/78). This is a review proposal, not a replacement for PLAN.md, business-plan.md, or accepted decisions. No prices are approved for sale.

## 1. Owner clarification and commercial thesis

Owner clarification: he is explicitly not rejecting selling subscriptions. In particular, he sees value in customer-specific software tweaks, collar/firmware updates, setup, and server hosting. Local service and customization may be a major reason to choose Fencecraft. Do not reinterpret the earlier ownership philosophy as a prohibition on recurring revenue.

The proposed thesis: Fencecraft is an open, owner-controlled agricultural equipment platform with a commercial implementation and a paid service business. Customers can buy hardware, self-host if they choose, or purchase a managed experience. The commercial value is reliable equipment, installation, ongoing maintenance, software adaptation and knowledgeable local service. Recurring revenue is legitimate payment for ongoing work, not necessarily a fee for permission to use purchased equipment. Both one-time and recurring offerings should be evaluated on economics and customer outcomes.

Distinguish the owner's explicit openness to subscriptions from proposals in this document: no subscription price, pricing unit, warranty promise, free service entitlement, or product tier has been approved. Existing choices #1 and #8 support open self-hosting and optional hosting; review the business plan's language of "no subscription" and "cost to us is cents a ranch" before using it as a commercial promise. Server resources are only part of service cost.

This complements rather than replaces the technical thesis of PR #78: product integrator first, reuse and collaborate with OpenPasture where sensible, LoRa-first as a preference not a ban on LTE, and custom hardware where measured needs justify it. Ownership, repairability and low five-year costs are useful goals, not unique features or proven advantages. Neither project's simulations prove animal performance or field readiness.

## 2. Competitor evidence — checked December 7, 2026

| Vendor | Evidence | Pricing basis | Limitations |
|---|---|---|---|
| Gallagher eShepherd | [UNL November 2026 webinar](https://beef.unl.edu/2026-virtual-fencing-webinar-series-producer-perspectives/); [vendor FAQ](https://www.eshepherd.com/faq) | Representative reported $250/head hardware, $2/head/month active; estimated 7–10 year service life | Not a matched written quote; active months matter; lifespan estimate not warranty. Vendor quotes by region, herd size and connectivity. |
| Gallagher base variant | [NDSU February 2026 comparison](https://www.ndsu.edu/agriculture/extension/publications/grazing-virtual-fence) | $299/head under 100, $249 at 100+; $5,500/station; $18/head/year base or $24 cellular | Historical extension snapshot; tower quantity and installation costs vary. |
| Nofence N3 | [US introductory product page](https://www.nofence.com/product-page-c/) | Starting at $170/head plus $55/year; early 2027 delivery; advertised 10-year collar warranty | Limited introductory offer, not an evergreen price or proof of equal lifetime. Confirm first-year billing, warranty terms and quantity. |
| Monil | [US shop](https://us.shop.monil.com/shop/1500-monil-cattle-collar-11); [NDSU comparison](https://www.ndsu.edu/agriculture/extension/publications/grazing-virtual-fence); [October 2026 third-party pricing snapshot](https://virtualfence.io/monil) | NDSU February: $310 introductory/$345 later; $32–45 annual, first year included. October snapshot: $280 hardware; tiered $40/$36/$32 subscription. Current shop says first-year subscription, charging station and 10-year warranty included; shipping $100 + $8/item. | Different dates/bundles; do not combine incompatible quotes or double-charge first year. Current exact quantity pricing must be quoted; above 200 quote only. |
| Halter | [NDSU comparison](https://www.ndsu.edu/agriculture/extension/publications/grazing-virtual-fence); [October/2026 third-party comparison](https://virtualfence.io/cattle) | NDSU: leased collars, $6/month, $1,500 deployment. Other reported satellite price $96/year. | Lease vs purchase, coverage and service levels differ. November UNL webinar says multiple plans; get quote. |
| Vence | [NDSU comparison](https://www.ndsu.edu/agriculture/extension/publications/grazing-virtual-fence) | Leased collars, $40/year, $10/battery, $10,000/base. Illustrative two batteries/year. | Base quantity, battery replacement, minimum herd size and service terms; not equivalent hardware ownership. |
| OpenCollar | [OpenPasture pricing](https://openpasture.dev/pricing) | $249 assembled target, not quote; custom board may be needed to reach it. | Development stage; not demonstrated equivalent product. Potential collaborator rather than solely a competitor. |

Use the current sources above alongside repo business-plan and PR #78. A real written quote for an actual ranch beats any public comparison. Do not claim Fencecraft will beat competitors on lifetime, GNSS, coverage, animal welfare or support: none is measured. The $170 Nofence promotional price is a serious pressure test, even though lifetime cost may be higher. Gallagher's low active-month fee is a stronger recurring-cost benchmark than assuming everyone charges $8/head/month. Competitor warranties/support are part of their offering, not incidental.

## 3. Matched ownership-cost scenarios

Illustrative nominal USD, five years, no financing/tax/resale, full purchase at start. Fencecraft assumed $199/head, one $500 base, self-managed recurring service $0 or managed $30/ranch/month + $0.25/head/month. Neither plan is an offer. Managed service assumption excludes additional custom development and site installation. Assume competitor published terms as specified; actual quotes can differ. Compare equivalent functionality and coverage before quoting any savings.

| Head | Fencecraft self-managed | Fencecraft managed | Gallagher cellular 12 active mo/yr | Gallagher cellular 6 active mo/yr | Nofence N3 promo (5 paid years) |
|---:|---:|---:|---:|---:|---:|
| 30 | 6,470 | 8,720 | 11,100 | 9,300 | 13,350 |
| 100 | 20,400 | 23,700 | 37,000 | 31,000 | 44,500 |
| 300 | 60,200 | 66,500 | 111,000 | 93,000 | 133,500 |
| 500 | 100,000 | 109,300 | 185,000 | 155,000 | 222,500 |

Formulas: FOSS = N*199+500; managed = FOSS+60*(30+0.25*N); Gallagher = N*(250+2*active_months*5); Nofence = N*(170+55*5). Nofence first-year treatment is explicitly an assumption; if first year included subtract $55/head. Gallagher could be cheaper under actual quantity discounts. At 30 head and six active months, the modeled managed advantage over Gallagher is only $580 before unmatched installation, replacement, and downtime costs. The apparent large price advantage at 300 head may be reduced by multiple bases, repeaters, support and discounts.

For 100 head, February NDSU base variant = 100*(249+5*18)+5,500 = $39,400. Halter at $6/month plus $1,500 deployment = $37,500 (at $8/month = $49,500). Vence at 2 batteries/year = 100*5*(40+20)+10,000 = $40,000. OpenCollar hardware target alone = $24,900, not total ownership cost. Monil using NDSU $310 introductory and four paid years at $32–45 = $43,800–49,000, excluding shipping. Do not merge different snapshot assumptions into a fabricated current price.

Expand this into matched quote sheets at 30/100/300/500 head, seasonal use, 1/5/10 years, one or multiple sites, expected replacement/warranty, installation, support, cellular data and residual value. Avoid ten-year Fencecraft lifetime assumptions without durability evidence. Include benefits (labor, temporary fencing, forage utilization) only from measured customer data.

## 4. Design to cost, not simply cheapest BOM

| Proposed retail | Max finished COGS at 40% manufacturing gross margin |
|---:|---:|
| $129 | $77.40 |
| $149 | $89.40 |
| $169 | $101.40 |
| $179 | $107.40 |
| $199 | $119.40 |
| $249 | $149.40 |

Working targets to test, not commitments: $60–80 materials BOM, $90–110 finished manufacturing cost, $179–199 collar retail, $300–600 base retail. Existing business plan proposes $179–229 retail and $70–125 parts; reconcile via actual supplier quotes and assembly tests, not optimism.

Finished COGS includes purchased parts, inbound freight, contracted assembly or owner labor, testing, scrap/yield, packaging and manufacturing overhead. Separately account for warranty provision, returns, payment fees, outbound shipping, sales, field support, R&D, compliance, insurance and inventory financing; do not double count. A $199 collar costing $100 has $99 gross profit before those additional expenses. At 500 collars, $99,500 revenue and $49,500 manufacturing gross profit are not annual operating income. If units last years, support continues even when new hardware sales slow.

Make-versus-buy decisions should change when an actual price/quality bottleneck is demonstrated. Carrier boards can improve assembly consistency before full custom RF design is economical. Compare shared OpenCollar designs, commodity boards, purpose-built carrier and integrated PCB. Custom board break-even = incremental NRE / per-unit fully burdened savings. Include engineering time, respins, validation, certification, yield, failure cost and realistic sales, not assumed scale. No proprietary lock-in needed to justify a profitable assembly/service business.

## 5. Proposed service offerings

| Service | Self-managed | Managed | Custom / professional |
|---|---|---|---|
| Hardware ownership | Customer | Customer | Customer |
| Hosting | Customer | Fencecraft | Fencecraft or customer |
| Software access | Open self-host | Managed deployment | Managed or dedicated environment |
| Updates | Public releases, DIY deployment | Managed, tested rollout and monitoring | Scheduled changes/integrations |
| Installation | DIY or paid separately | Quoted setup | Site survey and tailored deployment |
| Support | Documentation/community | Defined direct support allowance | Quoted priority/support agreement |
| Configuration | DIY | Supported standard options | Scoped development or integration |
| Illustrative pricing | $0 recurring to Fencecraft | $20–50/ranch/month or base + per-head usage | Quoted separately |

Paid setup may include coverage survey, gateway siting, provisioning, herd import, training and handover; paid ongoing services may include hosting, backup/restore, observability, cellular administration, fleet health checks, software rollout, support and replacement coordination. Define actual deliverables and exclusions, response hours, included support, cancellation/transition, fees for travel and custom work. Do not promise 24/7 support, lifetime hosting, infinite customization or specific SLA before capacity and costs are known. Offer direct sale, paid setup, subscription and contracted custom development as separable revenue streams. Evaluate flat ranch fee, per-active-head, base+head hybrid, seasonal pause, and annual minimum; do not select based solely on what competitors charge.

Custom software is a genuine opportunity: integrate existing farm records, custom exports/reports, alerts, workflows, branding, APIs and deployment settings. Prefer configuration, templates, reusable plugins/adapters and generally useful upstream features over permanent forks. Scope bespoke work with acceptance criteria, fixed fee or hourly rate, and ongoing maintenance agreement. Color/strap/packaging options may be offered once qualified; avoid unvalidated physical variants. Safety-critical firmware and limits must not become customer-tunable. Paid managed updates pay for validation, deployment, coordination and support—not exclusive access to open-source release code. Do not disable local fencing because a hosted bill is overdue; define safe migration, data export, credential handoff, device ownership and offline behavior. Assess license/source distribution duties for all reused code. Protect customer data and ranch isolation.

## 6. Recurring economics and staffing

For R ranches averaging N collars, monthly revenue = R*(flat + N*per_head). At 20 ranches x 100 head, $30 flat plus $0.25/head/month = $55/ranch/month, $1,100 MRR and $13,200 ARR, or $6.60/head/year. With no per-head fee at $30 flat, ARR = $7,200. With $0.50/head and $30 flat, ARR = $19,200. This is revenue, not margin.

Illustrative monthly service contribution per ranch, at $55 revenue, $15 hosting/connectivity/monitoring allocation and $50/hour fully loaded support cost:
| Support hours/month | Service cost | Contribution |
|---:|---:|---:|
| 0.25 | $27.50 | $27.50 |
| 0.5 | $40 | $15 |
| 1 | $65 | -$10 |
| 2 | $115 | -$60 |

Break-even support allowance = (55-15)/50 = 0.8 hours per month. Assumptions are deliberately hypothetical; measure actual VPS, backups, notifications, traffic, SIMs, update effort and support burden. A ranch needing frequent custom development cannot be covered by $30/month. Charge separately or price a higher tier. Include shared fixed overhead, incident/seasonal spikes, provisioning, churn, travel and administrative time in a full model. Keep hardware and service contribution ledgers separate so profitable equipment does not hide unprofitable support.

## 7. Connectivity economics: correction and implications

From PR #78 research: 100 collars at 10-minute reports and 128 effective bytes/report = 55.296 MB/month, or 3,317.76 MB over 60 months. Per individual collar 33.1776 MB over 5 years. At previously reported 1NCE $14/500 MB ten-year initial plan and $10/500 MB top-ups: direct 100 SIMs = $1,400; shared base = $14+6*$10 = $74. At Hologram $1/SIM/month + $0.03/MB: direct ~$6,100, shared ~$160. Tariffs need reconfirmation and actual overhead/session costs measured; $50/month dedicated Starlink = $3,000, but existing ranch broadband may be marginally free. This is a payload-only example, not a carrier quote; gateway equipment, coverage, repeats, failures and installation may reverse results at small herds. Sources for tariffs: https://www.1nce.com/ and https://www.hologram.io/pricing.

Don't automatically require a concentrator before proving a small-herd base needs one. Compare single SX1262, a small multi-radio gateway and SX1302/1303; verify actual receive channel widths, half-duplex/downlinks and US regulatory integration. Direct LTE may be competitive for small deployments; shared LTE backhaul can improve large LoRa deployments. Offer connectivity and hosting as separable choices. If Fencecraft provides a SIM, include actual costs and service risk; customers who own their connectivity may self-manage it.

## 8. Next research/decision evidence (not a second plan)

Collect anonymized matched quotes and interviews from local ranchers: herd size, seasonal months, existing cell/broadband/coverage, prior equipment, actual installation and support needs, willingness to pay upfront vs monthly, value of repair and customized workflows. Show the demo and test willingness to pay for a managed service rather than only asking if cheap collars sound appealing. Ask what current vendor delivers that customers will not sacrifice (accuracy, support, warranty, ease of use). No claims of regional sales demand yet.

Obtain physical component/manufacturing quotes at 1/5/50/500 and measure bench/assembly work; estimate warranty reserve and service labor based on observed evidence. Evaluate qualified enclosure/charging/fit, independent safety and welfare review, regulatory compliance and field validation before commercial promises. No animal-stimulus optimization or design changes requested here.

Compare three commercial theses: (A) sell mostly hardware with paid installation/repairs, (B) hardware plus optional managed service and contract customization, (C) managed-first product with service-bundled pricing and a genuine self-hosted path. Assess customer cost, margin, recurring workload, seasonality, retention, control and exit options. Current recommendation B is provisional. Keep OpenPasture collaboration independent of commercial pricing and compare shared development where appropriate.

Only after owner review: reconcile business-plan.md, decisions and PLAN references, remove unqualified "no subscription" or "cents a ranch" marketing, define price experiments and go/no-go requirements. Do not silently convert illustrative numbers into accepted decisions. No repository code, operational services or upstream communication changed by this proposal.
