# Monil-rancher audit and current state, 2026-12-01

Status: **PROPOSED** (Claude, 2026-12-01). Owner asked: "audits for what a rancher who uses Monil expects to see, as well as
current state, underbuilt or overbuilt etc." Findings are proposals; the owner picks. Ordered work is in PLAN §7.

**How this was done.** (1) Monil's public US help pages re-read today (11 pages + 6 follow-ups, list at the end) on top of
[monil-cattle-collar.md](../research/ref/monil-cattle-collar.md) and [commercial-app-screens.md](../research/commercial-app-screens.md).
No Monil app was installed; no Monil user was asked. (2) Our app walked at phone width (390 px, Chromium/Playwright) on
the live demo (release `c6ba38c`) and on a **new sandbox made from the laptop** (demo preset, 2026-12-01 19:36 UTC).
(3) The 2026-12-01 build tried for real in that sandbox at 240x: two paddocks drawn, one split, notes, a three-step
rotation (0.25 d each), drills, then a guided move and strip grazing (results in §3).

Evidence tags: **DOCUMENTED** = Monil's own page says it · **REPORTED** = press or store listing · **INFERRED** = Claude's
reading of what a Monil user would expect. "Seen" = in our app today, on screen.

## 1. Short version
1. **The paddock work (#100) is invisible on the public demo.** The live ranch has 0 saved paddocks, no rotation, and its
   fence is called "sim owner". A visitor never sees chips, the paddock page, rotation or guided moves unless they make a
   sandbox. Cheapest high-value fix: give the live ranch 3-4 named paddocks and let its daily move run as a rotation.
2. **"Learned the fence" says 25 of 30 are still learning** on a herd that has run the same line for days. A Monil user is
   told training takes about a week and is done "when shocks decline"; our screen reads like a failed product. The rule
   (no pulse in the last 20 warnings) can't be met at ~1 pulse a cow a day. Change the rule, the wording, or both (§4 A).
3. **Training is the Monil user's first week and we have no training flow.** Monil documents a 3-phase week (adapt 1 d,
   exposure 2 d, control 4 d) in a small physically fenced pen, and a per-animal check that each has *heard the sound and
   felt the pulse*. We have the data (warnings, pulses per cow) but no screen that answers "has every cow met both?".
4. **Per-animal fence on/off is missing.** Monil's move flow is per animal: Add / Remove / Move, and "remove her from the
   fence before you trailer her or take her into the barn". We move the whole herd, or a group. A rancher hauling one cow
   to the vet today has no way to stop her collar treating the trip as an escape.
5. **Map first screen is busier than Monil's and hides paddocks.** Monil: dots green inside / red outside, two tabs. Ours: a
   7-state legend that sits over the map permanently, 5 map buttons, and the view frames only the current fence ("Show
   all" also fits only the fence), so other paddocks sit under the top cards or off screen.
6. **Overbuilt for a Monil user** (fine to keep, but tuck away): the sandbox Herd tab repeats the simulator panel from the
   Ranch tab; More holds a 30-row per-animal table *and* a 30-row collar health table *and* history charts; "Advanced:
   send a fence straight to the collars" on the Fence tab.
7. **The 2026-12-01 build works end to end in a real sandbox**: paddocks, split, notes, rotation starting its own move
   (§3). Rough edges found: "day 1 of 0.25", a paddock turns "resting" while the herd is still standing in it, the
   rotation calendar mixes "Day 1" with "Jun 29", map chips under the top cards can't be tapped.

## 2. What a Monil user does and expects, against our app
Present = there and works · Under = there but weaker or confusing · Missing · Over = we have more than they'd look for.

### Daily
| # | What they do or expect | Basis | Us | Verdict |
|---|---|---|---|---|
| D1 | Open the app to a map: each animal a dot, **green inside, red outside** | DOCUMENTED (moving page) | Dots in 7 states; the legend (OK, Cued, Outside, Check collar, Not heard, Waiting for GPS, Waiting for fence) is always open over the map | Under: right states, too loud. Collapse the legend to a "?" and lead with green/red |
| D2 | Alerts behind an icon on the map | DOCUMENTED | Alerts tab + top card "No open alerts"; "Since you last looked" summary | Present (ours richer) |
| D3 | **Push** for escape, animal stuck, calving | DOCUMENTED | Push built (ntfy), escape/many pulses/base offline always pushed; **off on the demo** | Present in code; stuck = "Hasn't moved"; calving missing (#62) |
| D4 | In-app: fencing paused (pulse limit), low battery, offline > 2 h, motionless, less active, heat, tight collar | DOCUMENTED (thresholds: offline 2 h; heat needs 2 weeks of data) | Low battery ✓, not heard ✓ (ours sooner), hasn't moved ✓, **no "pulse limit reached: audio only now"** (firmware stops pulsing at 20/24 h; app alerts at 5 "check on it" and never says the pulse is off), less active / heat / tight collar ✗ | Under: add "Pulse paused" when a collar reaches the firmware cap; activity ones need ACTIVITY data (§6b) |
| D5 | Tap an animal: battery and its age, how long fenced, position age, settings; **re-enable fencing** after a pause | DOCUMENTED (S, alerts page) | Cow sheet: battery, heard, 24 h warnings/pulses, fence running, 14-day charts, track, record (tag, class, born, notes), "330 m NE of you" | Present, ours richer. No "re-enable" (ours re-enables itself: by design) |
| D6 | Escape: cues stop, the collar keeps reporting; watch her live; fence re-arms once **3 m** back inside; written check-list (terrain, narrow corner, water outside, grazing pressure, fit) | DOCUMENTED | Escape state after 3 zones (firmware), re-arms 5 m inside; Escaped alert; track on the cow sheet | Under: no check-list on the alert, no "where the escapes happen" (we have pulse places; no escape heat) |
| D7 | GPS too weak → fence paused, dot turns green when back | DOCUMENTED | "Waiting for GPS" state and dot | Present |
| D8 | Fence works with no mobile signal; positions catch up later | DOCUMENTED | LoRa base, fence on the collar; app opens offline with last data and its age (A3) | Present (better) |

### Weekly and occasional
| # | What they do or expect | Basis | Us | Verdict |
|---|---|---|---|---|
| W1 | Fence list; **new fence starts as a square**, drag posts, + adds, trash deletes; keep-outs the same way | DOCUMENTED | Saved paddocks; draw by tapping corners, snapping, undo, keep-outs, acres while drawing | Present; a square to drag is easier with a thumb (INFERRED) |
| W2 | Fence sheet: area, length, collars in it with last heard and a dot | DOCUMENTED (S) | Fence card: acres, miles, "Which collars?" per-collar delivery | Present |
| W3 | Move: open the fence → Move → **Add / Remove / Move** animals; arrivals get no cue; green when the new fence is on | DOCUMENTED | Move herd (open, wait, close; or guided), groups with their own fence, rotation plan | Present for herds, **missing per animal** (see W4) |
| W4 | **Remove an animal from fencing** before trailering, the barn, dense forest; re-add after a few minutes in open sky | DOCUMENTED | Nothing per animal. Groups need a paddock; retire hides the collar | **Missing**. Proposed: "Off fence" on the cow sheet (collar gets an empty fence = safe state, no cues), "Back on" puts her on the herd's |
| W5 | Training week: 50 × 50 m physically fenced pen for 10 head, virtual line 2-5 m inside, 3 phases, check each animal **heard the sound and felt the pulse**, remove non-learners and retry | DOCUMENTED | Herd tab: Learned 5 / Still learning 25 / Too few; per-cow 7-day warnings, pulses, answered | **Missing** as a flow, **wrong** as a verdict (§1.2). Proposed: a Training card: day N of 7, per cow ✓ heard ✓ felt, "turns back on sound X %" |
| W6 | Sort the animal list by battery | DOCUMENTED (battery page) | More → Collar health sorted worst first; Herd tab sorted by status | Present |
| W7 | Assign collar to an animal (QR or list), unassign; collar ID faces forward | DOCUMENTED | Record on the collar (tag, class, born, notes); no separate animal, no swap | Under: when a collar moves to another cow the history goes with the collar, not the cow. Matters once hardware exists |
| W8 | Members: admin / editor / reader, invite by code; all members get escape pushes | DOCUMENTED | One password; public view-only demo | Missing (known R2; before multi-user) |
| W9 | Grazing heat map (hexagons) | DOCUMENTED (S) | 24 h grazing heat | Present; longer windows missing |
| W10 | Heat (estrus), calving, rumination, activity | DOCUMENTED (marketing), REPORTED | None | Missing (#62; needs ACTIVITY messages, PLAN §6b) |

### What a Monil user would not look for (over, for them)
| Ours | Note |
|---|---|
| Strip grazing, rotation plan, guided moves, rest targets, paddock split | Monil says "planned" for rotation. **Not over**: this is where we lead; the owner chose it (#100). Keep, but it has to be visible (§1.1) |
| Delivery counts "30 running · 0 stored · 0 not yet received" | A Monil user sees only green dots. Keep the counts, lead with one line ("On every collar") |
| More tab: history charts + per-animal table + collar health table, each 30 rows | Three long tables on one phone screen. Proposed: one table with a column picker, or collapse two |
| Sandbox Herd tab repeats the simulator's "Herd movement" panel (also on Ranch) | Duplicate; keep it on Ranch only |
| "Advanced: send a fence straight to the collars" | Fine for admins; hide for others |
| Signal dBm column | Rancher can't act on dBm; show "weak / ok" |

## 3. The 2026-12-01 build, tried for real (sandbox, 240x)
| Feature | What happened | Verdict |
|---|---|---|
| Draw two paddocks by API, split one, notes | Created; split gave "East A" / "East B" (14.5 ac each) with "no water inside" warnings; notes saved and shown on the paddock page | Works |
| Water marks | Added "Windmill" in North, "East tank" in East A; North page shows "1 water" | Works |
| Paddock chips | Four chips; at the default view North's chip sits under the top cards and East's off the right edge; a tap on a chip under the cards hits the card ("intercepts pointer events") | **Bug** (UI) |
| "Show all" | Fits the current fence only, not the paddocks | Under |
| Paddock page (North) | 29 acres, 1 water, "0.0 days grazed, 90 d", 0 stays, Move herd here, Strip graze, Split, Edit, Notes | Works; "0.0 days grazed, 90 d" reads oddly; paddock outline hard to see on aerial (grey-blue line) |
| Rotation plan, 3 steps × 0.25 d | Started; after 6 ranch hours it started the move to North on its own ("Opened for North", 30/30 running) | Works (see results below) |
| Top card | "Herd in Starting paddock · **day 1 of 0.25** · then North" | **Bug**: fractional days |
| Rotation calendar | Rows "Day 1 → Day 1"; axis "Jun 29 / Jul 27"; "The plan ends Jun 2" | **Bug**: sandbox mixes Day N with dates |
| Paddock status during the move | Starting paddock flips to "resting" the moment the opened fence goes out, with the herd still on it | Bug (small) |
| Drills | gps_off on #1005, muddy_panel on #1010 queued (`{"queued": ...}`) | see results |

**Results, ranch time on the sandbox's clock:**
- **Rotation, Starting → North:** the move began on its own when Starting's 6 h were up. It finished about 12 ranch hours
  later, with no help from me and no lane needed. During the close one cow (#1000) was "outside when the fence switched
  on (not cued)"; the alert cleared on its own later.
- **Rotation, North → East A:** East A is the *east* half after the split, and it doesn't touch North. The plan waited
  and raised "Rotation needs you … draw a lane", as designed. It only found this 12 ranch hours in, not when the plan was
  made.
- **Guided move by hand, North → East A** (with a lane): refused first with two warnings, "2 would start in the warning
  zone" and "no water in the new paddock". Accepted with `accept_warnings`. The first step went out ("Guiding to East A
  (1)", 30 of 30 running). Then it sat for 2.5 ranch hours or more on "Waiting to hear where 1 cow is" and then "… 3
  cows are". **Not finished when this was written**; the outcome is not recorded here.
- **Drills:** gps_off on #1005 raised "No GPS … 17 min" and cleared. Whether muddy_panel (#1010) shows in battery trend
  was not checked.
- **Not tried live:** strip grazing; seeing snapping in a browser (drawing by hand).

## 4. Current-state findings, ordered (proposals)
**Fixed with this audit (2026-12-01, small and unambiguous):**
- A rotation no longer moves the herd into a paddock with **no water marked** on its own. Before, it accepted every
  warning; in the sandbox a 3-step plan would have shut the herd into dry East A for its days with no alert. Now it
  waits and says why ("Rotation needs you: East A has no water marked inside…"); other warnings (warning zone) are still
  accepted. Test in `test_rotation_plan_moves_the_herd_on_when_its_days_are_up`.
- Top card shows hours for a step under a day ("4 h of 6 h"), not "day 1 of 0.25".
- Rotation calendar uses "Day N" on a sandbox's own clock (was "Jun 29").
- "Show all" fits the fence, every saved paddock and every cow.
- "1 pulses" → "1 pulse".

**Proposed, in order (owner picks):**
| # | What | Why (from §2-3) | Size |
|---|---|---|---|
| 1 | **Paddocks on the live demo**: 3-4 saved paddocks (water in each) and the daily move run as a rotation instead of "sim owner" strips | §1.1: the public never sees #100. Overlaps PLAN step 7 ([demo-rotation-scope](../history/scopes/demo-rotation-scope.md)); owner said "idk" 2026-11-30, so **owner's call** | M |
| 2 | **Learned = turns back on sound**: share of warnings with no pulse over 7 days, learned at ≥ 90 % (live herd today: 369 warnings, 32 pulses = 91 %), and the per-cow line "heard ✓ felt ✓ · turns back on sound 91 %" | §1.2, W5. Today's rule shows 25 of 30 "still learning" on a settled herd | S |
| 3 | **Training card**: "Training day N of 7", phases as Monil's, per cow heard/felt, a "Draw a training pen" helper (~50 × 50 m per 10 head, line 2-5 m inside a real fence) | W5; the Monil user's first week | M |
| 4 | **Off fence / Back on per animal** (cow sheet): trailering, barn, vet. Engine: that collar gets no fence (collar safe state: no cues); "Back on" gives her the herd's | W4, DOCUMENTED Monil flow; we can't today | M |
| 5 | **"Pulse paused" alert** when a collar reaches the firmware's 20 pulses in 24 h (audio only until the window rolls) | D4; the collar already does it, the app never says so | S |
| 6 | **Map first screen**: legend folded behind "?", green/red first; chips under the top cards must be tappable (fit with padding for the overlays) | D1, §3 chip bug | S |
| 7 | **Rotation: check the plan when it's made** (lane needed, no water, paddock gone) and show it on the plan, not hours later as an alert | §3: North → East A needed a lane, found 12 ranch hours in | S |
| 8 | **Guided move and one silent cow**: every step waits for every cow's fresh fix ("Waiting to hear where 1 cow is"); with 5.8 % radio loss or one GPS drill a step can wait a long time. Step when all but one are heard and that one's last fix was well clear of the new back line | §3 guided run | S-M |
| 9 | Paddock status "resting" only once the herd has left it, not when the opened fence goes out | §3 | S |
| 10 | Escape alert carries Monil's check-list (watch her, check corners/water outside/fit) and a link to where escapes happen | D6 | S |
| 11 | Trim for the phone: sim panel only on Ranch; More's three 30-row tables into one with a picker; signal as weak/ok, not dBm | §2 "over" | S |
| 12 | One cow outside when a fence switched on during the rotation's move (#1000, "outside when the fence switched on (not cued)", cleared later): the M3-type miss recurs on real runs | §3; earlier trials 1 in 240 closes | watch |
| Later | Animal separate from collar (swap a collar, keep the cow's history) · members and roles (R2) · activity, heat, calving (#62, needs ACTIVITY) · longer heat-map windows | W7, W8, W10, W9 | M-L |

## Sources (read 2026-12-01)
Monil US support: [faq](https://www.monil.com/us/support/faq) · [alerts](https://www.monil.com/us/support/alerts-app) ·
[training](https://www.monil.com/us/support/animal-training) · [moving](https://www.monil.com/us/support/moving-animals-between-virtual-fences) ·
[drawing](https://monil.com/us/support/draw-trainingfence) · [escapes](https://www.monil.com/us/support/escapes) ·
[members](https://www.monil.com/us/support/invite-new-members) · [how the fence works](https://www.monil.com/us/support/virtual-fencing-function) ·
[training fences](https://www.monil.com/us/support/tips-training-fences) · [symbols](https://www.monil.com/us/support/symbols-description) (legend is an image, not read) ·
[assigning](https://www.monil.com/us/support/assigning-devices) · [get started](https://www.monil.com/us/support/quick-guide) ·
[battery](https://www.monil.com/us/support/battery-charging) · [GNSS](https://www.monil.com/us/support/gnss-signal) ·
[fitting](https://www.monil.com/us/support/attach-collars). Not read: create-user-org, turn-on-add-app.
Screenshots: throwaway, in the session scratchpad (not committed).
