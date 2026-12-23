# OW-15: Voltaic P123 vs Wio Tracker L1 solar input limits (2026-12-22)

**Verdict:** The Voltaic P123 exceeds both Seeed's **5 V** solar-input warning and the CN3165 charger's **6.0 V** operating ceiling (and **6.5 V** absolute maximum) at open circuit, under max-power load at 25 °C, and more severely in cold sun — research sheet only; **no wiring recommendation**.

**Commit:** `b9e7b66` · **Reviewer:** Gemini · **Job:** OW-15 (`docs/outside-work.md:75`) · **Audience:** Outdoor telemetry reviewer + owner arrival check

## Side-by-side limits

| Parameter | Voltaic P123 (66 × 66 mm ETFE, 0.6 W class) | Seeed Wio Tracker L1 / CN3165 solar input | Status / evidence |
|---|---|---|---|
| **Open-circuit ($V_{oc}$, 25 °C)** | **7.25–7.28 V** nominal (7.04 V expected real-world) | n/a (input) | **READ** — [Voltaic P123](https://voltaicsystems.com/), [Mouser P123](https://www.mouser.com/) |
| **Loaded ($V_{mp}$, 25 °C)** | **6.11–6.23 V** nominal (5.89 V expected); $I_{mp}$ 114–120 mA, $I_{sc}$ 120 mA | n/a (input) | **READ** — same listings |
| **Cold-weather ($−20\text{ °C}$, $\Delta T = −45\text{ °C}$)** | **$V_{oc}$ ≈ 8.20 V**; **$V_{mp}$ ≈ 7.01 V** *(if Maxeon coeff ≈ −0.28%/°C)* | n/a (input) | **INFERRED** — coefficient **not** printed on Voltaic's compact datasheet block (**UNCHECKED**) |
| **Operating input ($V_{IN}$)** | — | **4.4–6.0 V** (CN3165 IC); Seeed wiki: **"do not exceed 5 V"** | **READ** — [Consonance CN3165](https://www.consonance-elec.com/), [Seeed Wio Tracker L1 wiki](https://wiki.seeedstudio.com/wio_tracker_l1_node/) |
| **Absolute maximum ($V_{IN}$)** | — | **6.5 V** (CN3165 datasheet; some clones/notes mark 6.0 V) | **READ** — datasheet summary; **exact IC lot/marking on our ordered board UNCHECKED** |
| **Current BOM placeholder** | `hardware/collar/bom.py:61` lists a "5.1 V zener or TVS + series resistor" | Nominal 5.1 V already exceeds Seeed's 5 V wiki warning before tolerance/current variation | **READ** — `codex-physical-collar-design-2026-12-11.md` F1 |
| **Pack temp charging cut-off** | Panel rated −40 to +85 °C | No pack NTC / < 0 °C charge-inhibit documented in released L1 BOM | **READ** / **UNCHECKED** on board |

## Unknowns and missing limits
1. **Board revision & exact charger IC:** We do not yet know the PCB revision, exact CN3165 vendor/marking, or whether Seeed added any input TVS/clamp on the ordered Wio Tracker L1 Lite/Pro board.
2. **Exact P123 $V_{oc}$ temperature coefficient:** Voltaic omits it on the compact P123 sheet; Maxeon Gen III typical −0.27% to −0.30%/°C was used above (`INFERRED`).
3. **Why Seeed states 5 V while CN3165 states 6.0 V operating / 6.5 V abs max:** Any secondary regulator, diode, or input pin sharing the solar rail on the Wio L1 schematic could set a tighter limit than the CN3165 alone.
4. **Cold-weather lithium charging:** CN3165 low-temperature inhibit is unconfirmed; an external cell-temp cutoff belongs to the broader telemetry review.

## What to check on arrival (before connecting a panel)
1. **Identify the board revision and charger IC markings** (photo under magnification); compare against the matching Seeed schematic revision.
2. **Trace the solar-input pin** with a multimeter (continuity/diode mode) to see whether it feeds CN3165 directly or shares a rail with another IC, and check for any factory TVS/clamp diode on the board.
3. **Measure actual P123 $V_{oc}$ and $V_{mp}$** in bright Texas sun with the Fluke 87 (unconnected, then into a known resistor load), and record ambient/panel temperature.
4. **Check battery charging behavior** using a bench supply swept slowly across 4.5–5.0 V (staying within Seeed's limit) to measure cut-in voltage and charge current — **do not** connect the bare P123 directly to the Wio L1 solar pad.

## Triage (filled in by the owner or his agent)
| Item | Status | Where it went / why |
|---|---|---|
| P123 vs Wio L1 / CN3165 limit sheet | taken | PLAN item 4: the panel can't go straight to the Wio; arrival checks stand. Goes with the telemetry brief |
