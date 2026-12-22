# Contributing to Fencecraft

For people and AI agents. The repo is public and GPL-3.0-or-later: what you push is published under that licence.
Reviewing rather than changing code? See [docs/audits/README.md](docs/audits/README.md).

## How work arrives
- **Looking for something to do?** [docs/outside-work.md](docs/outside-work.md) lists jobs with a starting file and what "done" means.
- **Anyone:** fork and open a pull request (the template asks the questions). For anything bigger than a fix, open an
  issue first.
- **The owner's own agents:** see [AGENTS.md](AGENTS.md) "How to work" (Claude to `main`, Codex a PR per task).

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
For a PR, say which test proves the change and what you did not run. Never skip, delete or loosen a test to get green.
No secrets in the repo. Say if an AI agent wrote the change (a `Co-Authored-By` line is enough).

Security problems go through [SECURITY.md](SECURITY.md), not issues. By contributing you agree your work is licensed
GPL-3.0-or-later, like the rest of the repo; code from elsewhere keeps its own licence and needs a note where it lands.
Pull requests run [CI](.github/workflows/ci.yml): the firmware host tests and the fast Python tests above.
