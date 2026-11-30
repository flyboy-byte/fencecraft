# Fencecraft review handoff

Snapshot 2026-11-30. The [PR review guide](docs/audits/codex-pr-review.md) records the branch bases, merge order,
code entry points and rollout tests. Start the hosted stack at [#17](https://github.com/flyboy-byte/fencecraft/pull/17).
[#26](https://github.com/flyboy-byte/fencecraft/pull/26) is the shared base for the latest work. See the review guide for
the small follow-up branches and a scratch-merge command. The VPS was not changed.

The regular ranch should feel like operating a real cattle herd. The sandbox uses the same map, herd, fence and alert
workflows, adds simulator controls behind Advanced, and belongs to one browser. Both are demo environments used for
learning over time. Sandbox research is opt-in. Keep simulated outcomes separate from operator action counts.

The follow-up PRs cover the research archive and SQL failure boundaries, browser polling and snapshot freshness,
capacity and expiry, release association for Android, and a two-sandbox workload check. Each has a declared base
and verification notes. The resumed audit added #42 for staged holds and #43 for fast-forward completion.
Both target #26. The packaged rollout rehearsal found a service path gap fixed in [#44](https://github.com/flyboy-byte/fencecraft/pull/44), also based on #26. The [integration audit](docs/audits/demo-integration-audit-2026-11-29.md) records the remaining
checkpoint, scheduling, deployment, and research questions.

Use the [rollout readiness checklist](docs/audits/hosted-rollout-readiness-2026-11-30.md) for the cutover.
For a wider release, verify restored-data migration, sustained 60× sandbox load while the live ranch is serving,
real client addresses behind the edge, native phone installs, and a scheduled private archive export and restore.
The demo operations runbook on the hosted branches lists each gate.

[#16](https://github.com/flyboy-byte/fencecraft/pull/16) is a separate local simulator tool.
[#15](https://github.com/flyboy-byte/fencecraft/pull/15) is a hardware assessment for later. Hardware is paused.
Positioning Fencecraft as a way to rehearse moves and integrating OpenCollar remain options for the owner to discuss.

`PLAN.md` holds project status. `SPEC.md` and `docs/decisions.md` record choices. Decision #82 in #19 covers
the expanded settings scope. The [VPS runbook](deploy/vps/README.md) describes the existing demo.
