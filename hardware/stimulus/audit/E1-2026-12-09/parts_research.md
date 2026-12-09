# Parts research — Open Pasture pulse board

The maker's datasheet beats everything. Where the maker drawing and the EasyEDA footprint disagree,
use the maker drawing and note it. Every value has a source URL; mark scaled values **scaled**.

| Ref | Part | LCSC# | Class (Basic/Preferred/Extended) | Pinout | Land pattern | Keep-outs | Body / height | Temp | Current / ratings | 3D model checked | Source |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T1 | TDK ATB322524-0110-T000 flyback | C249001 | Extended | 1-4 (DOC page 3) | maker drawing p3 | — | 3.2 × 2.5 × 2.4 mm | -40..85 °C | 1:10.2, 7 µH ±20%, 0.7 A rms, 500 V rms, DCR 0.5/60 Ω max; NRND | no | https://www.lcsc.com/datasheet/lcsc_datasheet_1810201243_TDK-ATB322524-0110-T000_C249001.pdf |
| Q1 | HL2310A NMOS | C7420347 | Preferred | G/S/D SOT-23 (check) | SOT-23 | — | SOT-23 | -55..150 °C | 60 V, 3 A, 125 mΩ@4.5 V, Vth 2 V (listing) | no | JLC listing 2026-12-08; datasheet to read |
| SCR1 | FUXINSEMI BT151D | C967628 | Extended | K/G/A DPAK (check) | TO-252 | — | DPAK | -40..125 °C | 600 V, 12 A, I_GT 10 mA, I_H 40 mA (listing); 22,431 in stock | no | JLC listing 2026-12-08 |
| C_STORE | AISHI EWH2WM330L20C36T 33 µF 450 V | C2923779 | Extended | radial, 7.5 mm pitch | through-hole, owner fits | 18 mm keep-out | Ø16 × 20 mm | -40..105 °C | 2,263 in stock, $0.38 | no | JLC listing 2026-12-08 |

