# Fencecraft review handoff

Snapshot 2026-11-29. The open [PR review guide](docs/audits/codex-pr-review.md) records the branch order,
test recipes, and remaining rollout gates. The hosted stack starts at
[#17](https://github.com/flyboy-byte/fencecraft/pull/17) and ends at
[#26](https://github.com/flyboy-byte/fencecraft/pull/26). Review the individual diffs against their declared bases.
Try the combined app at the head of #26. This review work did not change the VPS.

The regular ranch should feel like operating a real cattle herd. The sandbox uses the same map, herd, fence,
and alert workflows, adds all 150 simulation settings behind Advanced, and is owned by one browser.
Both are demo environments and can produce evidence over time. Treat simulated outcomes and operator actions
as distinct datasets. Sandbox research is opt-in. Longitudinal copies use the owner export and need a private
archive retention policy.

[#23](https://github.com/flyboy-byte/fencecraft/pull/23) adds worker capacity limits.
[#24](https://github.com/flyboy-byte/fencecraft/pull/24) adds the research collector.
[#25](https://github.com/flyboy-byte/fencecraft/pull/25) covers public request budgets, the PWA shell, and TWA scope.
[#26](https://github.com/flyboy-byte/fencecraft/pull/26) adds a resumable archive and safe cursor ordering.
The combined branch has the demo operations runbook in `docs/scope/demo-operations.md`. Check restored-data
migration, simultaneous live ingest and sandbox load, trusted proxy client addresses, install and reconnect on phones,
and a research export and restore before a wider launch.

[#16](https://github.com/flyboy-byte/fencecraft/pull/16) is a separate local simulator tool.
[#15](https://github.com/flyboy-byte/fencecraft/pull/15) is a hardware assessment for later. Hardware is paused.
Positioning Fencecraft as a way to rehearse moves and integrating OpenCollar remain options for the owner to discuss.

`PLAN.md` holds project status. `SPEC.md` and `docs/decisions.md` record choices. Decision #82 in #19 covers
the expanded settings scope. The [VPS runbook](deploy/vps/README.md) describes the existing demo.
