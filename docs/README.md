# Docs index

Start with [AGENTS.md](../AGENTS.md). This folder holds cross-room docs only; each room keeps its own `docs/` and a
README (what it is · run it · pieces · talks to · state · docs).

## Rooms
| Room | Folder | What |
|---|---|---|
| Collar | [firmware/](../firmware/README.md) | collar firmware: fence, cues, limits, radio; Wio L1 board layer (Zephyr) |
| Base | [base/](../base/README.md) | Pi base agent and base radio |
| Engine | [server/](../server/README.md) | ingest, API, fences, moves, rotations, alerts, sandboxes |
| App | [app/](../app/README.md) | rancher's phone app (web) and the phone collar app (`app/android/`) |
| Sim | [sim/](../sim/README.md) | ranch engine: world, cows, every room at once |
| Hardware | [hardware/](../hardware/README.md) | pulse board v1 (`stimulus/`, state in its `STATE.md`), hybrid pulse research prototype (`hybrid/`), collar top unit (`collar/`) |
| Deploy | [deploy/](../deploy/README.md) | VPS and Compose |
| Website | [site/](../site/README.md) | fencecraft.flyboybyte.com: home page, builders page, manual; `tools/deploy_site.sh` |
| Tools | [tools/](../tools/README.md) | release, fleet digest, trials, battery budget, codecs |

## This folder
- [decisions.md](decisions.md): the owner's active decisions; its top says what counts as one and how the list is audited.
- [first-ranch.md](first-ranch.md): setting up a real ranch, in order: server, radios, base, first collar.
- [outside-work.md](outside-work.md): jobs for AI models and contributors, by track and size, with prompts to paste; what is never handed off.
- [outside-people.md](outside-people.md): vets, ranchers, engineers and paid help: who, when, and a message ready to send.
- [manual.md](manual.md): how it works, in tables (collar states, pulse rules, fences, moves, alerts); built into the website.
- [test-results.md](test-results.md): what was tested, what it found, what it changes.
- [design-review-2026-12-08.md](design-review-2026-12-08.md): the owner's walk through each subsystem (leanings, not rulings).
- [system-integration.md](system-integration.md): the chain from collar to app.
- [../base/docs/base-options.md](../base/docs/base-options.md): where a base can go, which boards, and what has to be proven before one is trusted.
- `business/` (plan, managed ranch economics, rancher walkthrough, validation), `research/` (outside evidence; dated files are snapshots),
  `interviews/` (rancher notes, no names), `audits/` (reviews: one file each, first line is the verdict; process in
  [audits/README.md](audits/README.md)), `history/` (superseded docs, kept whole).

The index as it stood before 2026-12-11, with a one-line summary of every audit: [history/docs-index-to-2026-12-11.md](history/docs-index-to-2026-12-11.md).
