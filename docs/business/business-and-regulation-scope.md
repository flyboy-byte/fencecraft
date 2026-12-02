# Business and regulation: things not yet covered (2026-11-27)

Status: **PROPOSED** (Claude). Scoping only. It lists areas the repo's `regulations.md`, `regulatory-and-ip.md` and `market-and-funding.md` do not cover,
what is known from sources read today, and what is unknown. Not legal, tax or financial advice; each row ends with who to ask. Regulations stay
PARKED while the project is personal and friends only; this is the list to pick up from when that changes.

**Already covered, not repeated here:** FCC Part 15 basics, patents (CSIRO and others), animal-cruelty law, fence law and open vs closed range,
IEC 60335-2-76, lithium shipping, NRCS EQIP basics, data privacy, international bans, FOSS licences, product name collision.

## 1. FCC supply-chain rules changed in 2026 (new)
- The FCC has been expanding its Covered List through 2026: foreign-made consumer routers (March), drones, and inverters and some robots (July).
- It has extended the ban to end products containing "logic-bearing hardware components" made by a Covered List entity (microprocessors, cellular and Wi-Fi chipsets, IoT modules among the examples).
- A law-firm summary describes a "veto" rule: if a product's wireless connectivity comes from a covered module, the whole product is ineligible for new certification.
- Test labs: the FCC voted on 2026-04-30 to ban labs in China from testing US-bound radio devices, with a grace period; one summary dates the geographic limits to December 2028.
- **Why it matters here:** the plan buys boards from Chinese makers (Heltec, Seeed, RAK candidates in `hardware-options.md`) and needs a test lab. Chip vendors (Nordic, Semtech) are not the issue; board and module makers and lab location are. Whether any candidate part falls in a covered category is **not checked**.
- **Unknown / ask:** an FCC test lab or TCB, with the exact bill of materials.

## 2. Tariffs on the bill of materials (new, and the repo's prices predate this)
- A 25% Section 232 tariff on certain imported semiconductors has applied since 2026-01-15.
- Sources disagree on the China stack: one gives about 35% effective on China electronics (10% Section 122 plus 25% Section 301); another says Section 301 duties run up to 50% plus the 10%. McKinsey is quoted as putting 10 to 20% of hardware cost of goods at risk.
- **Why it matters:** `electrical-architecture.md` prices a collar at about $74 at 50 units and $102 at 5, quoted before these changes. A few percent to a few tens of percent on the board changes the "$100 target" and the margin.
- **Unknown / ask:** a customs broker or the board vendor for landed cost; re-price the collar BOM.

## 3. Taxes on the hosted service and the hardware (new)
- **Texas:** SaaS is taxed as a data processing service; 80% of the charge is taxable (Comptroller Rule 3.330).
- **New Mexico:** services including SaaS and cloud computing fall under gross receipts tax when used in the state. One source says a remote seller with $100,000 or more of New Mexico receipts in the prior year must register (verify; secondary source).
- **Texas ranch exemption:** machinery and equipment used exclusively on a commercial farm or ranch to produce agricultural products for sale can be bought tax-free with an exemption certificate and the buyer's Ag/Timber number.
  Whether a collar, base station or the subscription qualifies is **not found**; the seller carries the paperwork risk.
- **Why it matters:** price lists and subscription math differ by state; a hosted plan sold in both states has two different tax treatments.
- **Unknown / ask:** a CPA; a written Comptroller ruling on collars; New Mexico Taxation and Revenue.

## 4. What EQIP might actually pay (sharpens an open question)
- NRCS's 2026 schedule (a payment schedule I found; the state is not stated on the page I read) lists **Virtual Fence, Startup Year 1, Base Cost: $8,352.02** (includes a base station and two transmitters),
  **Implementation Cost: $40.66** (per head, per the FSA notice), and **Transmitter Station: $5,815.91**. The FSA notice says equipment typically lasts about 7 years and that the scenarios follow Practice 382.
- Payment is a flat contracted rate per unit; if the rancher spends less, they keep the difference (retailer guide). EQIP pays 50% of estimated cost in general, 75% for some categories (older booklet).
- **Why it matters:** the schedule is built around tower-style systems. An open system with a base at about $165 would sit far below $8,352 on cost but is paid the same rate if eligible: that is either a strong pitch or a reason NRCS may question it.
  Per-head $40.66 is small against $250 to $350 vendor collars; the real driver is the base-cost line.
- **Unknown / ask:** the Texas and New Mexico NRCS payment schedules; whether subscriptions and lease fees are eligible costs (an FSA notice mentions lease fees and subscriptions beside equipment; the line was cut off); whether an open or self-built system can be listed.

## 5. Escape liability near highways (adds detail to the repo's fence-law section)
- Texas treats any property on a state or US highway as needing a fence regardless of open or closed range. Recent Texas cases turned on whether the fence was adequate; in one, an expert cited brush in the fence line and fence height under the 48-inch industry standard.
- **Why it matters:** a virtual fence cannot meet a "fence height" standard. A customer relying on it near a highway is exposed, and so may be the vendor if the terms of use or marketing imply otherwise.
- **Product consequences (PROPOSED):** terms that require a physical fence along highways, a hard highway buffer in the app, and a written disclaimer. Livestock liability insurance is recommended for ranchers in the sources; vendor product liability insurance is on the repo's own list.
- **Unknown / ask:** an ag attorney in Texas; an insurance broker for the vendor's own policy.

## 6. Business-model questions (new; mostly unknown)
| Question | What is known | What is missing |
|---|---|---|
| **Lease or sell** | Halter and Vence lease; Nofence, Gallagher and Monil sell | Capital to carry leased collars; who owns lost or dead-animal collars |
| **Warranty reserve** | Reported failure rates: eShepherd v1 15% after 6 months (v2 none); Halter 2% after 24 months | Our own failure data; strap and chain wear; a reserve per collar |
| **Subscription floor** | Vendors charge about $18 to $96 per collar per year; Monil about $310 with year 1, then about $80 | Our hosting cost per collar (not computed) |
| **Training as part of the product** | Halter trains cattle over 7 to 10 days; Monil is also about 10 days | Who delivers training and support at what cost |
| **Channel** | Powerflex resells Nofence; Gallagher uses dealers | Whether extension, vets or dealers would resell (already an open item) |
| **Open source and revenue** | Licence is PARKED (#9) | How a hosted service stays ahead of a clone; link to AGPL vs permissive |

## 7. Suggested order (PROPOSED, none started)
1. Re-price the collar BOM with 2026 tariffs and check candidate boards against the FCC Covered List and lab-location rules (sections 1 and 2); this changes the headline number.
2. Ask the Texas and New Mexico NRCS offices for their schedules and the open-system question (section 4); it may be the best sales pitch.
3. One CPA conversation for sections 3 and the Texas ag exemption.
4. Add the new items to the repo's "Questions for professionals" list when regulations come off PARKED.

## Sources
FCC and law-firm summaries: https://www.akingump.com/en/insights/alerts/fcc-expands-supply-chain-bans-implicating-online-marketplaces-and-clarifying-covered-list-rules · https://www.cooley.com/news/insight/2026/2026-03-26-fcc-moves-to-prevent-new-foreign-routers · https://www.bakermckenzie.com/en/insight/publications/2026/08/united-states-fcc-adds-inverters-and-robotics-to-covered-list · https://www.nemko.com/blog/overview-of-the-fcc-covered-equipment-and-services-list · https://www.cepro.com/news/fcc-chinese-lab-ban-for-device-testing-how-it-impacts-smart-home/626713/ · https://www.steptoe.com/en/news-publications/6g-a-step-beyond-blog/fcc-adopts-geographic-limits-on-equipment-testing-bans-chinese-labs-beginning-december-2028.html ·
Tariffs: https://taxnews.ey.com/news/2026-0209 · https://valueaddvc.com/blog/tariff-impact-on-tech-startups-hardware-sourcing-cogs-and-supply-chain-rewiring · https://resources.altium.com/p/tariff-reset-pcb-workarounds ·
Taxes: https://www.tx.cpa/news/latest-news/news/article/2026/02/06/data-processing-services-saas-and-software-licenses · https://www.taxconnections.com/taxblog/what-you-need-to-know-about-the-taxability-of-saas-in-southwestern-states/ · https://payproglobal.com/saas-sales-tax/new-mexico/ · https://www.comptroller.texas.gov/taxes/ag-timber/faq.php · https://comptroller.texas.gov/taxes/ag-timber ·
NRCS and FSA: https://www.nrcs.usda.gov/sites/default/files/2026-04/FY26%20CSP%20Payment%20Schedule.pdf · https://www.fsa.usda.gov/Internet/FSA_Notice/efrp_12.pdf · https://www.fsa.usda.gov/Internet/FSA_Notice/ecp_105.pdf · https://www.fsa.usda.gov/Internet/FSA_Notice/crp_1096.pdf · https://powerflexfence.com/pages/eqip-cost-share-funding-guide · https://www.nrcs.usda.gov/sites/default/files/2022-12/FY2023%20Financial%20Assistance%20Program%20Scenario%20Booklet.pdf ·
Liability: https://tscra.org/?p=125213 · https://agrilife.org/texasaglaw/2025/12/01/motorcycle-v-cow-collision-results-in-lawsuit/ · https://www.dtnpf.com/agriculture/web/ag/news/article/2020/05/01/fencing-laws ·
Business model: https://extension.arizona.edu/publication/foundations-virtual-fencing-specifics-collar-deployment-company · https://rangelandsgateway.org/virtual-fence/faq · https://soilhealthexchange.com/hub/virtual-fencing · https://halterhq.com/en-us/beef · https://powerflexfence.com/collections/virtual-fence
