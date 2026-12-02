# Repo audit, 2026-11-27 (document only, nothing fixed)

Status: audit by Claude (**PROPOSED**). Nothing in the code was changed for this audit; every "suggested fix" below is
a suggestion for the owner to accept or not. The cow and simulator findings are in
[cow-audit-2026-11-27.md](cow-audit-2026-11-27.md).

## How it was done
- Read: `firmware/common` safety path (`limits.hpp`, `cue.cpp`, `stim.cpp`, `geofence.cpp`, `crypto.cpp`, `proto.cpp`, the
  fence, config and downlink handling in `collar.cpp`), `server/engine` (`api.py`, `config.py`, `ingest.py`, parts of
  `fences.py`), `base/agent`, `deploy/` (compose, Dockerfile, nginx, scripts), `.gitignore`/`.dockerignore`, and a search of
  `app/web` for unsafe DOM use.
- Ran: C++ build with `-Wall -Wextra -Wshadow -Wconversion -Wsign-conversion -Wold-style-cast`, `clang-tidy`
  (bugprone, cert), `flake8` (F, E9), `ruff` (broad rule set), the 39 C++ tests, and the Python tests that need no Docker
  (`test_agent.py`, `test_fence_fixtures.py`: 5 passed).

## Findings, worth fixing (suggestions only)

| # | Where | What | Why it matters | Suggested fix |
|---|---|---|---|---|
| R1 (**fixed** 2026-11-27: database errors fail the batch with 503) | `server/engine/ingest.py` 141-150 | Any exception while applying one message is logged and skipped, and `done` still advances, so the batch is acknowledged and the agent deletes it | A transient database error (deadlock, brief disconnect) permanently loses a real report or pulse event. Only a malformed message should be skipped | Skip on decode/validation errors only; let database errors fail the batch so the agent retries |
| R2 | `server/engine/api.py` 78, 127-168 | Session tokens are stateless: logout only deletes the cookie, the token stays valid for `session_days` (30), and `/api/login` also returns it in the body. With `OP_SECRET` unset the signing key is an unsalted SHA-256 of the password (`compose.yml` defaults `OP_SECRET` to empty), and the password minimum is 8 characters | A stolen token allows offline guessing of the password; a lost phone cannot be logged out | Require `OP_SECRET` (or generate and store one); consider a server-side session or revoke list |
| R3 (**fixed** 2026-11-27) | `server/engine/api.py` 130-132 | `valid()` uses `str.isdigit()` then `int()`. A cookie such as `²` passes `isdigit()` and `int()` raises `ValueError` | An uncaught exception: 500 instead of 401 (found by reading; confirmed `'²'.isdigit()` is `True` and `int('²')` raises) | Use `isdecimal()`/`isascii()` or catch `ValueError` |

## Findings, minor

| # | Where | What |
|---|---|---|
| R4 | `api.py` 80, 156-163; `compose.yml` | The login failure table is per IP and never pruned. Compose sets `OP_PROXY_IPS="*"`, so any container on the compose network (e.g. the `sim` profile) could send a spoofed `X-Forwarded-For`; the port is bound to localhost, so this is low risk |
| R5 | `api.py` 456-457 | The CSV formula guard prefixes `= + - @` but not tab or carriage return (the other characters the usual guidance lists) |
| R6 | `api.py` 184 | The base id is hard-coded to `"base1"`: one base station per engine (matches "one herd only" in `server/docs/engine.md`, but not stated as a limit there) |
| R7 | `AGENTS.md`, `SPEC.md` vs `limits.hpp` | Docs say targets ~0.34 J sheep / ~0.7 J cattle; the code ceilings are 340 mJ sheep / 450 mJ cattle, and level 3 is 300 mJ. So the sheep ceiling equals the Nofence figure rather than being "far below" it, and the cattle ceiling is lower than the doc's 0.7 J. The doc should say which numbers are the code's |
| R8 | `collar.cpp` `save_events()` | The whole event queue struct is written to flash on every event and ACK. Size and write rate against the chosen flash's wear limit were not checked |
| R9 | `stim.cpp` `PulseSequencer::init` | Dereferences `hal` without a null check (the other entry points check). Cosmetic: the firmware always passes a HAL |
| R10 | lint | Unused import `FenceSpec` (`sim/opsim/scenario.py:13`); unused variable `h` (`tests/test_engine.py:303`); unused variable `started` (`tools/soak.py:473`); unused `nonlocal rest` (`hardware/stimulus/checks/finish_routes.py:356`). Clang's `-Wconversion` warnings are only int-to-float conversions in `geofence.cpp` (lines 97, 99); clang-tidy's widening notes in `collar.cpp:163` and `crypto.cpp` are harmless (the values fit) |

## Checked and fine
- **Crypto:** AES-CCM is built in the standard way (flags, nonce, 2-byte counter, tag), the tag is compared without an early
  exit, and the output is zeroed on failure.
- **Nonce reuse:** the collar saves its frame counter at boot (+16) and every 16 frames, so a reboot cannot reuse a nonce
  (traced through `boot()` and the send path).
- **Fence download:** chunks are assembled and CRC-checked, then decoded into a scratch fence (`scratch_`); the live fence is
  only replaced after a successful decode, so a bad download cannot corrupt it. Config is rejected whole, never clamped.
- **Pulse gating:** audio escalation first, outward heading, not stationary, zones 1-2 only, per-event and 24 h caps that
  survive a bad clock, minimum interval, fix quality, battery, safe state, and a sequencer that latches faults on over-voltage,
  uncommanded discharge, charge timeout and stuck charge.
- **Backend:** every SQL value is parameterised (the few f-strings splice constants); the CSP forbids inline script and the
  app has no `innerHTML`/`eval`; secrets and `.env` are git-ignored and `make-env.sh` writes mode 600; containers run as a
  non-root user; ports bind to localhost; the agent ACKs a collar only after the event is stored.
- **Tests:** 39 C++ tests and the 5 Docker-free Python tests pass.

## Not covered
Engine and end-to-end tests (they start a Postgres container; not run), `base_radio.cpp`, `firmware/sim/sim.cpp`,
`tools/opcodec`, the app's UI logic, the KiCad checks under `hardware/stimulus`, and most claims in the docs. A deploy on a
Pi was not tried.
