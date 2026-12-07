# The lab's first day (2026-12-06): what the data says, what it doesn't, what to do with it

Written by Claude from `runs/lab/jobs.jsonl` at commit `de2f7a8`, about 900 jobs over 16 hours. Evidence tags: **MEASURED**
(the lab, simulated cows and the real collar firmware), **INFERRED** (my reading), **UNKNOWN**. Method and limits:
`tools/lab/DATA.md`. Nothing here is a statement about real cattle.

## What the lab is for
The project has no hardware, so the simulator stands in for it: the real collar firmware runs inside simulated land, cows,
weather and radio. The lab runs that simulator for days, on a pinned commit, with checks on its own results. It does two
jobs: (1) **find where the software breaks**, with random settings (done well, below); (2) **rank what matters**, with
paired experiments: the same herd run once per level of one setting (new today, no results yet). The second is what
business and hardware decisions need, because it separates a setting's effect from luck.

## Findings (MEASURED, ± is one standard error)
| Finding | Evidence | Meaning |
|---|---|---|
| **`--motion track` pulses animals that are standing still** (O64) | safety violations in 65% of 155 runs, against 1% of 299 with doppler; escapes/cow-day 0.85 ± 0.13 against 0.135 ± 0.024 | Track mode (#54) breaks the core rule "pulse only while heading outward". Don't use it before this is understood. |
| **GPS error of 6 m is where it gets bad** | escapes/cow-day 0.80 ± 0.18 at σ=6 m, against 0.21–0.33 at σ ≤ 3 m | Consistent with the earlier GPS sweep (G1). The case for or against better GPS rests on σ between 3 and 6 m near the line. |
| **A wide warning zone costs a lot** | zone 50 m: 7.3 ± 0.7 pulses and 112 ± 10 warnings per cow-day, against about 1.9 and 25 for 10–25 m; lowest battery (min charge 0.59 against 0.73–0.79) | Keep the zone 10–25 m. |
| **Continuous-GPS mode (gnss_mode 1) saves battery** | lowest charge 0.763 ± 0.017 against 0.685 ± 0.014 | The escape reduction (0.29 against 0.42) is not distinguishable from luck here; the pairs will settle it (Q13). |
| **Battery: 1500 mAh is too small, 3000 mAh is borderline** | runs of 2+ days that dipped under 20% charge: 33–43% at 1500 mAh, 0–11% at 3000, 0% at 5000 (7–19 runs per cell) | **Provisional**: collar currents are assumptions, and these runs are short. The pairs run 21 days. |
| Our firmware against OpenCollar's core, same world | inside fraction +0.087 ± 0.020 for ours (ours higher in 81 pairs, theirs in 26, 51 ties); escape events 1653 against 1720 | **Not a fair win, and mostly a setup bug** (audit 2026-12-07: herds started outside 150 m paddocks; on clean runs inside is a tie, 0.989 vs 0.981, see [opus-lab](../audits/opus-lab-2026-12-07.md)). Their core has no pulse (0 pulses against our 2985) and the audio-to-cow mapping is mechanical. Ours with pulses off is the fair comparison (to build). |
| Engine and database path, 17 soak runs with restarts and outages | all ok | The software pipeline holds. |
| Firmware tests fail under ASan/UBSan (O63); one parser raises IndexError (O65); Passing: OpenCollar's own tests under sanitizers (3 runs) and all 7 power-cut jobs | | Small bugs, real. |
| About 8% of runs have a stimulus fault, at every setting | | Unexplained (O66). |

## Mistakes the lab caught in itself (why every result is checked)
A pipe hid a sanitizer failure (marked ok); stopping the lab saved half-finished runs as results; my "same positions"
check for the two collars was wrong (cows answer each collar's cues, so positions drift); the herd-move job crashed
instantly in the repo's own tool and was still marked ok; two big ranch files were run with fence plans sized for a small
paddock, so 52 runs had the herd outside the fence from the start (containment 0). Each now has a rule that would catch it,
and bad results are kept as `invalid`, out of the tables. The first aggregate I read had these in it and said the opposite
of the clean data about containment. **Any number from a simulator pipeline built this fast needs this kind of check.**

## What the data can and can't decide
- **Can** (directions and ratios): which settings matter, which break a rule, how much a change moves the result, whether
  software holds up under faults, restarts and bad radio.
- **Can't** (until measured): how many days a battery lasts, how many cows really escape, whether real cattle learn the
  audio cue, how many bases a real hill needs. These depend on numbers that are assumptions.

## How to get the data that leapstarts the project
1. **Pre-register each decision** (done: the pair axes are the questions; write the threshold down before the result):
   | Decision | Axis | A result that changes it |
   |---|---|---|
   | GPS grade to buy | `sigma_m` | escapes at 3 m vs 1.5 m differ by more than twice the standard error |
   | Battery size | `batt_mah`, `i_gnss`, `report_min` | share of 21-day runs under 20% charge, with winter and hot seasons |
   | GPS mode default (Q13) | `gnss_mode` | paired escapes and battery both |
   | Warning zone width | `zone_w` | pulses and warnings per cow-day |
   | Number of bases | `sf`, `tx_dbm_collar`, `pl_exp`, `report_min` | events dropped, collars on the latest fence |
   | Pulse level | `level` | escapes against pulses per cow-day |
2. **Measure the assumptions the ranking is most sensitive to, on the first board.** Order of value: GPS error next to a
   fence line (σ, how fast it wanders, bad-geometry spells); collar currents (GNSS, radio, sleep: these set battery);
   radio path loss at a real site; and last, cow response to the cue (needs animals: the audio-only mode on a few cows).
   Each result goes into the ranch file; the lab re-ranks automatically on the next run.
3. **Fix before trusting**: O64 (track mode), O63 (ASan), O66 (stimulus faults), then rerun the pairs.
4. **Compare to OpenCollar fairly**: ours with pulses off against theirs, same world, then the system claim waits for the
   hardware.

## Changes made today (the lab)
Paired experiments (14 axes, the baseline level first; 21-day battery runs); wider random settings; cleaned harness; a flat
`dataset.csv` and data dictionary; hourly Haiku notes; one-line fixes to the herd-move trial. Lab: `tools/lab/`.
