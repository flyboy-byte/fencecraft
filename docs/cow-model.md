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
