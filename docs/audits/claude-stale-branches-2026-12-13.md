# Stale remote branches (Claude, 2026-12-13)

Pinned at main `6334674`. Proposal: delete every remote branch except `main`. **Merging this PR is the owner's go-ahead**;
Claude then runs the command at the bottom. GitHub can restore any deleted branch from its closed PR page.

## Finding
NOTE. 49 remote branches besides `main`; every one's work is on `main`, and no PR is open.
- **RAN** `git merge-base origin/main <branch>`: 40 have no common history with `main` (main was rewritten).
- **RAN** `gh api repos/flyboy-byte/fencecraft/pulls?state=closed`: 44 branch tips are exactly the head of a merged PR.
- **READ** the other 5, by content on `main`:

| Branch | PR | Where its work is on main |
|---|---|---|
| `claude/escaped-band-warning-2` | #87 unmerged (same work merged as #84) | `firmware/common/tests/test_cue.cpp`: `cue_escaped_cow_back_in_the_zone_is_warned_if_she_heads_out_again` |
| `claude/guide-cow-outside-new-fence-1` | #83, #86 unmerged | same file: `cue_fence_moved_onto_animal_guides_by_sound_only`, `cue_leaving_safe_outside_is_never_guided` |
| `codex/android-gnss-day-log` | #110 unmerged | `app/android/`: every file on the branch is on main |
| `codex/archive-used-paddocks` | #136 merged + 1 later commit | that commit is main `9b3bb8d` |
| `claude/project-thread-4df6zm` | #93 merged + 1 later commit | its line is in `hardware/stimulus/audit/FINDINGS-B-round1-claude-2026-12-10.md` |

Not carried forward: `codex/final-claude-handoff` (#70, unmerged), a 2026-12-04 handoff note that `PLAN.md` replaced.

## Branches
- `bench-t6-t7-run-stop`
- `claude/escaped-band-warning-2`
- `claude/guide-cow-outside-new-fence-1`
- `claude/project-thread-4df6zm`
- `claude/project-thread-94xr83`
- `codex/android-gnss-day-log`
- `codex/archive-used-paddocks`
- `codex/archived-paddock-map`
- `codex/backhaul-recovery-evidence`
- `codex/base-field-clock`
- `codex/base-upload-recovery`
- `codex/field-prep-polish`
- `codex/final-claude-handoff`
- `codex/first-lot-business-evidence`
- `codex/grazing-csv-text`
- `codex/grazing-replacement-chains`
- `codex/herd-monitoring-and-move-checks`
- `codex/hold-low-battery-on-unknown`
- `codex/intent-readiness-implementation-audit`
- `codex/local-herd-search`
- `codex/multi-site-radio-architecture`
- `codex/off-fence-durable-confirmation`
- `codex/openpasture-parity-refresh`
- `codex/paddock-move-geometry-audit`
- `codex/pcb-bench-observability`
- `codex/pcb-first-order-premortem`
- `codex/pcb-release-delta`
- `codex/pcb-v1-followup-assessment`
- `codex/pcb-v1-order-assessment`
- `codex/phone-herd-move-workflow`
- `codex/physical-collar-design-gaps`
- `codex/pulse-budget-audit`
- `codex/ranch-mast-installation`
- `codex/rancher-and-openpasture-readiness`
- `codex/real-cattle-move-validation`
- `codex/remote-base-solar-recovery`
- `codex/replaced-collar-retirement`
- `codex/report-load-failure`
- `codex/rev-b-firmware-contract`
- `codex/rev-b-order-cost`
- `codex/rev-b-order-readiness`
- `codex/serialize-group-replacement`
- `codex/shared-cellular-backhaul`
- `codex/training-replacement-evidence`
- `codex/trust-ranch-study-recovery`
- `codex/unique-backup-snapshots`
- `codex/v1-enclosure-closure-evidence`
- `codex/v1-enclosure-fit-allowances`
- `codex/worn-collar-rf-installation`

## Command (after merge)
```sh
git push origin --delete $(git branch -r | grep -v -e 'origin/main' -e 'origin/HEAD' -e "origin/$(git branch --show-current)" | sed 's#origin/##')
```
