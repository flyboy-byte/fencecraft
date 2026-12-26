# Phone collar (Android)

The collar firmware on an Android phone, all day in the background: you carry the phone, it behaves as the collar would.
Same C++ core as the board build and the walk page (`firmware/common` + `firmware/web/wasm_collar.cpp`, built with the
NDK), the phone's own GPS, the firmware's own buzzer tones, a vibration for a pulse. Built 2026-12-11 (owner asked: run
the firmware against real GPS without having to sit with the walk page). Walked on the owner's phone 2026-12-25: 209 positions over 4 minutes, 7 tones and 1 pulse (a vibration) logged.

Two modes since 0.3.0 (owner, 2026-12-11), switched at the top; only one runs at a time:
- **Collar:** the firmware on a fence you set (below).
- **GPS log** (Codex PR #110): a normal day in a pocket, no fence. Every 5 min (the collar's routine fix, the default)
  or every minute (more tries; owner, 2026-12-11: both) it asks the GPS for up to 20 s and
  keeps a fix good to 25 m and at most 5 s old (`FixQuality.kt`); a miss is written with its reason, satellites used,
  airplane mode and battery. Notes mark the time ("went inside"). Export saves `fencecraft-gps-log.jsonl`. Answers:
  how often does a pocketed phone get a usable fix through a day, where does it miss, and what does a minute's GPS cost.
  After Stop, **Last day** reports in the collar report's shape (`DayReport.kt`), each line naming what it checks:
  usable fixes (safe-state time), time to a fix against the battery budget's 5 s hot fix (`tools/battery_budget.py
  fix_s`, the biggest assumption in the battery), accuracy against the 5 m pulse limit and the 10 m zone, the longest
  stretch blind with why, and phone battery per hour. A phone has network help: its numbers are a best case.

## Run it
Build (JDK 21; the system JDK 27 is too new for Gradle 8.14; this APK is unsigned, the release script signs it):

    cd app/android
    JAVA_HOME=/usr/lib/jvm/java-21-openjdk ./gradlew assembleRelease
    # app/build/outputs/apk/release/app-release-unsigned.apk

On the phone: install, allow location and notifications. Set a fence (a square around you, or walk to each corner and
tap Mark corner), set the warning-zone width, tap Start, pocket the phone. A notification shows the state. Stop, then
Share log: the walk goes to `Download/Fencecraft/` and the share sheet.

Replay a log through any later firmware: `node tools/walk_replay.mjs walk-YYYYMMDDHHMM.json` (the walk page's format).

## Release (GitHub, a tool)
`tools/release_phone_collar.sh` builds, signs with the owner's developer key (the drag-tree key, cert `ff739cf5…`,
owner 2026-12-11; read from the same signing file as disc-tracker's `publish-beta.sh`) and prints the APK path. Then
`gh release create phone-collar-vX.Y.Z <apk> --latest=false --title "Phone collar X.Y.Z (tool)"`: a test tool for the
project, not the product.

## Pieces
| File | What |
|---|---|
| `app/src/main/cpp/` | CMake build of the core + the JNI bridge (`jni_collar.cpp`, the `wf_*` calls) |
| `CollarService.kt` | Foreground service: firmware thread, GPS, tone, vibration, log, notification |
| `MainActivity.kt`, `FenceView.kt` | The one screen: fence setup, live state, track drawn to scale (no map tiles); shown in feet, logged in metres |
| `NativeCollar.kt` | The JNI surface and the phone-accuracy → HDOP/satellite mapping (the same as `collar.js`) |
| `Report.kt` | The run's findings, each tied to the project file it checks |
| `WalkLog.kt`, `Tone.kt`, `Prefs.kt` | Log as JSON lines, exported as a walk; square-wave buzzer; saved fence and mode |
| `LoggerService.kt`, `FixQuality.kt`, `DayReport.kt` | GPS log mode (Codex #110): the minute-by-minute attempt loop, its keep/skip rule, the day's report |

## How it keeps CPU and battery low
- The firmware runs only when it asked to be woken or a fix arrives; with the screen off at most every 30 s (1 s while the
  screen is open, 0.1 s while a tone plays). The log is buffered (written every 15 s), the notification updated every 5 min.
- **The phone's GPS is on only while the firmware has its GPS on**, as on a collar: far from the line it sleeps between fixes.
- The tone thread exists only while a tone plays. A partial wake lock holds the CPU's schedule with the screen off.
- The GPS is the battery cost; expect roughly what a navigation app costs while the firmware keeps GPS on. Not measured.

## The report: what a run tells the project
After Stop, the app shows a report; the exported walk carries it too (`report`). Each line names the file or limit it
checks (tested: `app/src/test/.../ReportTest.kt`, a made-up hour).

| Line | What it measures | Checks |
|---|---|---|
| Collar GPS on | share of time the **firmware** kept its GPS on, wakes per hour, and the mAh/day that means at 25 mA | `firmware/docs/battery-estimate.md` (budget: 35 mAh/day of GPS, 77 % of the collar's day) |
| Fix quality | median accuracy; share good enough to pulse (≤ 5 m) and counted bad (> 12.5 m) | `limits.hpp` PULSE_HDOP_MAX / PULSE_SATS_MIN |
| GPS noise standing still | 95 % wander over 2+ minutes still, against your zone width | ZONE_MIN_DM (5 m), the default 10 m zone |
| GPS jumps | fixes > 15 m apart in ~1 s | the heading filter: a jump must not read as a cow running out |
| Time in safe state | share of time no tone or pulse was possible | SPEC.md safe state |
| Tones and pulses | per hour; **any tone deeper than the zone or pulse inside the line is flagged** (a firmware bug suspect) | the cue rules; the budget's 20 tones / 5 pulses a day |
| Phone battery | % per hour | this app's own cost |

### Does it apply? (Claude's self-audit, 2026-12-11; not independent)
- **Applies well:** the firmware's own decisions on real, messy GPS: GPS duty cycling, safe-state entries, cue timing,
  any tone or pulse where the rules forbid one. That is how the walk page found a real bug (GPS sleep, `96bab45`).
  A day of logs is a replay fixture for every later firmware build.
- **Applies as a bound:** GPS noise. A phone fuses Wi-Fi and cell and smooths; the L76K on a cow's neck will be
  noisier. If phone noise already crowds the zone, the collar's will more.
- **Applies only to your pattern:** GPS on-time. A person moves differently from a cow and the fence sits where you
  drew it; the number checks the firmware's policy, not a herd's day. Close to the line it is the policy's worst case.
- **Doesn't apply:** radio, collar battery, pulse delivery (all modelled or absent).

### Three runs worth doing
1. **Stand still** 10 minutes in the open, 8 m inside a 10 m zone: noise vs zone; any tone is a finding.
2. **Walk the line** for 10 minutes a few metres inside, corners from a square or marked: cues per hour where a cow
   grazes along a fence.
3. **Carry it all day** with a big square around home: GPS on-time, safe-state time, phone battery.

## Not real here (as on the walk page)
No radio (no base; uplinks go nowhere), a full battery, a model of pulse board v1 (15 µF, 312 V) for the pulse. A
phone's GPS is not the L76K's: phones fuse Wi-Fi and cell positions and smooth tracks, so the scatter it logs is a floor,
not the collar's. Motion comes from GPS speed (the collar's default), not the phone's accelerometer.

## State (2026-12-11)
0.3.0: GPS log mode added beside the collar (Codex #110's logger, kept whole as its own service; the PR's removal of
the collar was not taken). Builds; unit tests pass (Report 1, FixQuality 3, DayReport 2). Both modes end in a report tied to project files. Not on a phone yet.
0.2.0: report screen, battery-mindful loop (30 s max between firmware wakes with the screen off, notification every
5 min, buffered log). Built (`assembleRelease`, NDK 27.1, minSdk 29, arm64 + x86_64). The native sources were checked on the PC with the
synthetic walk: same states and 4 pulses as `tools/walk_replay.mjs --synthetic`. Never installed on a phone: Doze,
GPS duty-cycling and the tone are untested. The service is not restarted if Android kills it (START_NOT_STICKY); the
log keeps everything up to the kill.
