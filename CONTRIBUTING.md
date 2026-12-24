# Contributing to Fencecraft

For people and AI agents. The repo is public and GPL-3.0-or-later: what you push is published under that licence.
Reviewing rather than changing code? See [docs/audits/README.md](docs/audits/README.md).

## Six ways to help
| You have | Do this |
|---|---|
| Ten minutes and a phone | Try the [demo](https://demo.fencecraft.flyboybyte.com), then **Help → Tell us what you think**. If you run cattle, this is worth more than code |
| An hour and Docker | Follow [docs/first-ranch.md](docs/first-ranch.md) part 1 and fix whatever tripped you up |
| Code | Pick a job from [docs/outside-work.md](docs/outside-work.md): each has a size, what it needs, where to start and what "done" means |
| A computer you can leave running | [docs/background-runs.md](docs/background-runs.md): tests to copy, paste and leave overnight. The result is worth a pull request even when nothing breaks |
| An AI agent with spare capacity | The same page has a prompt to paste. Different tracks can run side by side |
| A trade: vet, radio, high voltage, tack, telemetry | [docs/outside-people.md](docs/outside-people.md) says what we'd ask you |

## How work arrives
- **Anyone:** fork and open a pull request (the template asks the questions). For anything bigger than a fix that isn't on the job page, open an issue first.
- **One job, one pull request.** Title it with the job number; the open pull request is your claim.
- **What happens next:** Claude reads it, checks the claims a decision rests on, fixes small gaps, merges and ships. Findings are proposals; the owner decides what is built. Licence, money and
  contact with outsiders go to him as questions.
- **The owner's own agents:** see [AGENTS.md](AGENTS.md) "How to work".

## Before you write code
Read [AGENTS.md](AGENTS.md): what this is, the read order, and the core design rules, which don't bend. Then only the
room you work in (its README).

## Set up and check
```sh
python -m venv .venv && .venv/bin/pip install -e '.[dev]'      # Python: engine, base agent, sim, tools
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # C++ firmware
.venv/bin/pytest -q -m "not db and not native and not browser"  # fast Python tests
tools/check.sh                                                   # everything (~10 min; engine tests need Docker)
tools/local-ranch.sh up 10                                       # a whole simulated ranch: http://127.0.0.1:8800
```
| Without | You can still | You can't run |
|---|---|---|
| Docker | firmware tests, fast Python tests, the app's JavaScript tests (`node --test tests/web/*.test.mjs`), all research jobs | engine tests, a local ranch, the install check |
| A C++ compiler | server, app, docs, research | anything marked "simulator" |
| Zephyr (~2 GB, `tools/build_collar.sh` fetches it) | everything but board builds | the Wio, T096 and Pi-free base images |

**A skipped test is not a pass.** Database and simulator tests skip quietly when Docker or the firmware build is missing: read the end of the output and say so in the PR.

**Moves and planner changes:** judge them on whole rotations over several seeds (`tools/planner_move_trial.py --loop --after-min 600 --seeds 1 2 3 4 5 6 7 8 9`). Single short moves have given the wrong answer here.

For a PR, say which test proves the change and what you did not run. Never skip, delete or loosen a test to get green.
No secrets in the repo. Say if an AI agent wrote the change (a `Co-Authored-By` line is enough).

Security problems go through [SECURITY.md](SECURITY.md), not issues. By contributing you agree your work is licensed
GPL-3.0-or-later, like the rest of the repo; code from elsewhere keeps its own licence and needs a note where it lands.
Pull requests run [CI](.github/workflows/ci.yml): the firmware host tests, the fast Python tests, and a fresh install with a simulated ranch on a server and an ARM machine.
