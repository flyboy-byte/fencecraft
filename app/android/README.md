# Fencecraft GPS log for Android

Use the Android app to collect GPS evidence during an ordinary day. Use the [walk website](https://ranch.flyboybyte.com/walk/) for deliberate fence walks and firmware replay.

- **Start logging** asks for precise location. While active, the app requests Android's GNSS provider roughly once a minute, for up to 20 seconds per attempt. A point has to be acquired in that attempt, at most five seconds old at receipt, with reported horizontal accuracy of 25 m or better. These are initial logging defaults.
- A skipped attempt records timing and the reason, without coordinates. The accuracy threshold filters points. Indoor and outdoor conditions can both cause skipped attempts.
- **Mark** timestamps a short note such as “stepped outside”, “in pocket” or “started driving”.
- **Stop logging**, then **Export log** to choose an Android document location. Logs stay in app-private storage and append across sessions. The app has no Internet permission or automatic upload. Remove local app data through Android settings if you no longer want to retain it.

Each JSON line has a type, session ID, UTC wall time, elapsed monotonic time and airplane-mode state and battery percentage when available. A kept fix also has the provider's acquisition times, latitude, longitude, accuracy and optional reported speed and bearing. Satellite count used in a fix is recorded when the status callback supplies it during the attempt. The Android provider can use OS or cached assistance. The export contains provider fixes, with no raw satellite pseudoranges or derived direction values. Existing v0.2 walk logs remain in app storage after an update. Export any required walk logs from v0.2 before installing this version because the new screen exports the day log format.

## Build and check

Install JDK 21 and Android SDK Platform 35, then run from this directory:

```sh
./gradlew testDebugUnitTest assembleDebug
```

For the first device check, walk outdoors with the screen locked, go indoors, then return outdoors. Add markers. Export after stopping and check for kept fixes, skipped reasons, and a new point on exit. Repeat a short route with connectivity off and compare timing and battery. The explicitly started foreground service uses a partial CPU wake lock to preserve screen-off cadence and releases it on stop. Measure the phone battery cost in that test.

Signed release builds use `tools/release_phone_collar.sh`. Walk-page files and browser replay stay in `app/web/walk/` and `tools/walk_replay.mjs`.
