# How simulation engines organise their development (2026-12-01)

Status: **research digest, kept for later** (owner, 2026-12-01: document all of it; CI is too slow and the engine isn't
complete enough to adopt most of it yet; the growth order is parked, #105). Gathered by a Sonnet research agent that
read the pages linked below (**DOCUMENTED**, paraphrased by a summarising fetch tool); anything else is marked.
Companion to [engine-prior-art-2026-12-01.md](engine-prior-art-2026-12-01.md) (their architecture).

## What each project does
| Project | Order it grew | Run the world | Scenario tests | Process notes |
|---|---|---|---|---|
| **ArduPilot** ([history](https://ardupilot.org/dev/docs/common-history-of-ardupilot.html), [SITL](https://ardupilot.org/dev/docs/sitl-simulator-software-in-the-loop.html), [autotest](https://ardupilot.org/dev/docs/the-ardupilot-autotest-framework.html)) | 2010 a hardware-in-the-loop X-Plane setup; 2011 "AutoTester"; 2012 AP_HAL for many boards; 2013 GitHub | `sim_vehicle.py`; autopilot compiled native with a built-in physics model, external sims optional | `autotest.py build.Copter test.Copter`, one sub-test by name, `--list`, `--gdb`; a bisect helper finds the commit that broke a named test | CI per vehicle, sharded into 9 jobs, path filters skip unrelated changes, new pushes cancel old runs, logs uploaded on failure; releases about yearly |
| **PX4** ([simulation](https://docs.px4.io/main/en/simulation/), [testing](https://docs.px4.io/main/en/test_and_ci/), [MAVSDK tests](https://docs.px4.io/main/en/test_and_ci/integration_testing_mavsdk.html)) | SITL on Gazebo first, then HITL, then SIH, a physics model inside PX4 itself (REPORTED) | `make px4_sitl gz_x500` (3D) or `make px4_sitl_sih sihsim_quadx` (headless, "fastest way to iterate") | pytest + MAVSDK against SITL, mostly the headless one; a fresh instance per test; timeouts in simulated time | test pyramid: unit, fuzz, sanitizers → integration in sim → hardware bench → test flights; reference docs generated from code ("do not manually edit") |
| **Gazebo Sim** ([start](https://gazebosim.org/docs/latest/getstarted/), [releases](https://gazebosim.org/docs/all/releases/), [contributing](https://gazebosim.org/docs/latest/contributing/)) | — | `gz sim shapes.sdf` (a sample world proves the install); `-s` headless | tests in fixed places: beside the source, `tests/integration`, `tests/regression` (named by issue) | small PRs; releases 1-2 a year, long-term ones for ~5 years |
| **Zephyr** ([native_sim](https://docs.zephyrproject.org/latest/boards/native/native_sim/doc/index.html), [Twister](https://docs.zephyrproject.org/latest/develop/twister/index.html), [RFCs](https://docs.zephyrproject.org/latest/contribute/proposals_and_rfcs.html)) | native_posix → native_sim | firmware + kernel compiled to a Linux program; simulated time decoupled from the clock, so runs are deterministic | Twister finds tests from `tests.yaml` (tags, timeout, harness); a fast `--integration` tier for CI, `-l` for all | an RFC only for new or changed interfaces and removals, **not** for a new board, driver, refactor or small change; five headings: Overview, Motivation, Design, Alternatives, Test Strategy |
| **CARLA** ([quickstart](https://carla.readthedocs.io/en/latest/start_quickstart/), [scenario runner](https://github.com/carla-simulator/scenario_runner)) | — | run the server, then an example script | scenarios in Python or OpenSCENARIO, versioned to match the engine | versioned Docker images, never `latest` |
| **Renode** ([testing](https://renode.readthedocs.io/en/latest/introduction/testing.html), CONTRIBUTING) | — | — | `renode-test x.robot`, parallel, headless; a failed test saves a snapshot | a bug report comes with a failing test; the fix is a failing-test branch then a fixing branch; every commit builds |

## Practices, for when the engine is ready (none adopted yet)
1. One command runs the world, with a sample world that proves the install (PX4, Gazebo).
2. A cheap headless sim is the default; the visual one (our web demo) is a viewer of the same engine (PX4 SIH, Gazebo `-s`).
3. Every new part ships with one scenario test: setup, script, pass/fail, fixed seed, timeouts in simulated time (PX4, ArduPilot).
4. Two test tiers: fast on every push, full nightly; skip runs when only docs change (Zephyr, ArduPilot).
5. A failing test before a fix; every commit builds so a bisect works (Renode, ArduPilot).
6. A short design note only when an interface changes (Zephyr's RFC rule); otherwise a decisions row is enough.
7. Reference tables (protocol messages, settings) generated from code, not hand-written (PX4).
8. The demo runs a tagged build that the tests passed (CARLA, PX4).
Not for a one-person project: steering committees, release freeze calendars, multi-OS builds, two-reviewer rules,
CLAs, separate scenario repos.

## Their growth order, mapped to ours (parked, #105)
Sim → automated scenario tests → hardware abstraction for many boards → hardware last. For Fencecraft that would read:
firmware core over the HAL (have it) → one command → scenario format and 5-10 scenarios → tests on every push → merge
the two sims behind those tests → end-to-end scenarios through the app → radio as its own part → demo from a tested
build → the Wio L1 as one more HAL, running the same scenarios.

## Gaps
Not read: PX4's PR test workflows, CARLA's contributing page, the BabbleSim page. No CI timings found anywhere. When
each project added scenario tests is documented only for ArduPilot (2011).
