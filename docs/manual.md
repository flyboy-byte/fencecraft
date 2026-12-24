# Fencecraft manual: how it all works, with truth tables

This is for the owner: one place that says what each part does and what you should see. Written 2026-12-02, updated
for W2-W4 the same day (checked against release `7801f72`; move section updated 2026-12-04). The code is the truth: each table names the file it comes from, so a table that disagrees
with its file is a bug in this manual. Detail lives in the room docs (firmware-spec, engine.md, guided-move.md).

## 0. The app, tab by tab (checked against `app/web` 2026-12-05)
| Tab | What it is for | Main actions |
|---|---|---|
| Map | where every cow is, the fence, paddocks (tinted by rest), saved lanes (orange), water and marks; one status card on top | tap a cow or paddock; Layers (heat map, the simulator's true positions in a sandbox); Play back |
| Fence | the herd's fence and how far it has reached the collars; saved paddocks; Move herd; rotation plan; strip grazing; groups' fences | Draw a paddock, Move herd here, Plan a rotation (with Draw lane), Strip graze, Put the herd here now |
| Alerts | what needs you, newest first; each says if it reached the phones | Seen; alert settings (which go to the phone) |
| Herd | every cow with her state, filters (OK, learned, still learning, to check), the training week card, groups | tap a cow for her page: track, days, pulses, learning, Off fence, spare collar, retire |
| More | ranch facts, collar health table, weekly report, exports (positions, events, fences, grazing record), settings | Weekly report, downloads, Log out, Log out everywhere |
| Ranch (sandbox only) | your private ranch's clock and settings: speed, fast-forward, drills, presets, Start over | Speed, Skip ahead, drills, Start over |

### Words used here
| Word | Means |
|---|---|
| Fence version | the number the engine gives each fence it sends; a collar reports the one it runs |
| Stored / running | a collar has a fence in memory (stored) but switches to it only at its start time (running) |
| Warning zone | the band just inside the line (default 15 m) where a cow heading out hears the rising tone |
| Report interval | how often each collar sends its status (default 10 min); data on the map is at most about that old |
| SAFE | the collar gives no pulse: no fix, no fence, low battery, a fault or too hot (section 2c) |
| Escaped | the collar stopped cueing: she went past 3 zones, or ignored 3 rounds of warning (section 2a) |
| Paddock / herd fence / lane | a saved shape / the fence the herd's collars run now / a strip joining two paddocks for a move |
| Stay | one spell of the herd in a paddock, from its fence switching on to the next one |

## 1. The pieces, in one line each
| Piece | Where | Does | Never does |
|---|---|---|---|
| Collar | `firmware/common` | Holds its fence, checks every GPS fix, sounds and pulses by itself, reports every 10 min | Takes a pulse order over the air |
| Base radio | `firmware/common/src/base_radio.cpp` | Passes reports up and fences down; handles collar timing | Decide anything about cows |
| Base agent (Pi) | `base/agent` | Stores every report on disk before confirming it; restores the radio after a restart | Lose a report once it said "stored" |
| Engine | `server/engine` | Database, alerts, fences, moves, rotations, the app's API | Steer a cow; send a pulse |
| App | `app/web` | Map, cows, fences, moves, alerts, history (phone first) | Work without the engine |
| Simulator | `sim/opsim` | Cows, land, weather, the real collar firmware on each cow, a simulated radio | Tell a cow where to go (#97) |

**The one rule above all:** the fence decision is made on the collar. If the radio, base, engine or phone dies, every
collar keeps its last fence and keeps working.

## 2. The collar

### 2a. What state is she in?
*Source: `firmware/common/include/op/cue.hpp`, firmware-spec §5*

**Interim (#135):** the escaped, way-home and new-fence rows below are as built, not decided; they stay open until
there is hardware in hand ([cue-behaviour-open.md](../firmware/docs/cue-behaviour-open.md)).

| State | Means | Sound | Pulse | App colour |
|---|---|---|---|---|
| IDLE | Inside, nothing happening | no | no | green "OK" |
| WARN | In the boundary zone and heading out: rising sound (5-20 s) | yes | no | amber "Cued" |
| PULSING | The sound ran its whole scale and she still headed out: one pulse | after it | **one** | amber "Cued" |
| ESCAPED | More than 3 zones out, or the third zone's sound ran out. Heading further away from the warning zone on, for 30 min: guided home (sound from the zone, never a pulse inside 5 m outside; beyond that, sound then a pulse; silent as soon as she turns; the warnings are remembered across her turns, so after 2 warned turns away the next one is a 3 s beep and then the pulse; 2 pulses at most per escape) | when guiding | when guiding | red "Outside" + alert |
| OUTSIDE_ON_ACTIVATION | A new fence switched on while she was outside it. More than 5 m outside and heading further away, for 30 min: the rising sound, silent as soon as she turns; never a pulse (#123). Leaving SAFE outside stays silent | when guiding | **never** | red "Outside" + alert |
| SAFE | Something is wrong (below): no cues at all | no | no | purple "Check collar" (or blue while waiting for GPS/fence) |

### 2b. When does she get a pulse? All must be true
*Source: firmware-spec §6, `limits.hpp`*

| Condition | Value |
|---|---|
| The sound has played its full scale this zone | 5-20 s, set over the air within limits |
| She is still heading out | speed ≥ 0.3 m/s and ≥ half of it outward, on 2 fixes running |
| She is moving | standing still 10 s ends the whole cycle: **a standing cow is never pulsed** |
| The zone is 1 or 2 | zone 3 ends in ESCAPED, never a third pulse (max **2 per event**) |
| Fewer than **20 pulses in the last 24 h** | rolling, kept in flash through reboots |
| ≥ 5 s since the last pulse | |
| Good GPS | HDOP < 2.0, ≥ 6 satellites, fix under 5 s old |
| Not SAFE, not ESCAPED, not training mode | training mode = sound only |
| Pulse board self-test OK | capacitor voltage checked before firing |
These are compile-time constants. Nothing sent over the air can change them.

### 2c. Why is she in SAFE?
*Source: `SafeReason`*

| Reason | Cause | Ends when |
|---|---|---|
| No fence | none received, bad CRC, or taken **Off fence** (#106) | a valid fence arrives |
| GPS bad | no usable fix | a good fix |
| Low battery | below the cutoff | charged |
| Pulse board fault | slow charge, no charge or a failed save: that pulse is skipped, the next event tries again. Over voltage, charged on its own or the store dropping with no FIRE: latched | latched: **the collar is reset**; otherwise you mark it seen |
| Too hot | over 60 °C | cools |
| Watchdog | the collar restarted itself | good fix and fence confirmed |

### 2d. Fences on the collar
- She keeps the **current** fence and one **pending** fence; the pending one switches on by her own GPS clock at
  `active_from`. Each switch sends FENCE_ACTIVE at once (the app doesn't wait for the next report).
- Zone width: 15 m for cattle by default (5-50 m allowed).
- **Off fence:** the collar drops both fences and goes to SAFE (no fence) until **Back on** sends one.
- **Put a spare collar on her** (cow page, 2026-12-04, `engine/swap.py`): tap it, then tap the spare in the list (collars heard with no name, tag or group; the one first heard most recently is on top, marked "newest"). Her name, tag, class, birth date, notes, group and own fence move to it; the old collar is retired and linked ("now wears collar #N" / "earlier collar"). The spare gets her fence at its next report. The old record stays retired; open the replacement record to manage her. Bring back remains available for an ordinary retirement without a replacement.

## 3. Fences in the engine
*Source: `server/engine/fences.py`, `alerts.py`*

### 3a. Which fence is a collar meant to hold?
| Collar | Holds |
|---|---|
| Retired | nothing (a retired collar's reports go into its history, never into alerts) |
| Off fence | nothing (sent "off") |
| In a group with its own fence | the group's fence |
| Otherwise | the newest **herd** fence |

### 3b. Delivery: what the fence page says about each collar
| Status | Means |
|---|---|
| running | her report says she is using it |
| stored | she acknowledged it; it is waiting for its start time |
| waiting | not yet acknowledged |
A collar that **stored** a fence but still runs the old one after start + grace counts as behind and raises
"Fence not on every collar". The engine then **re-sends** it to her, at most once a report interval and 3 times
(F4). If she answers "already have it" and still doesn't switch, the alert names her: "#N holds fence V but hasn't
switched: check her GPS/clock" (her clock decides when a fence starts).

## 4. Moving the herd
*Source: `server/engine/moves.py`, `guide.py`*

The herd walks itself. A move only changes the fence; cows go because of grass, water and each other.

The move card shows the scheduled opening, recent positions across the line, and fresh confirmations of the new fence.
Open **Collars to check** for each cow's last contact and position time. The Herd tab can filter to those cattle, and
each cow's map sheet shows her part in the move. A position and a confirmed fence are separate. Open **Move controls** to cancel the move or
close it by hand. Check delivery again after changing a move. The controls wait for fresh ranch data after a disconnect.

In a sandbox, open a cow's map sheet to see her model activity and try a collar drill on that animal. Check the queued
or applied status before judging the result. From the Herd tab, **Add a trial trough** gives the simulated herd another
water choice. Move cattle through the same paddock workflows as the regular ranch.

### 4a. Open move
| Stage | What the engine does | Moves on when |
|---|---|---|
| Waiting to start | sends the **opened** fence (old paddock + lane + new) with a start time | the start time |
| waiting | checks positions after the scheduled opening; it needs reports from at least half the move's collars | the selected share of cows with recent positions has crossed into the new paddock |
| closing | sends the new paddock's fence; each cow gets it as she arrives | every cow is across and running it |
| complete | the new paddock becomes the herd fence | — |
After 24 h, "Not everyone has moved" names who isn't across. A cow given the new fence who goes quiet is named at once.

### 4b. Guided move (v6): the back of the fence closes in behind the herd
| Step | Rule |
|---|---|
| Each step | the back line stays behind each cow's **predicted** worst-case position when the fence lands (her trend, + 0.1 m/s for each second her fix is old), plus the warning zone + 15 m |
| Waits | for a cow unheard 3 reports; at least two reports between steps; a step must gain 10 m |
| Holds | while warnings run over 0.5 a cow a report, or >3 pulses in a report |
| ~~Never~~ | ~~closes past water that is only in the old ground until 9 in 10 are across~~ (removed 2026-12-09, owner leaning: no water hold; the move screen warns when the new paddock has no water) |
| Gives up | on any escape among the move's cows, or >8 pulses in a report: the opened fence goes back, the move carries on as an open move, an alert stays open |
| Stalled | back line unmoved 6 h: an alert stays open until the next step |
| Final | sends the new paddock; "closing" until every collar runs it |
**It needs a water mark in the new paddock**, or the old-water rule holds the back line.

### 4b-2. Trial: the wrapping fence (v8, private ranches only)
| Part | Rule |
|---|---|
| Shape | each cow keeps room and a way to the new paddock; empty ground closes; it only shrinks |
| Two rings on the collar | the moving fence, and the opened ground as an **outer ring** |
| Through the moving line | the same sound-then-pulse rules as any line; if she keeps going she is **not escaped**: the outer ring holds her (event BEHIND), without waiting for the radio |
| Back in | 5 m inside the moving line it applies to her again. Changing lines never gives fresh pulses |
| Through the outer ring | a real escape, as always |
| A cow behind | doesn't stop the herd's fence; the final fence still waits for her |
Needs collar firmware 3: an older collar refuses such a fence and keeps the one it has. Not trialled against v6.

**How good is it?** In the 2026-12-02 trial (3 simulated runs, against an open move on the same cows) it did as well or
better on two and failed one: a cow got out 11 h after the move had finished, with her collar in safe mode. It was
slower than the open move on all three. You chose to keep it and keep improving it (decision #107). Numbers:
guided-move.md.

**How often collars report during a move** is not built or decided. Working values: every 2 min for about 30 collars,
3 min for about 100, to be settled after repeater and battery testing (decision #108). Battery hardly depends on it; a
12 h move costs about 11 % of the cell, nearly all of it GPS (estimated, not measured).

Published trials give no real move times to check the simulator against:
`sim/docs/move-evidence.md`.

**The push fence (v7)** is built but off: the app can't turn it on and v6 is still what runs. It steps for the herd
and gives a cow left behind her own closing fence instead of waiting for her. Not passed its test yet.

### 4c. Stopping a move
| Action | Result |
|---|---|
| Cancel before it starts | everyone gets the old fence again (as a new version) |
| Cancel after | everyone keeps the fence they have (opened, or the guided move's latest) |
| Restored from a backup | collars keep the fence they have; nothing is sent and no move, strip, rotation or training runs until the owner sends the herd a fence |
| A guided move gave up (an escape, or a run of pulses) | the opened fence goes back; once the herd has been settled for 2 h it guides again by itself, waiting twice as long after each further try, up to 24 h |
| Close now | everyone gets the new paddock at once; anyone outside gets no cues until she walks in |
| A different fence is sent | the move stops |

Removing a used paddock archives it: it leaves the active map and planning lists, while its sent fences and grazing
record remain. **More → Grazing record (CSV)** includes archived paddocks. An unused draft is deleted. Stop or finish
any running move, strip or rotation that references it before removal. Archiving does not change a fence already sent.
Open **More → Reports and downloads → Archived paddock records** for retained details and per-paddock exports; archived shapes and notes cannot be edited.

**Import from a file** (Fence tab, under Paddocks; #141): a Google Earth KML or KMZ, or a GeoJSON file. Every polygon
in it is checked like a drawn paddock; a hole becomes a keep-out (8 at most). An outline with more than 64 corners is
simplified to 64, and the list says how far the line moved and how much the area changed. Untick the ones to skip,
rename any, then Import: all of them save, or none if one fails. Importing sends nothing to the collars. Lines and
points in the file are ignored. Files up to 10 MB.

### 4d. Rotation plan
*Source: `server/engine/rotation.py`*

| When | What happens |
|---|---|
| You save the plan | each change of paddock (and last → first if it loops) is checked: do they touch or is a lane saved, is water marked in the new one. Anything missing is listed by step; **Start anyway** starts it. Pairs that need a lane each get **Draw lane** (2026-12-04): the lane is checked like a move's and saved for both directions, nothing is sent |
| A paddock's days are up | a guided Move herd to the next starts on its own: the fence closes in behind the herd, so a herd that doesn't wander over isn't waited on for days (#109, 2026-12-04; open moves before) |
| The move is closing | the rotation waits for the move to finish before counting the new stay |
| The next one has no water marked | the plan waits and raises "Rotation needs you"; it never shuts the herd away from water |
| They don't touch, no lane | the plan waits; draw the lane from the plan, or move them by hand once with a lane, and it carries on |
| You move the herd by hand during a stay | into the plan's next paddock: the plan carries on from there (its days start now). Anywhere else: the plan pauses and says where they went (2026-12-04) |
| Saved lanes | orange on the map; each paddock's sheet lists its lanes with **Delete**. One lane serves both directions |

### 4e. Training week

| What you see | What it means |
|---|---|
| Waiting for collars | The enrolled collars are receiving the next setting. Open a collar from the list to check its contact. |
| Settling | The enrolled collars acknowledged the sound-only setting and the settling clock has started. |
| Exposure or control | The next setting was acknowledged. The card shows the tracked sound and pulse observations. |
| Stop | Ends the week and sends the previous training setting again. |
| Warnings and pulses, cow by cow | Each cow's warnings and pulses since full cues began (from when the last collar confirmed them), as counts: reports don't link a warning to how it ended, so no claim she turned back. "Uncertain interval": warnings in a report that also covers sound-only time, or time before a replacement collar was fitted or after an old one was removed, so not credited as confirmed full-cue observations |

Replacement collars retain this week's observations from earlier collars using the recorded assignment times. Pre-fit activity on the spare and post-removal activity on the old collar are excluded, except each one's first report across the change, which counts as uncertain. Late reports and events are attributed by their recorded times. Replacement times missing from older plans cannot be reconstructed.

A phase clock advances after confirmation from the enrolled collars. Individual collars can receive the setting earlier.
Changing collar settings or using temporary move report rates waits until the training week is stopped or finished.

## 4f. Records to share (More tab)
| Export | What's in it |
|---|---|
| Positions and health (CSV) | every collar report: time, place, battery, state, fence, warnings |
| Events (CSV) | escapes, pulses, faults, boots, with place |
| Fences (GeoJSON) | every fence sent, for a mapping program |
| Grazing record (CSV, 2026-12-05) | one row per stretch with a paddock's fence as the herd fence: fence on and off (UTC), days, days rested before, animals whose collars reported running it (a cow swapped to a spare mid-stay counts once), warnings, pulses, the collars' escape events (these include cues stopped at the line), water marked, notes. It shows the fence schedule, not that every cow walked in; used paddocks removed from active planning are archived and keep their rows (#140). Also per paddock from its page |
| Herd list (CSV, #141) | one row per collar the ranch has had: collar, name, tag, class, born, notes, status (active, spare, retired, replaced), why and when an animal left (sold, died, culled, moved off the ranch, collar out of use), group, replacement links |

**Import a herd list (More tab, #141):** a CSV from a spreadsheet (comma, semicolon or tab), first row naming the
columns. It needs a collar column (the collar number) and any of name, tag, class, born, notes; common headings like
"Ear tag", "DOB" or "Type" are recognised. A blank cell leaves that field as it is. Dates read as 2021-03-14,
3/14/2021 or a bare year (Jan 1). The list says what each row would change and which rows can't be used (an unknown or
retired collar, a collar twice, a bad date or class); import only once none has a problem, and every row is applied
together. A shelf spare given a record becomes an animal on the fence.

**Chute day records (#141).** Herd tab → Collar fit checks: how many animals' collars are due (never checked, or not
in the last 30 days; the interval is a setting). Record a chute day ticks the ones due, with a date and a note; an
animal's page has Checked today for one. Paddock page → Grass height: a dated reading in inches, with what was left
after grazing if measured; an archived paddock keeps its readings read-only. These are records only: nothing here
changes a fence or a cue.

**Retire collar** asks why she left (sold, died, culled, moved off the ranch, or the collar taken out of use) and the
date; the herd list and her page show it. Bring back clears it.

Distances everywhere skip a stretch with no GPS fix or a silence of more than 3 report intervals, so they read low after gaps.

## 5. Alerts
*Source: `server/engine/alerts.py`*

**Phone alerts (More tab, #141).** "Turn on alerts for this phone" subscribes the phone by web push: alerts show like a
text, straight from the app, with no account and no extra app. An iPhone needs Fencecraft added to the Home Screen
first. Each alert is encrypted for the phone and handed to its push service (Google, Apple, Mozilla or Microsoft),
which can't read it; it holds names and counts, never positions. Which alert types buzz the phone is the same list
as before (welfare ones always do); many at once arrive grouped. Tapping one opens the Alerts tab. Send a test, turn a
phone off, or remove another phone from the same card. Only the owner of the live ranch can subscribe (a practice
ranch runs on a fast clock). ntfy (`OP_NTFY_URL`) keeps working beside it; an alert counts as sent once either took
it. The server needs to reach the push services over https; `OP_PUSH_CONTACT` is the address sent with each message
(default: the project's GitHub page).

Every alert follows the **collar's own clock**, not the order reports arrive in: an old escape that turns up after a
newer report showing her inside opens nothing.

| Alert | Raised when | Closes when |
|---|---|---|
| Escaped | ESCAPE, or her newest report in the escaped state, with her fix outside the fence that report names (or no fence or fix to check). An ESCAPE older than her newest report changes nothing (2026-12-05) | she's back inside |
| Cues stopped at the line | ESCAPE with her fix inside that fence: the collar gave up after three warning rounds, and GPS is a few metres off at the line (`alerts.escape_alert`, 2026-12-04). Not always pushed; becomes Escaped if a report shows her outside while still given up | she's back to normal |
| Outside the new fence | a fence switched on with her outside | she's inside |
| Behind the moving line (amber) | BEHIND: through a guided move's moving line, held by its outer ring (firmware 3, #111) | RETURN: she's back inside the moving line |
| Pulse board fault / misfire / collar off | that event | you mark it seen |
| Low battery | LOW_BATT | ≥ 20 % |
| Too hot | event | under 55 °C |
| No GPS | no position for 1.5 report intervals (not for off-fence cows) | a position |
| Many pulses | 5 in a day | next day |
| Not heard | 45 min / 4 intervals while others are heard (not for off-fence cows) | heard |
| No collar heard | nothing from any collar that long | anything heard |
| Base offline / radio unplugged | 3 min | back |
| Base dropped old reports | the base's store was full while the engine couldn't be reached; it dropped the oldest routine reports (escapes, pulses and fence confirmations are kept) | you mark it seen |
| Fence not on every collar | around a fence's start, a collar isn't running it (re-sent to her, see 3b) | all are |
| Not everyone has moved | move late 24 h, a silent cow, guided stall or give-up | move ends (or the next guided step) |
| Hasn't moved | still 8 h while 85 % of the herd moved 100 m+ | she moves |
| Rotation needs you | a step can't start (no lane, move under way), or the herd was moved by hand during a stay to a paddock that isn't next | it starts |

Retired collars never raise alerts. On the phone: up to five alerts go one by one; more go as one message that lists the most urgent first and names the rest by kind, with escapes always on their own. Each alert in the app says if it was switched off for phones, couldn't reach them, or is still sending (`alerts.bundle`, 2026-12-05).

## 6. The map dot
*Source: `app/web/ui.js` `kind`, worst wins, in this order*

Not heard (grey) → Outside (red) → Cued (amber) → Off fence (light grey) → Check collar (purple: pulse fault or low
battery) → Waiting for GPS (blue) → Waiting for fence (blue) → Check collar (other SAFE) → OK (green).

### 6b. The cow card
| Card | Says |
|---|---|
| Off fence | "Taking her off fence: waiting for her collar" until a report after the tap shows no fence, then "Off fence since …". **Back on** works the same way. Until her collar hears, her old fence still cues her (so the dot can be amber) |
| Learned the fence | **Learned**: at least 20 warnings in 30 days, and this week pulses on no more than 1 in 10 of her warnings. **Learned (no warnings this week)**: she met it earlier; nothing to judge this week. **Still learning**, **Too few warnings to tell**. The card shows the 30-day count and when her last warning was |
| Collar health | battery trend per day from her own first and last report in 3 days; if she's gone quiet it says how old that is. A failed read says "Couldn't check collar health", never an empty, healthy-looking list |
| Times | a sandbox says "Day 3, 7:33 AM"; the live ranch says "Wed, Dec 3, 7:33 AM" |
| Fence running | the version her collar runs, and how long ago a report or activation confirmed it (2026-12-05) |
| Collar firmware | the build her collar said when it last started; "not reported yet" until its next restart |
| Put a spare collar on her | moves her record, group and fence to a spare (section 2d); the old collar's page says "now wears collar #N" |

A paddock's history counts only the cows that were running its fence (a group elsewhere doesn't count).

## 7. Sandbox drills: what you should see
*Source: `views.js` DRILLS, `sim/opsim/run.py`*

| Drill | What it does | You should see |
|---|---|---|
| Unplug the base radio (30 min) | the base hears nothing | top bar red "Radio unplugged"; collars keep fencing; reports arrive after |
| Block one collar's GPS (1 h) | no fixes | "No GPS" after a couple of reports; she keeps her fence |
| Reset one collar | reboot | "boot", waits for GPS, carries on |
| Break one pulse board (2 h) | stuck charger switch | "Pulse board fault" at once; her pulse stays off until reset |
| Mud on one solar panel (3 days) | no charging | battery trend turns down; low battery → SAFE |
| Start one battery failing | a leak that grows daily | battery trend sinks, then "Low battery" |
| Break one collar strap | collar lies in the grass | dot stops; "Hasn't moved" after ~8 ranch h (needs the herd to be moving) |
| Put the dropped collar back on | refit | back on her fence from the next report |
| Kill one collar (or her page: Collar dies) | it stops for good: no reports, no sound | late, then "Collar not heard" after about 4 report intervals |
| Her page: Fit a spare collar | a new collar (next free number, full battery, no fence yet) goes on her | the spare reports as a blank collar; on her page, Put a spare collar on her and pick it; it gets her fence at its next report |

### 7b. The public ranch
Since 2026-12-02 (F13) the simulated owner holds still and the engine's **rotation** moves the herd: 4 paddocks
(South-west, North-west, North-east, South-east), 2 days each, looping, with a trough in each. A visitor sees the
paddocks, where the herd is, and a Move herd every 2 ranch days.

## 8. The simulated cows: what is real and what is guessed
*Source: `sim/docs/cow-model.md`*

- **Real firmware**, simulated body: the same C++ collar code runs on each simulated cow.
- Cows choose for themselves (#97): grazing, resting, water, shade, following the herd, heat. Nothing in a move pulls
  them toward the new paddock.
- They hear the sound and learn it from pulses; the link fades over ~30 days.
- **Guessed, not measured:** most numbers are fitted to one Colorado steer study or are Claude's estimates. Fence
  behaviour scores are off target (PLAN F8). Water is always the nearest trough in a straight line (PLAN F7). So
  compare runs with each other; don't read pulse counts as what real cattle would do.

## 8b. How a simulated cow moves (as built, 2026-12-02)

*Source: `sim/opsim/cattle/behaviour.py`, `movement.py`, `learning.py`, `params.py`*

| She wants | What she does | What she knows |
|---|---|---|
| Grass | grazes step by step, looking 6 m and 25 m around; on poor grass, sometimes picks the best of ~10 random spots **25-90 m** away (grass, distance, near the herd, not where she was warned, not across real wire) | only what is within 90 m |
| Water | when thirsty, walks to the **nearest trough in a straight line**; a warning makes her bear off, not change trough | every trough on the land |
| Shade | when hot, the trees nearest the herd, skipping trees she was warned on the way to | every tree clump |
| The herd | cut off: walks back to the herd's middle; each step is pulled a little toward the others | where the herd is, within 250 m |
| Her calf | walks to it if it is far off | where it is |
| Not the line | the virtual fence reaches her only through the collar: sound, pulse, and a fading memory of where she was warned | nothing else |

**During a move** the engine changes only the fence (#97). She crosses into the new paddock only if:

1. her own grass search, within 90 m, picks a spot there;
2. or she follows the cows who did;
3. or that paddock's trough is the nearest.

**Known gaps** (PLAN F7, F24):

- She can't see the new paddock beyond 90 m.
- She doesn't learn that an opened fence means fresh grass.
- She doesn't use lanes on purpose.
- She always aims at the nearest trough.
- No real move timings check any of it.

The move trials thin the old paddock's grass (`--grazed`) to give her a reason to go; a sandbox doesn't.

## 9. Things that are never true (if you see one, it's a bug)
- A pulse sent from the app, engine or radio.
- A third pulse in one event, or a 21st in 24 h.
- A pulse on a cow standing still, or walking back in.
- A collar with no fence that sounds or pulses.
- A move that tells a cow where to go.
- A report the base said "stored" that later disappears.

## Added 2026-12-03
| If | Then |
|---|---|
| A cow's 24 h pulse limit is used up | Her card says "Pulse: limited"; sound only until it frees |
| Pulse paused (no GPS, training, safe mode, circuit fault, no fence) | Her card says why and what to do |
| A move asks for faster reports | Collars return to normal after 30 h or a reboot even if nothing else reaches them |
| The base radio runs out of reserved counters | It sends nothing until the Pi gives it more |
