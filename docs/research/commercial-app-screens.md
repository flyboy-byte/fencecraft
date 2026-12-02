# Commercial app screens and flows, against ours

Status: **PROPOSED** (Claude, 2026-11-30). Step 1 of the old [PLAN](../history/plan-to-2026-12-01.md) §7, for the owner's leaning to take the
best of each app (#74). Public pages only; **no vendor app was installed or tried.** Screens are described in our own
words; no vendor images, names for our features or layouts are to be copied.

The store screenshots and listing data read for this are on the owner's laptop only, in git-ignored
`runs/vendor-research-2026-11-30/` (vendor images: never commit them). Help pages were not saved; links are below.

How each fact is known: **S** store screenshot (may show an older version), **L** store listing text, **H** vendor help
page, **M** marketing page. "–" means not found in what was read, **not** that the vendor lacks it.

## 1. Short version
1. **All five let you put different animals on different fences** (herds, mobs, or collars assigned per fence; for Vence
   this is read from its herd and fence lists). We send every collar the same fence. The biggest gap in the app.
2. **Walking the herd is done three different ways** (§5). Halter says it does *not* sweep cattle with a moving fence.
   Only eShepherd has a moving fence, marked early access, with a welfare checklist.
3. Our collar already stays silent for a cow that a new fence leaves outside. That supports the gentle kind of move
   (open the new ground, wait, close behind) and means a stepping fence **would not push** a cow it passes.
4. Small things most of them show and we don't: fence area, water and gates on the map, who has learned the fence.
5. Ours, not described in anything read: replaying the whole herd with each pulse and the fence in force then, and a
   public try-it-yourself ranch.

## 2. What each app shows

### Halter (phone; New Zealand, dairy and beef, features differ by package)
| Screen or flow | What it does | Basis |
|---|---|---|
| Bottom tabs | Herd, a live map, paddocks or allocation, grazings or insights, More (two versions in the screenshots) | S |
| Live map | Paddocks shaded, a badge per mob, search, layers; a chip comparing area grazed or planned with what was allocated; heat overlay of grazing | S |
| Paddock sheet | Tabs for metrics, grazings, pasture cover, stock. A queue of grazings marked active, queued or scheduled at a time ("shift all stock, break 1 to 2") | S |
| Ending a break | Pick where the cattle go: out through the gate, on to the next break, or just drop the fence | S |
| Animal profile | Tabs for actions, health, reproduction; daily rumination, grazing and resting with flagged events; heat and mating history | S |
| Insights and pasture | Allocation targets, pasture cover chart, cover entry by photo, growth rate (automatic, measured or typed) | S |
| Moving beef | Cattle get unlimited time; sound then vibration, never a pulse to enforce the move; the old/new boundary switches on only after most have crossed; **no roaming fence sweeps them** | H |
| Moving dairy | Guided by sound and vibration; a pulse can follow long ignored cues; alert if a cow hasn't left when the move should be over | H |
| Training | 7 days dairy, 10 beef; animals showing no progress are flagged to the farmer | H |
| Tasks | Assign tasks to a paddock, animal or map spot, repeating (some plans; titles only read) | H |

### Nofence (phone; Norway)
| Screen or flow | What it does | Basis |
|---|---|---|
| Bottom tabs | Status, Pastures, Collars, Move, More. The 2026-11-19 release replaces Move with an "Actions" button, rolling out | S, L |
| Status map | Collar icons over a grazing heat overlay, notification bell, layers; a swipeable card per collar: name, number, battery, time since last report, warning count, pulse count, pasture | S |
| Pasture editor | Drag corners, area shown, corner count against the maximum, keep-out button, delete corner, undo | S |
| Drawing advice | Separate training and standard pastures; pasture at least about 10 m wide, boundaries about 24 m apart, avoid sharp corners; map markers for troughs, trees, lakes; walls and fences as physical barriers | H |
| Moving | Select animals, Move: the old pasture switches off within 2 minutes and the new one waits, **arming when the animal is detected inside it** | H |
| Strip grazing | A notification when animals start testing the line more, as a cue to move it | H |
| Training | Collars in a training pasture are in teach mode until 20 correct turn-backs | H |
| History | Movement, and where warnings and pulses were given (no screen details published) | H |
| Roles, offline | Admins and standard users edit pastures. Fence keeps working without coverage; Bluetooth can remove it or make a collar sound to find it | H |

### eShepherd (web app and phone; Gallagher)
| Screen or flow | What it does | Basis |
|---|---|---|
| Map | Animals coloured by mob, active and inactive virtual paddocks, water points and gates as landmarks; mobs, status, notifications, add landmark | S |
| Virtual paddocks | Draw or copy; shows total and grazing area with warnings; "in rotation" list and a storage list for hidden ones | H |
| Turning on | Pick mob and paddock, slide to confirm: now, at a scheduled time with a duration, or as a saved multi-step plan; chained moves; map borders colour current, next and later | S, H |
| Schedule rule | Each later move must fully cover the paddock before it, so the mob walks into new ground | H |
| Status page | Every activation with the share confirmed; a dot per animal (confirmed, pending, overridden, cancelled); CSV | S, H |
| Moving fence (early access) | A front line creeping or strip grazing, optional back fence, at least 1 hour, **at most 180 m an hour**, animals held or released at the end. Only for well-trained herds; a checklist says when to stop it | H |
| Tracks | Up to 5 animals, last 24 h by default, direction arrows, time at any point; audio and pulse markers on cellular collars | H |
| Heat map | Hexagons over 1, 7 or 30 days or chosen dates, with a timeline that plays | H (web) |
| Notifications | Welfare, behaviour (your own thresholds), paddock disabled, activation status; listing names "still/down" and "outside" | H, L |
| Jobs in the paddock | Scan ear tags and neckbands to pair them | L |

### Vence (phone and web; Merck)
| Screen or flow | What it does | Basis |
|---|---|---|
| Phone map | A count bubble per herd over cow icons in herd colours, connection indicator, search; satellite, hybrid or topo, 2D or 3D | S |
| Lists | Herds (in folders), fences and landmarks, each shown or hidden | S |
| Collar sheet | Animal tag and collar number, last communication, **whether its fences are up to date** | S |
| Offline | Map and herd data stay usable with the age of the data stated; downloadable map areas | S, L |
| In the pasture | Distance, direction and height to any cow from where you stand; waypoints; a live map shared with hired riders without logins | L |
| Web ("HerdManager") | Fences are drawn here; no screens published | L |

### Monil (phone; Norway)
| Screen or flow | What it does | Basis |
|---|---|---|
| Layout | Two tabs: Map and More; details slide up over the map; hexagon heat overlay | S |
| Fence sheet | Area, length, edit, add collars, each collar with last heard and a state dot | S |
| Collar sheet | Battery and its age, how long fenced, position age, settings | S |
| Drawing | A new fence starts as a square: drag posts, add and delete them; keep-outs the same way | H |
| Moving | Assign animals to another fence, or remove them before walking or hauling them; green inside, red outside | H |
| Training | Three phases over about a week; a view of sounds and pulses per animal, so you can check each has met both | H |
| Alerts | Push: escape, stuck, calving. In app: fencing paused (pulse limit), low battery, offline over 2 h, motionless, less active, heat, tight collar | H |
| Escapes | A written routine: watch it live, check on the animal, look for a bad corner or water outside, check the collar fit | H |
| Users | Admin, editor, reader; invite by code | H |

## 3. Our app today (from the code, release `33fd433`; area and marks added and live 2026-11-30)
| Screen | What it does |
|---|---|
| Map | Base station and herd counts; cards for the current or next fence with delivery, animals needing attention, open alerts. History, 24 h grazing heat, background, show all, legend, my location, scale |
| Animal sheet | Battery, 24 h warnings and pulses, fence running; track 6 h to 31 days; every pulse with time, place and the fence then; events; rename, retire |
| Playback | The herd over a chosen stretch with pulses and fence changes |
| Fence | Delivery bar and per-collar list; reuse earlier fences; editor with corners, undo, up to 8 keep-outs, zone width, switch-on delay, name, how many animals are inside the target, checks. Sandbox: staged move through 2 to 6 saved fences (replaced by Move herd, 2026-11-30) |
| Paddock facts | Acres and fence length while drawing and on the fence card; water, gate and other marks on the map; warning when a fence leaves out all marked water |
| Alerts | List with map link and "seen"; phone push through ntfy built but off on the demo; no choice of types |
| Herd | Search, filter by status, one card per animal |
| More | Warning and pulse charts, a table per animal, collar settings (admin), CSV and GeoJSON export |
| Ranch (sandbox) | Speed, pause, fast-forward, what the modelled cows are doing, all settings, reset, delete |

## 4. Flow by flow
N Nofence, H Halter, E eShepherd, V Vence, M Monil. ✓ found, – not found.

| Flow | N | H | E | V | M | Us |
|---|---|---|---|---|---|---|
| Animals on a map, detail per animal | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Keep-out zones | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Fence area shown | ✓ | ✓ | ✓ | – | ✓ | ✓ (2026-11-30) |
| Different fences for different animals | ✓ | ✓ | ✓ | ✓ | ✓ | **no** (engine only, used in Move herd) |
| See which collars have the fence | – | – | ✓ | ✓ | – | ✓ |
| Moves scheduled or chained | – | ✓ | ✓ | – | – | one delayed fence; Move herd with a start time, no chains |
| New fence arms as each animal arrives | ✓ | after most (beef) | – | – | – | ✓ after 9 in 10, in Move herd (2026-11-30) |
| Moving fence | – | says it doesn't | early access | – | – | no |
| Water, gates, landmarks on the map | ✓ | ✓ | ✓ | ✓ | – | ✓ (2026-11-30) |
| Grazing heat map | ✓ | ✓ | ✓ longer, plays | – | ✓ | ✓ 24 h only |
| Past movement | ✓ | – | ✓ | – | ✓ | ✓ with playback |
| Who has learned the fence | teach mode | flagged | ✓ | – | ✓ | **no** (warnings charts only) |
| Choose which alerts, set thresholds | – | – | ✓ | – | – | **no** |
| Still, down or less active animal | ✓ | ✓ | ✓ | – | ✓ | **no** |
| Heat and calving | – | ✓ | – | – | ✓ | no (#62) |
| Several users or roles | ✓ | ✓ | – | share a map | ✓ | **no** (one password) |
| Useful with no signal | fence only | – | – | ✓ | fence only | app opens, no herd data |
| Find an animal from where you stand | Bluetooth sound | – | – | ✓ | – | your dot only |
| Pasture rest, feed, planning | – | ✓ | – | – | – | no |

## 5. Moving the herd (input to step 2, #75)
| Way | Who | How it works | For us |
|---|---|---|---|
| Open, wait, close | Halter beef | New ground opens; the old boundary goes once most have crossed | Needs one fence covering old, new and the way between (one shape, 64 corners), then the new fence when positions show them across. New logic is mostly in the engine |
| Switch and arm on arrival | Nofence | Old off, new arms per animal on entry | The collar already does this: outside at switch-on means no cues until 5 m inside. Until then the animal is loose |
| Creeping back or front fence | eShepherd (early access) | Line advances up to 180 m/h | Our collar goes silent for any cow the line steps past: it would stop cows ahead of it coming back, but not push the ones behind |

**Recommendation (PROPOSED, Claude): open, wait, close.** It needs no pulse on a moved fence (the rule in #34 stays), it
is what Halter describes for beef, and the staged move we have is half of it. What is missing: waiting on **positions**
instead of collar confirmations, a stated rule for stragglers, and an overlap check between steps (eShepherd requires
it; our staged move does not check; Move herd, built 2026-11-30, does). The demo's daily forward move of the front fence is already the "open" step.
Scoped and tried in the simulator: [herd-move-scope](../history/scopes/herd-move-scope.md).

## 6. What to copy, in order (PROPOSED, Claude; PLAN.md decides what's next)
| # | Idea | From | Why | Size |
|---|---|---|---|---|
| 1 | Walk the herd as open, wait, close, with progress "18 of 30 across" | Halter, Nofence | #75; fits the collar as it is | M |
| 2 | Fence area and length in the editor and fence card | Nofence, Monil | first thing a grazier asks of a paddock | S |
| 3 | During a move, say "not across yet" instead of "outside the new fence" | Nofence | stops a normal move looking like escapes | S |
| 4 | Water, gates and other marks on the map | eShepherd, Vence | shows whether a fence leaves water | S-M |
| 5 | Per cow: heard the sound, felt a pulse, turns back on sound alone | Monil, Nofence | answers "is she trained?" | M |
| 6 | Choose alerts; add "hasn't moved" | eShepherd, Monil | welfare, fewer ignored alerts | S-M |
| 7 | Keep the last data on the phone, labelled with its age | Vence | ranch signal is poor | S-M |
| 8 | Groups with their own fence | all five | biggest gap. The engine already lists downloads per collar; protocol and radio cost **not checked** | L |

Not worth copying yet: pasture feed planning (Halter, needs measurements we don't have), tasks, 3D terrain.

## 7. Not found
Vence's web screens (Merck pages refused automated reading); Nofence's symbol list and notification settings (help pages
refused); almost no Halter help pages about screens; prices of in-app features; how any app words a pulse to the
rancher. A rancher who uses one (PLAN.md Track E2) or a vendor's demo account would settle these.

## Sources (read 2026-11-30)
**App Store listings and screenshots:** [Halter](https://apps.apple.com/au/app/halter/id1453448841) ·
[Nofence](https://apps.apple.com/au/app/nofence/id1374817857) ·
[eShepherd](https://apps.apple.com/au/app/eshepherd/id6497067513) ·
[Vence](https://apps.apple.com/us/app/vence/id6743130208) ·
[Monil](https://apps.apple.com/gb/app/monil/id6464596221)

**Halter:** [system overview](https://intercom.help.halter.io/en/articles/16538366-system-overview) ·
[training](https://intercom.help.halter.io/en/articles/16538381-training-animals) ·
[help centre](https://intercom.help.halter.io/en/)

**Nofence:** [drawing pastures](https://www.nofence.com/knowledge-hub/articles/drawing-pasture/) ·
[moving livestock](https://www.nofence.com/en-ie/knowledge-hub/articles/moving-livestock/) ·
[training](https://www.nofence.com/en-ie/knowledge-hub/articles/training-livestock/) ·
[how it works](https://www.nofence.com/en-ie/knowledge-hub/articles/how-the-virtual-fence-works/) ·
[cell service](https://www.nofence.com/en-ie/knowledge-hub/articles/cell-service/)

**eShepherd:** [getting started](https://help.eshepherd.com/en/article/getting-started-eshepherd-web-app-8cwr39/) ·
[on and off](https://help.eshepherd.com/en/article/how-to-turn-on-and-off-virtual-paddocks-1cm9wbo/) ·
[schedule rules](https://help.eshepherd.com/en/article/virtual-paddock-rules-for-scheduling-and-move-plans-18t9rod/) ·
[move plans](https://help.eshepherd.com/en/article/how-to-manage-move-plans-8xegfk/) ·
[moving fence](https://help.eshepherd.com/en/article/moving-fence-instructions-xt7usg/) ·
[welfare checklist](https://help.eshepherd.com/en/article/moving-fence-animal-welfare-checklist-1i7wcf9/) ·
[status page](https://help.eshepherd.com/en/article/understanding-the-status-page-1bse2fj/) ·
[tracks](https://help.eshepherd.com/en/article/using-and-understanding-the-tracks-feature-1aiid70/) ·
[heat map](https://help.eshepherd.com/en/article/how-to-use-heatmap-1kzqzfr/) ·
[notifications](https://help.eshepherd.com/en/article/how-to-turn-on-push-notifications-in-the-mobile-app-vah4zm/)

**Monil:** [drawing](https://monil.com/us/support/draw-trainingfence) ·
[moving](https://www.monil.com/us/support/moving-animals-between-virtual-fences) ·
[training](https://www.monil.com/us/support/animal-training) ·
[alerts](https://www.monil.com/us/support/alerts-app) · [escapes](https://www.monil.com/us/support/escapes) ·
[FAQ](https://www.monil.com/us/support/faq) · [members](https://www.monil.com/us/support/invite-new-members)

**Vence hardware context:**
[Arizona Extension](https://extension.arizona.edu/publication/foundations-virtual-fencing-specifics-collar-deployment-company)
