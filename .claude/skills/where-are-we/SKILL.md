---
name: where-are-we
description: Start or resume a Fencecraft (open-pasture) session - read the 60-second picture, check git, open pull requests, the live commit and the server's services, and say where things stand in five lines. Use at the start of a session, after a compaction, or when the owner says "resume", "where are we" or "wyd" with no task in hand.
---

# Resume: where Fencecraft stands, in five lines

Read, in this order and no more unless the task needs it:
1. `AGENTS.md`, the "In 60 seconds" section.
2. `HANDOFF.md` (in progress and trip-wires).
3. `PLAN.md` §3 (the current phase's steps).
4. The "Live now" list at the top of `docs/decisions.md`. Older rows are history; don't act on them alone.

Check, don't assume (read-only):
```sh
git status -sb && git fetch -q && git log --oneline -3 origin/main
gh pr list --state open                         # another model may have filed an audit
ssh flyboybyte 'cat /opt/open-pasture/DEPLOYED_COMMIT; systemctl is-active open-pasture-{engine,sim,agent,sandbox}'
ls docs/audits/                                  # a new outside audit since the last session?
```

Then tell the owner, in five short lines:
1. The live commit and whether `main` is ahead (and by what: code or docs only).
2. All four services up, or which isn't.
3. The phase and the next step (PLAN §3).
4. Anything in HANDOFF marked in progress or not to deploy.
5. Anything new: open PRs, new audit files, a test or deploy that failed.

Don't start work and don't write a paste-back; ask what to do next if the owner hasn't said. Don't re-raise anything in
HANDOFF's trip-wires or the "Live now" list.
