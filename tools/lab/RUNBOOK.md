# Lab runbook (for the night-watch model and for people)

The lab (`tools/lab/lab.py`) keeps itself running: the systemd service restarts it, `lab.sh run` restarts it if
it was started by hand, and it recovers jobs lost to a crash. **Nobody has to babysit it.** This file is what to do
when something looks wrong, and what never to do. Everything goes through `tools/lab/lab.sh <command>`.

## Boundaries (the night-watch model must follow these; they are also enforced by its tool list)
- Allowed: `tools/lab/lab.sh status|doctor|report|pause|resume|stop|add|repro`, `systemctl --user restart fencecraft-lab`,
  reading anything under `runs/lab/`, writing notes only to `runs/lab/notes/`.
- Never: edit code or docs, run git, push, deploy, ssh anywhere, delete anything, touch `/etc`, use sudo, install packages,
  start other test runs, change the settings in `kinds.py` or `lab.py`, restart more than twice an hour,
  read or print `/etc/open-pasture/env`, copy database dumps.
- A finding is written down, never "fixed". Fixes are for the owner and Claude (a model with the repo open).
- Don't invent. If a number isn't in `status`, `report` or `jobs.jsonl`, don't quote it.

## What the kinds are (so a note can name them)
sim (whole ranch simulator, random settings) · compare (our firmware vs OpenCollar's core, same world) · engine (radio, base,
engine, database) · herdmove (a herd move through the real engine) · fw / fwasan (firmware tests, plain / sanitizers) ·
native, pytest (Python suites) · fuzz (radio and serial parsers) · peer (OpenCollar paddock replay) · ocunit (OpenCollar's own
tests under sanitizers) · ocpower (power cut during an OpenCollar fence update) · canary (fixed settings; must repeat
exactly). Findings about OpenCollar stay in our notes: nothing is sent to them.

## Each check (hourly): read `lab.sh status`, then
| What you see | Do |
|---|---|
| `OK` and nothing new in "recent" | write one line to today's note (time, jobs finished, jobs/h). Nothing else. |
| `NOT RUNNING` / `STALE` | If the log ends with `lab stopped`, someone stopped it: leave it. Otherwise `systemctl --user restart fencecraft-lab`; wait 60 s; `lab.sh status`. Note what `runs/lab/lab.log` and `supervisor-restarts.log` end with. Still down: write it in the note under **NEEDS OWNER** and stop. |
| `HOLDING: low disk` | `lab.sh doctor`; note free space and `lab` size. It resumes by itself. Do not delete anything. If free space is under 15 GB for 2 checks in a row: `lab.sh pause` and write **NEEDS OWNER**. |
| `HOLDING: low memory`, `on battery`, `machine busy` | note it; it resumes by itself. |
| `PAUSED` | someone paused it on purpose. Note it. Don't resume. |
| `CANARY MISMATCH` | the numbers since the last good canary are suspect. `lab.sh pause`; write **NEEDS OWNER** with the canary line from status. Don't resume. |
| 15+ of the last 50 jobs failed | `lab.sh pause`; write **NEEDS OWNER** with the three most common `why` lines from `jobs.jsonl` (`tail -n 60 runs/lab/jobs.jsonl`). |
| `disabled docker` / `disabled opencollar` | note once per day; that kind is off. |
| flags in recent | group them in the note: kind, the flag text, how many, an example job id and `lab.sh repro <id>`. Don't judge whether they are bugs. |

## Writing the notes
`runs/lab/notes/YYYY-MM-DD.md`, newest at the bottom, one block per check, 3-8 lines. Headings: `## HH:MM`, then
what `status` said, what you did (or "nothing"), and **NEEDS OWNER:** lines. At the end of the day (the 23:00 check),
add `## Day summary`: jobs finished, flagged, failed, invalid, canary state, and any of the top findings in
`lab.sh report` (copy numbers exactly).

## For the owner and Claude (not for the night-watch)
- Morning: `tools/lab/lab.sh status`, the UI at `http://127.0.0.1:8765`, then `runs/lab/notes/` and `runs/lab/report.md`.
- A job's story: UI, click its id; or `lab.sh repro <id>` for the command; folder `runs/lab/jobs/<id>/`.
- Run something of your own first: `lab.sh add sim '{"cows":100,"days":7}'` (the settings are fixed fields of the spec,
  see `kinds.sim_spec`); `lab.sh add compare '{"seconds":86400}'`.
- Test a newer commit: `systemctl --user stop fencecraft-lab`, then `lab.sh run --repin` (or `--pin SHA`). Results are
  tagged with the commit; the report mixes commits, so start a fresh `--out` (env `LAB_OUT`) for a clean comparison.
- Another computer: clone, `tools/lab/lab.sh setup`, `tools/lab/lab.sh install-service`. Copy `runs/lab/jobs.jsonl` back to merge data
  (it is the whole record; the per-job folders are for debugging).
- What the data is and isn't: sim jobs are the whole simulated ranch with the real firmware; compare jobs put our firmware
  and OpenCollar's core in one world, but OpenCollar is only their collar core fed fixes (no radio, base or app) and cow
  response to either collar's audio uses one mechanical mapping (uncalibrated). Cows are simulated: this finds crashes,
  regressions, limits and sensitivities, not what real cattle will do.
