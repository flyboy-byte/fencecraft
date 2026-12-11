# Phone collar (Android)

The collar firmware on an Android phone, all day in the background: you carry the phone, it behaves as the collar would.
Same C++ core as the board build and the walk page (`firmware/common` + `firmware/web/wasm_collar.cpp`, built with the
NDK), the phone's own GPS, the firmware's own buzzer tones, a vibration for a pulse. Built 2026-12-11 (owner asked: run
the firmware against real GPS without having to sit with the walk page). **Not yet run on a phone.**

## Run it
Build (JDK 21; the system JDK 27 is too new for Gradle 8.14):

    cd app/android
    JAVA_HOME=/usr/lib/jvm/java-21-openjdk ./gradlew assembleRelease
    # app/build/outputs/apk/release/app-release.apk (debug-signed, for sideloading)

On the phone: install, allow location and notifications. Set a fence (a square around you, or walk to each corner and
tap Mark corner), set the warning-zone width, tap Start, pocket the phone. A notification shows the state. Stop, then
Share log: the walk goes to `Download/Fencecraft/` and the share sheet.

Replay a log through any later firmware: `node tools/walk_replay.mjs walk-YYYYMMDDHHMM.json` (the walk page's format).

## Pieces
| File | What |
|---|---|
| `app/src/main/cpp/` | CMake build of the core + the JNI bridge (`jni_collar.cpp`, the `wf_*` calls) |
| `CollarService.kt` | Foreground service: firmware thread, GPS, tone, vibration, log, notification |
| `MainActivity.kt`, `FenceView.kt` | The one screen: fence setup, live state, track drawn in metres (no map tiles) |
| `NativeCollar.kt` | The JNI surface and the phone-accuracy → HDOP/satellite mapping (the same as `collar.js`) |
| `WalkLog.kt`, `Tone.kt`, `Prefs.kt` | Log as JSON lines, exported as a walk; square-wave buzzer; saved fence |

## How it keeps CPU and battery low
- The firmware runs only when it asked to be woken or a fix arrives (≤ 1 s between screen updates, 0.1 s while a tone plays).
- **The phone's GPS is on only while the firmware has its GPS on**, as on a collar: far from the line it sleeps between fixes.
- The tone thread exists only while a tone plays. A partial wake lock holds the CPU's schedule with the screen off.
- The GPS is the battery cost; expect roughly what a navigation app costs while the firmware keeps GPS on. Not measured.

## Not real here (as on the walk page)
No radio (no base; uplinks go nowhere), a full battery, a model of pulse board v1 (15 µF, 312 V) for the pulse. A
phone's GPS is not the L76K's: phones fuse Wi-Fi and cell positions and smooth tracks, so the scatter it logs is a floor,
not the collar's. Motion comes from GPS speed (the collar's default), not the phone's accelerometer.

## State (2026-12-11)
Built (`assembleRelease`, NDK 27.1, minSdk 29, arm64 + x86_64). The native sources were checked on the PC with the
synthetic walk: same states and 4 pulses as `tools/walk_replay.mjs --synthetic`. Never installed on a phone: Doze,
GPS duty-cycling and the tone are untested. The service is not restarted if Android kills it (START_NOT_STICKY); the
log keeps everything up to the kill.
