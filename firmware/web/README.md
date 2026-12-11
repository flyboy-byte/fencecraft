# firmware/web: the collar firmware in a browser

The collar core (`firmware/common`) compiled to WebAssembly with plain clang and wasm-ld (no emscripten): the core has no
heap and needs four std headers, shimmed in `shim/`. `wasm_collar.cpp` is a HAL the page drives: the phone's GPS fixes
and motion in, the buzzer frequency, cue state and pulse decisions out. No radio (the fence goes straight to flash), a
full battery, and the sim's pulse-board model.

| File | What |
|---|---|
| `build.sh` | Builds `app/web/walk/collar.wasm` (~37 KB). Reproducible: the same clang gives the same bytes |
| `wasm_collar.cpp` | The HAL and the exports (`wf_*`) |
| `freestanding.cpp` | The few libc pieces the wasm build needs; the Android app (`app/android`) builds `wasm_collar.cpp` with the NDK's libc instead |
| `shim/`, `imports.txt` | Freestanding std headers; sin/cos/atan2 come from the page's `Math` |

Used by `app/web/walk/` (the "Walk the fence" page: you are the cow, on your phone's GPS) and `tools/walk_replay.mjs`
(a saved walk replayed through the same build). `tests/test_walk_wasm.py` fails if the committed `collar.wasm` isn't
today's firmware: after any change under `firmware/common`, run `firmware/web/build.sh` and commit the result.

Assumption to know: a phone gives an accuracy radius, the collar wants HDOP and satellites. `app/web/walk/collar.js`
maps HDOP ≈ accuracy ÷ 2.5 m (pulse allowed at 5 m or better) and 9 satellites at ≤ 10 m. A phone's GPS is not the
L76K's; nothing here says how the collar's own GPS will do.

Found with it (2026-12-07): the GPS sleep after the first fix out of SAFE (fixed in `96bab45`).
