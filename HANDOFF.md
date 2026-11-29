# Fencecraft review handoff

Snapshot taken 2026-11-29. GitHub was renamed to [flyboy-byte/fencecraft](https://github.com/flyboy-byte/fencecraft).
`main` was at `8beecff`. The sandbox work is open for review. The live VPS was not changed in this session.

**Start with the [open PR review guide](docs/audits/codex-pr-review.md).** It records the branch order, owner intent,
test recipes, and questions to settle before accepting the changes. The hosted sandbox spans
[#17](https://github.com/flyboy-byte/fencecraft/pull/17) → [#18](https://github.com/flyboy-byte/fencecraft/pull/18) →
[#19](https://github.com/flyboy-byte/fencecraft/pull/19) → [#20](https://github.com/flyboy-byte/fencecraft/pull/20) →
[#22](https://github.com/flyboy-byte/fencecraft/pull/22).
Review each PR against its declared base. Try the combined app at the head of #22.

[#16](https://github.com/flyboy-byte/fencecraft/pull/16) is a separate local simulator tool.
[#15](https://github.com/flyboy-byte/fencecraft/pull/15) is a hardware assessment for later.
Both can be reviewed independently of the hosted stack.

The owner wants the regular ranch app to feel like operating a real cattle herd. The sandbox uses that same app
and adds the simulator controls, including all 150 settings behind Advanced. Access is per browser today. Hardware
is paused. The suggestions about positioning Fencecraft as a way to rehearse moves and integrating OpenCollar
are options for the owner to discuss.

`PLAN.md` is the project's planning source. `SPEC.md` and `docs/decisions.md` record what was chosen.
Decision #82 updates the earlier limited-settings scope and is carried by PR #19. The [VPS runbook](deploy/vps/README.md)
documents the existing demo separately from this review stack.
