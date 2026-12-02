# Monil Cattle Collar: reference sheet

Status: **PROPOSED** (Claude, 2026-11-27). Built from one owner photo plus public web pages. Machine-readable twin:
[monil-cattle-collar.json](monil-cattle-collar.json). Photo: [img/monil-collars-on-gate.jpg](img/monil-collars-on-gate.jpg).

Each fact has a basis: **observed** (in the photo), **documented** (a web page, listed at the end) or **inferred**
(Claude's reading). Vendor and press figures are claims, not measurements.

## What the photo shows (observed)
Five collars hung side by side over the top rail of a rusty steel gate with welded wire mesh (a fifth is cut off at the
right edge). Overcast sky, hills, pens and a truck behind. No usable scale reference, and no legible logo, label or serial.

- **Housing:** dark charcoal, flat-topped block with chamfered top edges, sitting on the rail. Its top face is pale and
  translucent or silvery, consistent with a solar panel behind a clear cover. The underside (contacts, speaker, antenna)
  is not visible.
- **Band:** matte black, flexible. The front strand is wide and smooth with a raised moulded rib near the housing and a
  shallow S-curve; roughly 4 to 5 times the housing width long (rough, perspective-limited).
- **Adjustment:** the rear strand shows a regular row of small rectangular holes or notches and a rounded end.
- **Lock:** pale grey, metallic-looking, moulded, at the lower end of the front strand with several small openings; the black
  tail of the band comes out of it at an angle. Material not confirmed.

## What Monil documents
| Item | Value | Note |
|---|---|---|
| Mass | about 1 kg (2.2 lb) with lock | |
| Band length | roughly 70 to 130 cm | The pages disagree and mix "diameter" with "circumference": 26-50 in, 29.5-51.2 in, 75-130 cm, 67-128 cm. Measure a real collar |
| Mounting | top of the neck | Monil's reason: sky view, sun, less hardware under the neck |
| Power | solar-charged battery for a grazing season | Ships at about 70%; may need charging in deep forest or winter |
| Cellular | LTE-M and NB-IoT | Nordic nRF9160 (64 MHz Cortex-M33, 1 MB flash, 256 KB RAM) |
| Local radio | Bluetooth LE | Nordic nRF52833. Collar-to-collar mesh planned for 2027 |
| GNSS | GPS, Galileo, GLONASS, BeiDou | |
| Cues | directional audio near the boundary | Audio-then-pulse is documented for the Sheep Collar; the cattle pulse spec was not found |
| Sensing | location, activity, rumination, calving alerts | |
| Sales | US launch 2026-07-29; 6-collar minimum; cattle 6 months and older | Warranty reported as 10 years and as five years (sources conflict); vendor claim of 3,000+ ranchers |

**Unknown** (not in the photo or the sources found): pulse energy and levels, sound level, fix and report intervals, battery
and panel size, housing dimensions, ingress rating and temperature range, band and lock materials.

## Why it matters here (inferred, for the owner to accept or reject)
- It is the closest commercial form factor to the plan: solar, top-mounted, audio then pulse. A useful reference for size,
  mass (about 1 kg) and mounting.
- It differs on radio: cellular needs no base station; Open Pasture uses LoRa plus a Pi base.
- For the simulator (`sim/docs/cow-model.md` section 3, what the collar feels): top mounting gives a clearer sky view than a
  hanging unit, but whether the band slips sideways or ends up under a lying cow is not documented. Check before modelling.

## Sources (read 2026-11-27)
[monil.com/us/products/collar](https://monil.com/us/products/collar) ·
[monil.com/us/product](https://www.monil.com/us/product) · [monil.com/us](https://www.monil.com/us) ·
[monil.com/international](https://www.monil.com/international) · [monil.co.uk collar](https://monil.co.uk/products/collar) ·
[Nordic Semiconductor](https://www.nordicsemi.com/Nordic-news/2024/11/Monil-Collar-employs-nRF9160-SiP-and-nRF52833-SoC) ·
[Drovers launch](https://www.drovers.com/news/monil-launches-lightweight-solar-powered-virtual-cattle-fencing-u-s) ·
[Drovers warranty and roadmap](https://www.drovers.com/news/drovers-beef-biz-bimeda-launches-macrosyn-25-monil-announces-10-year-collar-warranty) ·
[AgNavigator, sheep collar](https://www.agnavigator.com/Article/2026/11/18/livestock-monitoring-start-up-monil-expands-tech-with-sheep-collar/) ·
[Beef Magazine, sheep collar](https://www.beefmagazine.com/livestock-management/monil-launches-virtual-fencing-collars-for-sheep)
