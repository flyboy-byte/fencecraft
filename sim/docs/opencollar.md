# OpenCollar and openpasture in our sim (2026-12-07)

Two connections to [openpasture](https://openpasture.dev) (Cody Menefee's project). Both are simulation only, run on one
laptop. Nothing here has been sent to them.

| | What runs | Command |
|---|---|---|
| Their collar in our world | OpenCollar's unchanged C core (pinned `de11033`), our land and cattle | `python tools/compare_collars.py` |
| Our herd on their server | Their server (release 0.2.2), their collar core, our cattle | `python -m opsim.openpasture_link` |

First time: `pip install -e '.[dev]'`, build libopsim (`cmake -S firmware -B firmware/build -G Ninja && ninja -C
firmware/build`), then `python -m opsim.opencollar --clone` for their core. Upstream was checked on 2026-12-07: since
the pin they added only tests, no core changes.

## Our herd on their server
```sh
# their release tarball, unpacked somewhere throwaway
./openpasture serve --data-dir data --bind 127.0.0.1 --port 7878
# from this repo
python -m opsim.openpasture_link --minutes 20 --move-after 60
```
Open `http://127.0.0.1:7878` and watch. The bridge creates the farm, a paddock, a herd and 12 collars, sends a fence,
and after `--move-after` seconds sends a new one covering the east two thirds, which their server walks in as a moving
fence. It runs in real time.

**Why this isn't their `collar-sim`:** theirs is a Rust re-writing of the firmware with simple simulated animals. This
runs their actual C core (signature checks, slots, geofence, cues) under cattle that graze, drink, herd up and learn.
The C core has no network code yet (their protocol README), so the HTTP side here is ours: signed boundary downloads,
acks and position reports, protocol v1.

**Checked (2026-12-07, one run, seed 1, 4 minutes):** their server issued 8 boundary versions during the move, all 12
cores applied the latest with 0 rejections, positions showed in their app, and 10 of 12 cows were in the new fence.
A second run (seed 2, 20 minutes) had no protocol errors or rejections, but **the move did not finish**: 6 to 7 of 12
cows were in the new fence from minute 10 to the end, with 4 usually in a warning zone, while the server kept stepping
(boundary v43 and per-collar copies by then). 20 minutes is short for a herd; whether it would finish, or why those cows
stay on the line, was not looked into.

**Not covered:** no episodes, health, battery or slot list; no signed config (cadence is the bridge's); no LTE, so no
lost or late messages; perfect GPS (2 m, no noise); one core per process.

## Their collar in our world
This compares two cue policies on simulated cows, not two collars: the cow response is ours and uncalibrated, and
OpenCollar has no pulse by design. Read it as a test of our simulator, not a verdict on their collar.

Three arms per seed, same land, cattle and starting positions: ours, ours with the pulse off (training mode, the fair
match, since theirs has no pulse), and theirs. 20 cows, 300 x 390 m, 15 m warning zone, 6 h, 12 seeds, once with
ample grass and once with the paddock grazed to 0.4 beside fresh grass so cattle lean on the fence. Means per run:

| Grass inside | Collar | Time inside | Crossings out | Cow-seconds over 10 m out | Pulses |
|---|---|---|---|---|---|
| ample | ours | 100.00 % | 0.2 | 0 | 2.2 |
| ample | ours, no pulse | 99.99 % | 0.3 | 0 | 0 |
| ample | OpenCollar core | 99.99 % | 0.5 | 0 | 0 |
| grazed | ours | 99.97 % | 1.5 | 54 | 5.2 |
| grazed | ours, no pulse | 99.88 % | 4.4 | 272 | 0 |
| grazed | OpenCollar core | 99.77 % | 3.3 | 810 | 0 |

- **Pulse off against theirs: a tie.** Grazed, ours had fewer crossings on 4 seeds and more on 7; more time inside on 7,
  less on 4. Nothing here says our audio design is better.
- **With the pulse, ours crosses out less** (grazed: better on 7 seeds, worse on 3). That is the pulse, on simulated
  cows that all feel it the same (O70).
- **Don't compare audio seconds.** Their 300 ms beep counts as a full second of hearing, ours is a continuous tone, and
  neither cow response is calibrated.
- **Their ideas not modelled well here:** their collar stops cueing after 3 outside beeps and turns itself off after 3
  escapes in a day (a welfare rule). Whether that drove their far-out time was not checked.
- Raw results: `runs/compare-collars/2026-12-07/` (local). The lab's earlier compare runs started some herds outside
  the fence (O74) and are not usable.

Fences reach our collar over our simulated radio and theirs by direct injection; positions are ideal for both. So this
compares cue and containment behaviour, not whole systems, and says nothing about real cattle.
