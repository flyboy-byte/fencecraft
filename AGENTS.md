# AGENTS.md: start here (any model, any session)

Authoritative for all agents; `CLAUDE.md` imports it. Edit here, not there.

## What this is (2026-12-13)
**Fencecraft**: an open-source GPS virtual-fence collar for **cattle** you buy once, a LoRa base on a Raspberry Pi, a
self-hostable engine and a phone app. Owner: Logan (flyboy-byte). Public repo, GPL-3.0-or-later: **pushing publishes**.
Code paths still say open-pasture.
- **Built (software):** collar firmware core (C++17, builds for the Wio Tracker L1 and, bench only, a Heltec T096 under
  Zephyr, GPS and radio field-tested on both 2026-12-25, the fence rules not yet run on a board),
  base agent (Pi; a Pi-free Zephyr version runs in native_sim), engine, ranch app, a simulated ranch running all of it: https://demo.fencecraft.flyboybyte.com (`/mine` = private).
- **Hardware is active, none built.** The pulse board is the go/no-go and the dominant priority:
  v1 boards arrived (noted 2027-01-01), not hand-soldered or powered yet. No rancher has tried it.

## Read, in this order
1. `PLAN.md`: where things stand and what is next. The only state file.
2. `docs/decisions.md`: the owner's active decisions. Older text is in `docs/history/`: don't act on it alone.
3. `SPEC.md` if the work touches what the system must do (§7 for safety rules).
4. Your room's README: `firmware/` collar, `base/`, `server/` engine, `app/`, `sim/`, `hardware/` (pulse board:
   `hardware/stimulus/STATE.md`), `deploy/`, `site/`. `ROADMAP.md` for the order of phases.

Ignore unless asked: `docs/history/`, `*/archive/`, dated audits in `docs/audits/`, `runs/`.

## Core design rules
Changing one needs the owner and a dated row in `docs/decisions.md`.
- **Fence logic runs on the collar** (#4). The radio is never in the cue loop.
- **The pulse is never commanded over the air.** Air changes fences and settings only within compile-time limits.
- **Pulse rules** (audio first, outward heading, caps, way home, fault handling): `SPEC.md` §7, which keeps the owner's
  words, the built limits and their conflicts apart. **Cue behaviour is open until hardware:** the firmware's is
  interim; don't build on it or change it on hypotheticals, and never let it shape a hardware decision.
- **Cows choose their own movement:** a fence move changes the enclosure and cues, never a cow's destination.
- **No dog-collar 433 MHz triggering**; purpose-built large-animal stage. Own firmware, not Meshtastic.
- **Reuse first:** check `docs/research/prior-art-github.md`; mind licences (AGPL/GPL/CC-NC can't be pasted).

## How to work
- **Reason first, test last** (owner, 2026-12-04). While building, run at most the one test file you touched, and only
  when its result would change your next step. The full `tools/check.sh` runs once, inside `tools/release.sh "what
  changed"`. A failure in code you didn't touch: one line in PLAN "Open, smaller", move on.
- **Deploy, order, spend, or post outside the repo only on the owner's word.** No outreach to researchers, suppliers
  or openpasture without his OK.
- **Claude commits straight to `main`; every other agent sends one PR per job** (`codex/<topic>`, `gemini/<topic>`, rebased on main).
  The checkout is shared: `git status` and `gh pr list` before starting; never overwrite another agent's work.
- **Open PRs from outside agents (owner, 2026-12-21, 2026-12-23):** Claude reads each one, fixes small gaps, merges in stack order, runs the full check
  and ships with `tools/release.sh`, then reports. Licence, money and outreach PRs go to the owner as questions.
- **Nothing staged:** no scripted herd, hand-placed cow or picked seed shown as typical.
- **Provenance:** owner choices are CHOSEN, his ideas LEANING, an agent's suggestions PROPOSED (agent name). Every
  decision row has a why: his words, *(inferred)* or *not recorded*. Never invent his reason.
- **Questions for the owner go through the question tool** (2-4 options, recommended first), never as a list in a
  reply or a doc. Ask only on a real gray area that changes what gets built; otherwise pick, do it, and say what you picked.
- **Decisions** (`docs/decisions.md`, its top says how): only the owner's real choices, not small things. Apply one in
  the same turn; audit the list at every docs pass. State rules plainly where the work is; cite a decision number only
  where a reader needs the why.
- **State changes go in PLAN.md; decisions in `docs/decisions.md`** (and `SPEC.md` if the system changes). Done work
  leaves PLAN; git and `docs/history/` keep it. A superseded doc moves to `docs/history/` whole.
- **Don't quote test counts in docs**; name the command that checks. Numbers and dates you do write must match the code.
- **Hand work off** (owner, 2026-12-22: "not just codex"): jobs for other models are in `docs/outside-work.md`,
  people and paid help in `docs/outside-people.md`. New work that someone else could do better goes there, with a start file and a "done when".
- **Outside reviews:** `docs/audits/README.md`. Findings are proposals; the owner picks.
- Commits: short imperative subject. Keep answers short; the owner often reads on a phone.

## Build and run
```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # collar core
python -m venv .venv && .venv/bin/pip install -e '.[dev]' && .venv/bin/pytest -q tests/<file>.py      # one file
tools/build_collar.sh          # Wio L1 build (Zephyr)
tools/local-ranch.sh up 10     # whole simulated ranch at http://127.0.0.1:8800
tools/release.sh "what changed"   # check + deploy; owner's word only (--check-only to skip the deploy)
```

## Baseline
Firmware C++17, no heap after boot, core over a HAL. Radio US 915 MHz SX1262, own protocol, SF9/BW500 default. Base
Raspberry Pi with a base-radio board on USB serial. Engine Python (FastAPI) + PostgreSQL/PostGIS, PWA app, Docker
Compose; must run on a Pi 4. Region: Texas panhandle and eastern New Mexico. Regulations parked while
personal/friends only.

## Skills (`.claude/skills/`)
`where-are-we` (session start), `design-review` (walk the owner through a subsystem), `cold-read`, `docs-pass`.
