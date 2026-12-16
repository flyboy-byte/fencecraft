# T2 option: Tianwang TW-DZWL-EE57 (stock part, Alibaba)

2026-12-16. Saved as an option at the owner's request ("save this as an option and look for smaller options"). Nothing bought,
one inquiry sent (below). Figures are from the public listings, not measured. Against the [T2 spec](../../docs/t2-spec.md).

- [TW-DZWL-EE57, "40 km" output pulse transformer](https://www.alibaba.com/product-detail/TW-EE57-40km-DC-Electric-Fence_1601189931372.html):
  sample $10, $5.85 each at 50. Seller Jiangsu Tianwang Solar Technology: Verified, 10 years, 4.5/5. Sample shipping not seen
  (needs sign-in).
- [Sister listing](https://www.alibaba.com/product-detail/Tianwang-EE57-High-Voltage-Transformer-Electric_1601717500649.html):
  sample $9, gives the size. Its model may not be identical.
- [Reseller, same winding data](https://www.alibaba.com/product-detail/High-Voltage-Pulse-Transformer-TW-G_1601990090511.html): minimum 100.

| | Spec | This part | Source |
|---|---|---|---|
| Windings | 1 primary, 1 secondary | primary 220 µH; two secondaries 48 mH each, sharing pin 4 | listing |
| Ratio | 1:30-1:50 | ~1:15 per secondary, ~1:30 in series | calculated, √(L ratio) |
| Primary DCR | ≤ 0.1 Ω | 0.15 Ω (0.55 mm wire) | listing |
| Secondary DCR | ≤ 150 Ω | 52 + 52 = 104 Ω (0.13 mm wire) | listing |
| Size | ≤ 45 × 45 × 40 mm | 62 × 52 × 48 mm | sister listing |
| Weight | ≤ 100 g | not listed; 450 g packaged | listing |
| Leakage, insulation, temperature | ≥ 7 µH, 30 kV, -40 to 85 °C | not listed | ask |
| Core | steel or nanocrystalline preferred | ferrite | another EE57 listing by the same seller |

**Core estimate (INFERRED):** wire size and resistance give ~2 m of primary, ~20 turns. At an assumed Ae of ~3.4 cm², N·Ae is
~70 turn·cm², against 190 for ferrite with no saturation. Our 4.2 mV·s pulse would ask for ~0.6 T, so it saturates and loses some
output. `t2-core-2026-12-10.md` says saturating is normal in energisers.

**Use (PROPOSED, Claude):** bench part on v1, not the collar's T2: too big. Never on an animal: insulation unknown. Before power,
measure leakage (under 7 µH needs the series coil) and check the phase of both secondaries and of S2.

## Inquiry sent 2026-12-16 (by the owner, reported in chat)
To Tianwang, drafted for the inquiry page on its own site. Asked: which transformer its 1-1.5 J, 10 km energisers use; size, weight, inductances,
leakage, resistance, insulation test voltage; price for 5 samples shipped to the USA. Given: 15 µF at 312 V, SCR, 1 pulse per 2 s,
ratio 1:30-1:40, potted, ≤ 45 × 45 × 40 mm. The phasing and 30 kV needs were not in it: raise them in the reply.
**Waiting for an answer.** No reply by 2026-12-19: one follow-up (`../../docs/t2-rfq.md`).

## Smaller parts: search of 2026-12-16
**None found that fits.** Alibaba showed a CAPTCHA after the first search, so this is one results page, web search and the maker's own site,
not a full sweep.
- [Tianwang mini generator](https://www.tw-highvoltagegenerator.com/electric-fence-energizer/electric-fence-high-voltage-pulse-generator.html),
  42 × 25 × 21 mm, 10 kV: **no.** It runs on 9-12 V DC, so it looks like a self-contained module, not a transformer for a 312 V pulse (INFERRED).
- The "12-0-12", PQ3230, ER35 and EI mains listings: ordinary power transformers, not HV output parts.
- Our size model puts a part that meets the whole spec at ~230-310 g, so a small stock one will miss something.

**Ways to a smaller part, not yet tried**
1. Ask Tianwang what it uses in its smaller 1-1.5 J, 10 km energisers. It advertises drawing-based custom work. **Sent 2026-12-16.**
2. Buy one of those energisers and measure its transformer: a 1.5 J AC model was shown at $21.60, one piece, free shipping.
3. Finish the Alibaba sweep once the owner has cleared the CAPTCHA: `fence charger transformer`, `high voltage pulse transformer`,
   `potted high voltage transformer`.
