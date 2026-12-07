# Lab audit brief (2026-12-07)

**Audited the same day:** [opus-lab-2026-12-07](../audits/opus-lab-2026-12-07.md). It corrects the OpenCollar line below (a tie on inside, not +0.055).

For a larger model auditing the test lab and its data. Written by Claude (Sonnet 5.5), who built the lab: treat every
conclusion here as a claim to check. Evidence tags: **SEEN** (read in records, logs or code), **INFERRED**, **UNKNOWN**.

**The lab is off and must stay off** (owner, 2026-12-07). Do not run `lab.sh run`, `install-service` or `resume`.
Single-job re-runs only if a finding needs one and the owner agrees.

## Verdict in four lines
1. The firmware side found real things: track motion mode pulses standing cattle, a sanitizer abort, one decoder crash.
2. The energy comparisons are usable as directions (mechanical, consistent), not as real battery days.
3. **The cattle questions are unanswered.** Cows almost never get out, so GPS error, pulse level, cow learning and
   fence plan show nothing. Low grass was meant to fix this and did not.
4. **No paired setting reached the 12-pair bar** (2 to 7 pairs each).

## What to audit, in order
| # | Question | Why it matters | Start |
|---|---|---|---|
| A1 | Why do simulated cattle almost never leave the fence, even on 15% grass? Is that realistic, a missing motive in the cow model, or the low-grass override not reaching the herd? (SEEN: 31 pairs ran at 0.15-0.35 grass, containment stayed 0.98-1.0, escapes 0 to 10 per 90 cow-days. UNKNOWN: whether the herd was actually short of feed.) | Until cows push, the sim cannot rank cue designs | `sim/opsim/cattle/`, `tools/lab/simjob.py` (`ranch-override.toml`) |
| A2 | Is the track-mode violation a firmware bug or the monitor? (SEEN: `pulse_on_standing_animal` at least 884 times in 111 runs, all `motion=track`; none with doppler.) | Breaks a core rule if real | O64; `firmware/common/src/collar.cpp` (tracker update), `sim/opsim/scenario.py` `on_pulse` |
| A3 | `pulse_without_full_audio`: 14 events, all about 10 s of audio when 15 or 20 s was configured. INFERRED: the collar had not yet received the config and used its 10 s default (most are in the first 15 minutes; a few are days in). Confirm, especially the late ones (`000888-sim-542`, collar 18). | Core rule; if the collar can lose its config this is real | `sim/opsim/run.py` (`send_config`), `scenario.py:285` |
| A4 | OpenCollar comparison: 35 of 181 runs have an arm under 10% inside (18 both arms, 15 theirs only, 2 ours only), judged ok. INFERRED: herd starts outside small or moved boxes; theirs only is unexplained. | The comparison is not fair until this is known | `tools/lab/comparejob.py`, `sim/opsim/opencollar.py`; O74 |
| A5 | Is the cow model's lack of response to `response` and pulse level a design gap? | O69, O70 | `sim/opsim/cattle/herd.py`, `params.py` |
| A6 | More GPS error gave *more* charge left (6 of 6 pairs, `soc_min` +0.08 at 6 m) and less mAh. UNKNOWN why. | A battery model that rewards bad GPS is suspect | paired table, `sigma_m` |
| A7 | Is the harness's judging sound? Look for other runs marked ok that should not be (herd-move crashes and fence-plan sizing both slipped through at first). | Silent bad data is the worst outcome | `tools/lab/kinds.py` judges |

## Results as they stand (SEEN, all simulated)
| Finding | Evidence | Use it for a decision? |
|---|---|---|
| Track mode: +0.27 escapes and +2.8 pulses per cow-day, +3 violations | 2 of 2 pairs, 111 violating runs | Yes: keep doppler |
| Warning zone 50 m against 5 m: +0.075 escapes, +5.8 pulses, +122 audio cues per cow-day, lowest charge -0.57 | 4 of 4 pairs | Direction only: avoid very wide zones |
| Audio ramp 5 s against 10 s: more escapes and pulses; 20 s: fewer pulses | 3 of 3 pairs | Needs more pairs |
| GPS mode 1: about 129 mAh/cow-day less (about half), no containment change seen | 5 to 7 pairs | Energy yes; containment untested (see A1) |
| GNSS current 15 to 40 mA: +127 mAh/cow-day; battery size changes charge only | 4 to 6 pairs | Mechanical: measure the real GNSS current |
| Radio SF, TX power, path loss: containment unchanged | 2 to 3 pairs | Consistent with on-collar fence logic |
| Against OpenCollar's core, 146 runs with both arms alive: ours 0.950 inside, theirs 0.895 | paired, difference 0.055 +/- 0.014 | **No**: ours pulses, theirs cannot (O67), and see A4 |
| Our collar with pulse off (training mode) | 7 runs, 0 pulses; 0.903 inside against 0.978 with pulse | Too few; the arm does work |

Passing every time: firmware tests (36), native (18), pytest (7), peer (13), OpenCollar unit and power (16), engine (26),
canary (28 of 28 identical). Herd-move trials: only 4 valid runs, 2 left cows loose.

## Data
All local, gitignored, under `runs/lab/` (670 MB). Nothing here is in git.
| File | What |
|---|---|
| `audit/triaged.csv` | **Start here.** One row per job: bucket, use yes/no/check, factors, pair base conditions, metrics |
| `audit/buckets.md` | Bucket counts with example job ids |
| `audit/report-final.md` | The lab's last report (paired tables) |
| `jobs.jsonl` | The raw record, 1068 jobs (`audit/SHA256`) |
| `jobs/<id>/` | Spec, command, log, and for sims `out/summary.json`, events, pulses |
| `notes/` | Hourly Haiku notes |
| `code/<commit>/` | The pinned code each run used |

Rebuild the sorting: `python tools/lab/triage.py`. Columns: `tools/lab/DATA.md`.

Buckets: 688 clean; flagged 232 (F1-F7; F7 needs a check, F4 has no numbers); thrown out 148 (H1-H6, harness or setup).

## Traps in the data
- Two code commits: `fbac23a4a1` (832 jobs) and `de2f7a81dd` (236). Group by commit.
- **The harness was not pinned.** `tools/lab/kinds.py` changed several times while running (weights, pair axes, low
  grass, battery weather). Records don't store the harness version, so pairs of one setting mix conditions. Order by job
  number and read each pair's `spec.json`.
- Pair base conditions are not in `jobs.jsonl` or `dataset.csv`; `triaged.csv` adds them. Per-level run folders of
  finished pairs are gone, so their events can't be re-read.
- Escapes are tiny counts (a 10-cow, 12-day pair level often has 0 to 4). Standard errors on 2 to 7 pairs mislead.
- Known-issue tags (`known`) are only on the last records.
- The 6 jobs running at shutdown are unrecorded; they would re-run on a start.
- Everything is simulated. The cow model is fitted to little real data; GPS error, radio loss and currents are
  assumptions. The one measurement that would help most is Q15 (a real GPS log).

## Faults in the lab itself (SEEN)
| # | Fault | State |
|---|---|---|
| O72 | A stop from the app did not stick: `Restart=always` brought the lab back in 16 s | fixed in `lab.sh`/`watch.sh`, not run since |
| O73 | Injected faults on `big-rangeland` name a collar the run lacks; 8 runs refused | open |
| O74 | Compare runs with a herd outside are judged ok | open |
| O75 | A herd-move job cut off by a restart leaves its database container running (2 found, stopped, not removed) | open |

## Where to write
One report, `docs/audits/<model>-lab-<YYYY-MM-DD>.md`, findings as proposals (`file:line`, what is wrong, how to
check). Don't rewrite decisions, ROADMAP or PLAN. Earlier notes: [first day](lab-first-day-2026-12-06.md),
[data plan](lab-data-plan-2026-12-06.md), [preliminary triage](lab-preliminary-triage-2026-12-06.md) (superseded by this).
