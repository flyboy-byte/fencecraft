# Virtual fence collars by manufacturer: reference

Status: **PROPOSED** (Claude, 2026-11-27). Vendor and press claims, not measurements. Machine-readable twin:
[virtual-fence-collars.json](virtual-fence-collars.json) (has per-fact source ids). "n/p" = not published in the sources read.
Monil detail: [monil-cattle-collar.md](monil-cattle-collar.md).

**Images:** the only photo here is the owner's own ([img/monil-collars-on-gate.jpg](img/monil-collars-on-gate.jpg), taken by
Logan, metadata stripped). Third-party product photos are not copied (copyright); image pages are linked in the JSON.

| | Nofence | Halter | Gallagher eShepherd | Vence (Merck) | Monil |
|---|---|---|---|---|---|
| Animals | cattle, sheep, goats | cattle | cattle over 200 kg | cattle | cattle, sheep |
| Mount | hangs under neck, chain | top-mounted, belt, no chains | hangs below, chains | chain collar | top-mounted band |
| Weight | up to 1.5 kg | n/p | 2.7 kg with chains (guide) | n/p | about 1.0 kg |
| Power | removable Li-ion + solar | solar, about 5 yr | 12 Ah Li + solar, 7-10 yr claim | single-use battery, 6-9 months | solar |
| Link | cellular 2G/4G, BLE; N3 adds satellite | LoRaWAN towers; newer direct-to-satellite | cellular LTE-M **or** LoRa base station | LoRaWAN base stations | cellular LTE-M/NB-IoT |
| Cues | audio, then pulse via chains | L/R sound + vibration, pulse last | beep, then pulse | sound, then pulse | sound, then pulse |
| Pulse max | 0.7 J cattle, 0.34 J sheep | 0.45 J (lowest under 0.1 J) | n/p | n/p | n/p |
| Business | buy, about $309-349 with year 1 | lease, about $60-96/yr | buy about $250-300 | lease, base station $10-12.5k | buy about $310 with year 1 |

## Facts worth knowing
- **Sound first, pulse last** at every vendor that publishes detail. Halter says typical cows get cues about 0.1% of the day and
  most pulses are under 0.2 J; it has daily limits (numbers n/p) that disable pulses until the animal shows it responds.
- **Gallagher eShepherd** is the best-documented hardware: 210 x 90 x 350 mm, 3.2 V 12 Ah, 30 mA, IPX7, -10 to +70 C, LoRa
  902-904 MHz in the US. Fence stays valid up to 24 h after network loss. Weight is reported as 1.5, 2.5 and 2.7 kg by different sources.
- **Nofence** publishes pulse energy and breakaway loads (200 kg cattle, 100 kg sheep) and has an FCC filing (ID 2A3V8C2).
  Its own technical page gave no spec text, so battery capacity and sound level are unconfirmed.
- **Vence** needs about 200+ acres and its own base stations; batteries are replaced about twice a year.
- Corral Technologies reportedly closed in August 2024.

## Why it matters here (inferred, for the owner to accept or reject)
- AGENTS.md pulse targets (about 0.34 J sheep, about 0.7 J cattle) match Nofence's published maxima. `limits.hpp` has a
  cattle ceiling of 450 mJ, which matches Halter's maximum instead. Documented only; the owner decides which is intended.
- Gallagher and Vence use LoRa base stations, the same shape as Open Pasture. Gallagher's 24 h post-outage window is a comparison
  point for the fence expiry rule in `protocol-spec.md`.
- Halter's published safeguards (lowest effective energy per animal, daily limits, stop if the animal cannot move, re-enable only
  after a response) map onto the hard limits and escape state already designed.

## Sources (read 2026-11-27)
[Arizona Extension comparison](https://extension.arizona.edu/publication/foundations-virtual-fencing-specifics-collar-deployment-company) ·
[Nofence safety](https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/safety-instructions) ·
[Nofence collar](https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/c2) ·
[FCC 2A3V8C2](https://fccid.io/2A3V8C2) ·
[Nofence N3](https://www.feedstuffs.com/agribusiness-news/nofence-launches-n3-virtual-fencing-cattle-collar) ·
[Halter welfare charter](https://www.halterhq.com/animal-welfare-charter/system-overview) ·
[Halter how it works](https://www.halterhq.com/en-us/how-it-works) ·
[Gallagher user guide](https://media.gallagher.com/m/79c25c6ab0572c21/original/eShepherd-User-Guide.pdf) ·
[Gallagher FAQ](https://www.am.gallagher.com/Solutions/eShepherd/FAQ) ·
[Merck Vence](https://www.merck-animal-health-usa.com/hub/vence/how-it-works/) ·
[UNL comparison](https://beef.unl.edu/what-virtual-fencing-system-makes-sense-you/) ·
[DLG](https://www.dlg.org/en/magazine/virtual-fences-the-technology-is-ready-for-practical-use) ·
[MDPI review](https://www.mdpi.com/2673-933X/5/2/21) ·
[Stock Journal](https://www.stockjournal.com.au/story/9373003/farmers-embrace-virtual-fencing-whos-who-in-the-digital-paddock/)

## Breeding and calving sensing (added 2026-11-27, vendor claims)
| Maker | Heat | Calving | How (as they describe it) | Source |
|---|---|---|---|---|
| Halter | yes | after calving: alerts if grazing and rumination don't return to pre-calving levels (3 weeks) | movement and resting compared with the cow's own baseline, her mob and the farm | [health and heat](https://halterhq.com/health-and-heat-detection), [mating](https://www.halterhq.com/mating-with-halter) |
| Monil | yes, an alert after two weeks of data (read 2026-11-30) | calving alerts | activity, rumination | monil-cattle-collar.md, [alerts](https://www.monil.com/us/support/alerts-app) |
| eShepherd, Nofence, Vence | not found | not found | sold as fencing only (NZ evaluation lists eShepherd as fencing) | [NZ cow collar evaluation](https://ourlandandwater.nz/wp-content/uploads/2024/06/Cow-collar-evaluation.pdf) |

No independent accuracy figures found; Halter gives none. Farmer testimonials only.
