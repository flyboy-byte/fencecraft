# Cow behaviour model (draft for the owner to correct, 2026-11-26)

Why this exists: the first model got the mechanics wrong. Its cows turned 180° on a coin flip when they heard audio,
started untrained, and had no reason to push the fence beyond "better grass over there". The owner's correction:
cows are simple animals, they don't know where a virtual fence is, they are **trained before going on pasture** to
**stop when they hear the sound** (it means a pulse is coming), and they stop even though nothing is in front of them.

Goal: a herd model good enough to make decisions from (audio length, zone width, pulse level, training days, strip
size, report interval) by comparing runs, not by trusting one run's absolute numbers.

Evidence tags: **REP** reported in a study (check the paper before relying on the number), **INF** Claude's guess,
**OWN** the owner's knowledge. Owner: anything wrong here, say so and it changes.

## 1. What a cow knows
- Nothing about the fence. It only hears the audio and feels the pulse (OWN).
- It can learn *where* cues happened and graze short of that line (REP: cattle approach the boundary less over days
  on a fixed virtual fence). That memory is about a place, so it is wrong after the fence moves (INF).

## Owner's answers (2026-11-26)
- Training is a week in a pen. **The sim assumes cows are already trained.**
- On a pulse a trained cow **just turns**. Cows don't bolt or trot.
- A cow that's out finds her way back to the herd, unless she's far out.

## 2. Training, before pasture (OWN, REP)
- A few days in a small paddock with a real fence and a virtual line inside it.
- Every audio that ends in a pulse teaches the pairing. After training most cows stop on audio alone (REP: cattle and
  sheep studies report most cues ending without a pulse within ~3 days; sheep ~19 % of cues followed by a pulse).
- About 1 in 10 learn slowly or never (INF; REP that individuals vary a lot).
- Model: each cow has a learned strength 0-1 that rises with each pairing and fades slowly without reminders (INF).

## 3. What a cow does when it hears the sound (OWN, REP)
1. **Stops** (freezes, head up) within a second or two, with probability = learned strength.
2. Then stands or grazes in place, and after a short while moves off **away from the direction it was walking**
   (not a clean 180°; it doesn't know where the fence is).
3. If it doesn't stop, it keeps walking: the audio rises, then the pulse. After a pulse most move away fast; a few
   bolt forward through the line (REP: rare, but it is how escapes happen).
- An untrained or slow-learning cow mostly ignores the sound until pulsed.

## 4. Why a cow pushes the line (pressure)
- **Fresh feed past the line**, strongest right after a strip move or when the paddock is grazed down (OWN/INF).
- **Herd mates on the other side**: a cow that is outside pulls others; cattle follow (REP: social facilitation;
  followers through a virtual fence is a known escape route).
- **Water, shade at midday, being pushed by a dominant cow** (INF).
- Normal grazing walks a cow into the zone now and then with no motive at all.

## 5. Outside the line
- An escaped cow wants back to the herd: it walks along the line toward the group (INF). The collar does not cue it
  while it heads back in (firmware rule), so it can come back through.
- If several are out, the group outside can pull more out (INF).

## 6. Normal day (REP for cattle on pasture)
- Grazing ~8-10 h a day in bouts, biggest at dawn and late afternoon; resting and chewing cud midday and at night.
- Walking a few km a day; trips to water 2-4 times a day, often as a group.
- The herd keeps loosely together; leaders start moves, others follow.

## 7. What a run must report for decisions
Per setting: audio cues and pulses per cow per day (and how fast they fall), cows pulsed at the daily cap, escapes per
week and how long out, time to settle after a strip move, cows that never learn. Battery and radio numbers stay in
the summary for the firmware, but they are not the point of these runs.

## Checked against published studies (2026-11-26, web search; numbers as the papers or summaries report them)
| Claim | Evidence |
|---|---|
| Trained cattle get a pulse on ~5 % of warnings | Pulse-to-warning ratio fell from 17.9 % in training to 5.2 % grazing ([review, MDPI 2025](https://www.mdpi.com/2673-933X/5/2/21)). **Calibration target for the sim** |
| Cattle respond correctly to most warnings | 74.5 % of 4,378 audio cues over 44 days, 20 head ([Campbell et al. 2018](https://www.sciencedirect.com/science/article/abs/pii/S0168159117303295)) |
| Learning takes a few days | Most learn in the first 3 days ([Nofence manual](https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/learning)); 2-4 days ([MDPI Animals](https://www.mdpi.com/2076-2615/16/17/2732)) |
| Herd mates react to each other | Steers stopped or turned on ~3.8 cues before their first pulse; one cow's pulse made the group retreat ([Colusso et al. 2020](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7554306/); [riparian trial](https://doi.org/10.3390/ani9010005)) |
| Wanting to stay with the group helps them turn back | Same papers; [CSIRO summary](https://research.csiro.au/livestock/our-focus/behaviour-and-welfare/social-facilitation-of-virtual-fencing/) |

The sim models herd mates within 15 m: they half as often fail to stop if one nearby has stopped, and half of them pause
when one nearby is pulsed (both INF numbers).

## Changes to the safety checker
- 2026-11-26: "pulse on a standing cow" was mean speed under 0.1 m/s over 10 s. That counted a cow grazing in stop-go
  steps as standing, so every grazing cow looked like a violation. Now: no movement at all for 10 s. Changed while
  testing the track strategy (#54), which pulses slow grazers; recorded here so it isn't a quiet retune.

## Spatial memory (added 2026-11-26)
Each cow remembers the last 8 places it was warned, fading with a 2-day half-life, and grazing toward those places
loses its appeal within 20 m. The direction is REP (approaches fall over days on a fixed line); the numbers are INF.

## First strategy comparison (#54, 2026-11-26)
`python -m opsim.compare` runs each setting on the same herd. "careful" = default cow model; "pushy" = weak memory
of warnings and strong pull of grass (MEMORY_AVOID=0.2, GRASS_PULL=8); "poor" = pushy and worse trained.
doppler = current firmware (GNSS speed over 0.3 m/s); track = progress toward the line over 45 s.

100 cows x 4.0 days, 1 seed(s)

| Strategy | Safety violations | Inside fence | Out with no warning, min/cow/day | Warnings/cow/day | Pulses/cow/day | Pulses per warning (studies ~0.05) | Pulses on a cow already turning back | Escapes |
|---|---|---|---|---|---|---|---|---|
| doppler-careful | 0 | 1 | 0.04 | 9.86 | 0.14 | 0.0142 | 3 | 0 |
| track-careful | 0 | 1 | 0.04 | 69.64 | 2.277 | 0.0327 | 205 | 30 |
| doppler-pushy | 0 | 0.9997 | 0.38 | 25.22 | 0.287 | 0.0114 | 4 | 0 |
| track-pushy | 0 | 0.9993 | 0.53 | 76.71 | 2.63 | 0.0343 | 201 | 34 |
| doppler-poor | 0 | 0.9995 | 0.62 | 32.9 | 0.573 | 0.0174 | 10 | 0 |
| track-poor | 0 | 0.9998 | 0.16 | 80.76 | 2.705 | 0.0335 | 228 | 59 |

Reading: the track strategy as first built warns 3-7x and pulses ~10x as often, pulses many cows already turning
back, and doesn't reliably cut time out with no warning. Doppler stays the default. Silent drift with doppler is real
but small here (0.04-0.6 min/cow/day). Next idea to test: doppler as now, plus audio only (never a pulse) for a slow
creep detected over a longer window.

## Herd rhythm (added 2026-11-27)
The herd has an activity that follows the time of day (grazing peaks at dawn and late afternoon, rest in the midday
heat and most of the night); 3 in 4 cows join what the herd is doing when they change activity. About 1 in 10 cows are
leaders: when the herd gets thirsty they set off for water and the rest follow over the next few minutes, so the herd
strings out. On hot middays the resting herd walks to the nearest shade, even if it's past the fence.

Checked against studies by `tests/test_world.py` (3 days, 40 cows): sim 11.3 h rest, ~10 h grazing, 5.4 km/day.
| Study | Reported |
|---|---|
| [Vandermark review](https://journals.uair.arizona.edu/index.php/jrm/article/download/19839/19466) (as summarised) | ~7 km/day, 7-9 h grazing, ~11 h rest |
| [Cunningham et al. 2024, USDA-ARS](https://ars.usda.gov/ARSUserFiles/30123025/Publications/2024/Cunningham%20et%20al%202024_Smart%20Ag%20Tech_Optimal%20device%20for%20cattle%20activity%20budgets.pdf) | 8.3 h grazing; measured distance drops ~4 km as the GPS interval grows from 10 s to 15 min |
| [Brennan et al. 2020](https://core.ac.uk/download/345015251.pdf) (as summarised) | 8.7-10.5 h grazing, heaviest morning and evening |
| [Nebraska 2018](https://Beef.unl.edu/documents/2018-beef-report/2018-24-Effects-of-Movement-and-Activity-Behavior-in-a-Pasture-System-Compared-to-Time.pdf) | Daily distance falls the longer cattle are in a pasture (spatial memory) |

