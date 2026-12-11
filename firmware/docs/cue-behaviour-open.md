# Cue behaviour: open until hardware (2026-12-11)

**Status: OPEN by the owner's choice (#135).** When the collar sounds and when it pulses, outside the basic boundary
rule, is not decided. It is decided after a reasoned pass **with hardware in hand** (real GPS tracks first, then
cattle). Until then:
- **Firmware:** today's behaviour stays as built, labelled *interim*. No cue-rule work on hypotheticals. Keep the code
  simple enough that any model below can replace it.
- **Hardware:** no hardware decision may depend on which model wins. The pulse board only charges and fires on the
  firmware's ARM/FIRE; it knows nothing of fences, escapes or heading. Every model below needs no more than one pulse
  per charge (~2-3 s on v1) and at least 5 s between pulses, which v1 supports. Keep it that way.

Owner (2026-12-11): "I'm scared to lock this in ... I don't want to lock in hardware decisions based on something I
can't simulate or don't have any knowledge about." Also: the safety rules are "all a mess", grown from ideas turned
leanings and agent audits.

Evidence tags: **DOC** a published study, **VENDOR** a vendor's own docs or a study of its product, **REPORTED** trade
press, **CODE** our firmware, **INF** reasoning, **NONE** nothing found.

## 1. The five concerns, kept apart
| Concern | Question | What protects it today |
|---|---|---|
| GPS uncertainty | Is the collar sure enough to blame her? | warning zone 15 m; heading filter; standing never pulsed; fix quality gate; bad GPS → SAFE |
| Learned boundary behaviour | Can she predict and stop the cue? | full sound before any pulse; sound stops when she turns |
| Fence activation | A fence switched on around a cow already outside | way-home sound only, never a pulse (#123) |
| Escape recovery | What happens once she is out | 2 pulses then ESCAPED; then guided home by heading, sound then pulse beyond 5 m (#112, #124) |
| Exposure limits | How much, at most | 2 per event, 20 per rolling day, 5 s apart, 1 J ceiling (#113) |

## 2. Interim behaviour as built (CODE, `firmware/common/include/op/limits.hpp`, `cue.hpp`; manual §2)
| Situation | Sound | Pulse | Origin |
|---|---|---|---|
| In the warning band, heading out | rising 5-20 s | 1 after each full sound, 2 max | owner #6; "2" Claude #31 |
| 3rd sound cycle | yes | none → ESCAPED | Claude #31 |
| Escaped, within 5 m outside, heading away | yes | never | Claude #124 (made because a test broke) |
| Escaped, beyond 5 m, heading away (30 min) | yes; after 2 turns a 3 s beep | yes, 2 per escape | owner #112; numbers Claude |
| Fence switched on around her, heading away | yes | never | #123; reason written by Claude |
| Standing still | no | never | Claude #32 |
| Bad GPS, battery < 15 %, cell > 60 °C, no fence | no | no | Claude, gap audit |
| Pulse board fault | — | harmless: skip one; dangerous: off | owner #131 |

The limits file labels its values PROPOSED (Claude, gap audit); none of the numbers was chosen by the owner.

## 3. What the evidence says
**Welfare turns on control, not on caution.**
- Sheep given a predictable pulse they could not avoid had higher cortisol and body temperature; once they learned to
  stop or turn, the stress response was minimal (Kearton et al. 2020, Front. Vet. Sci. 7:580523). DOC
- Predictability and controllability should not be low; low P/C risks learned helplessness; intermediate is optimal
  (Lee, Colditz & Campbell 2018, Front. Vet. Sci. 5:187). DOC (a framework, no experiment)
- Sheep learned the sound-pulse pairing in ~8 interactions and answered sound alone by day 3; 19 % of sounds were
  followed by a pulse (Marini et al. 2018). Half of cattle answered the sound after ~6 interactions (cited in Lee 2018). DOC
- So the pulse to design against is **one she cannot stop by her own action**: from GPS error, or with an obstacle
  between her and where the collar wants her. INF

**How others handle escapes.**
| System | Escaped animal | Strength |
|---|---|---|
| Nofence | after 2 sound+pulse cycles: escaped, all cues off, farmer alerted; no cue for walking back in; the fence re-arms when she is back and approaches the line | VENDOR (goat field study on older firmware; Nofence site: no penalty for coming back) |
| eShepherd (Gallagher) | stops pulsing beyond the boundary, "will create a new boundary and gradually move the animal back"; escape alerts to the farmer | REPORTED (The Western Producer, 2024); Gallagher NSW inquiry answers (search snippet only, not read) |
| OpenCollar | welfare shut-off after 3 escape cycles in 24 h | repo note, 2026-12-07 |
| Fencecraft (interim) | pulses by heading away while outside | CODE |

No other system found pulses an escaped animal by her heading.

**Real pulse counts** (VENDOR, Nofence trials): worst single cow 8 pulses in a day, on day 1 of training; trained steers
~0.65 pulses and ~15 sounds a day; pulse share of sounds 17.9 % in training, 5.2 % grazing. Our cap of 20 a day sits
~2.5× above the worst cow-day observed.

**The herd** (DOC): cattle respond to virtual lines as a herd, through leaders (social facilitation, 2020); herd
cohesion can override the learned boundary and cause breaches (Animals 2025). A cow pulled out by the herd and pulsed
to return alone has little control. INF

**Physical outer boundary:** researchers recommend one because virtual fencing is not 100 % effective (Campbell/Lee and
others). DOC

**Nothing found on:** a fence switched on over animals; obstacles on the way home; panic or flight handling
(eShepherd mentions a feature, docs not readable); GPS-error rules. NONE

## 3b. Dose counts, also interim (#135, owner 2026-12-11)
2 pulses per event, 20 per rolling day and 5 s between pulses are PROPOSED (Claude), firmware-only, and lock no
hardware. Evidence: the worst real cow-day seen was 8 pulses (Nofence trial, VENDOR). The 5 s gap rules out a pulse
train by default, so "1 J per pulse or per shock" (#113) is per pulse for now; the v1 charger could recharge a 0.25 J
pulse in ~0.5-0.7 s and full charge in ~1.5-2 s at a 3.0 V cell (INF from `hardware/stimulus/sim/out/charger.json`,
~0.35-0.55 W into the store), so hardware keeps both open. The 1 J ceiling is the owner's (#113) and is not interim:
v1 goes lower freely in firmware (0.25 / 0.5 / 0.73 J) and higher only by swapping C6B and retuning the OV cut.

## 4. Models to choose between (after hardware)
| Model | Cues | For | Against |
|---|---|---|---|
| A. Release (Nofence) | at the line; 2 pulses, then off and an alert | precedent; simple; no pulse outside | lowest containment; the rancher fetches every escape |
| B. Heading way home (interim) | A, plus sound then pulse while she heads away outside | your #112 intent; no radio needed | no precedent; a detour around wire or a creek reads as "away": a pulse she can't stop |
| C. One rule + recovery fences (eShepherd-like) | cues only at a fence edge; escape → collar draws a small fence around her and slides it home | one learned rule everywhere; sideways moves never cued; covers new fences (#123) and the outer ring (#111) | new firmware; eShepherd's version is reported, not specified; can still corner her against wire |

Claude's leaning (PROPOSED): C. Not a decision.

## 5. What settles it, cheapest first
1. **GPS tracks** from the phone collar and a Wio worn or carried near fences: how often heading and position are
   wrong near a line (settles the certainty rules for every model).
2. **The same tracks replayed** (`tools/walk_replay.mjs`) through each model: how often each would cue or pulse when it
   shouldn't.
3. **First cattle, sound only** inside a physical fence: how they meet a line, how escapes happen (herd pull, panic).
4. Then pick the model and the numbers with the owner, and write them into decisions.

## Sources
- Kearton et al. 2020: https://pmc.ncbi.nlm.nih.gov/articles/PMC7733987
- Lee, Colditz & Campbell 2018: https://pmc.ncbi.nlm.nih.gov/articles/PMC6110809
- CSIRO, is virtual fencing welfare-friendly: https://research.csiro.au/livestock/our-focus/behaviour-and-welfare/is-virtual-fencing-welfare-friendly
- Social facilitation in beef cattle (2020): https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7554306/
- Social facilitation and introduction methods (2024): https://doi.org/10.3390/ani14101456
- Individual factors in adaptation (2025): https://www.mdpi.com/2076-2615/16/17/2732
- Nofence goats field study: https://www.sciencedirect.com/science/article/pii/S0168159122002131
- Nofence, how it works: https://www.nofence.com/en-us/knowledge-hub/articles/how-the-virtual-fence-works/
- Nofence dairy stress indicators (2024): https://www.ncbi.nlm.nih.gov/pmc/articles/PMC10889741/
- Two groups with adjacent boundaries: https://academic.oup.com/tas/article/doi/10.1093/tas/txag138/8790346
- eShepherd (The Western Producer, 2024): https://www.producer.com/?p=286779
- Gallagher answers to the NSW inquiry (2024): https://www.parliament.nsw.gov.au/ladocs/other/19960/Answers%20to%20supplementary%20questions%20-%20Gallagher%20-%2026%20July%202024.pdf (not readable by our fetcher)
- Repo digest: `hardware/docs/welfare-and-stimulus.md`
