# Stale remote branches (Claude, 2026-12-13)

For the Claude session that implements this. Pinned at main `6334674`. Proposal: delete every remote branch except `main`. **Merging this PR is the owner's go-ahead**;
Then follow "Steps" at the bottom. GitHub can restore any deleted branch from its closed PR page.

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

## Branches (name, tip at audit time)
- `bench-t6-t7-run-stop` ad55734
- `claude/escaped-band-warning-2` 155b22f
- `claude/guide-cow-outside-new-fence-1` cb0fb0f
- `claude/project-thread-4df6zm` bf3da13
- `claude/project-thread-94xr83` 5be549d
- `codex/android-gnss-day-log` d2efca7
- `codex/archive-used-paddocks` 9166f33
- `codex/archived-paddock-map` 6a5a665
- `codex/backhaul-recovery-evidence` e4e6a66
- `codex/base-field-clock` 770d31e
- `codex/base-upload-recovery` e8faafa
- `codex/field-prep-polish` 7597949
- `codex/final-claude-handoff` e9d4a65
- `codex/first-lot-business-evidence` 2b90989
- `codex/grazing-csv-text` a01f065
- `codex/grazing-replacement-chains` ba8bc80
- `codex/herd-monitoring-and-move-checks` 6a9c638
- `codex/hold-low-battery-on-unknown` b29542a
- `codex/intent-readiness-implementation-audit` 7c7827b
- `codex/local-herd-search` a9aab1f
- `codex/multi-site-radio-architecture` bd04918
- `codex/off-fence-durable-confirmation` 0315fd6
- `codex/openpasture-parity-refresh` a8b5d65
- `codex/paddock-move-geometry-audit` ef23c42
- `codex/pcb-bench-observability` 57c7894
- `codex/pcb-first-order-premortem` d690754
- `codex/pcb-release-delta` acc0231
- `codex/pcb-v1-followup-assessment` 8c842dc
- `codex/pcb-v1-order-assessment` ea3ff5c
- `codex/phone-herd-move-workflow` e12abb9
- `codex/physical-collar-design-gaps` e95b52c
- `codex/pulse-budget-audit` e08c411
- `codex/ranch-mast-installation` b9bc03f
- `codex/rancher-and-openpasture-readiness` f26f57e
- `codex/real-cattle-move-validation` 6e2b008
- `codex/remote-base-solar-recovery` e0fb798
- `codex/replaced-collar-retirement` 0f6b9fc
- `codex/report-load-failure` b046043
- `codex/rev-b-firmware-contract` ab7d10f
- `codex/rev-b-order-cost` 5d1a026
- `codex/rev-b-order-readiness` 1f54c4e
- `codex/serialize-group-replacement` 68b6f3f
- `codex/shared-cellular-backhaul` 8465d9c
- `codex/training-replacement-evidence` 19ff5d3
- `codex/trust-ranch-study-recovery` faa8cee
- `codex/unique-backup-snapshots` 26291ab
- `codex/v1-enclosure-closure-evidence` 6dd8dc7
- `codex/v1-enclosure-fit-allowances` 59bf28e
- `codex/worn-collar-rf-installation` 4299e8b

## Steps (after merge)
1. `git fetch --prune origin` and `gh api 'repos/flyboy-byte/fencecraft/pulls?state=open'`: if any open PR uses a branch below, skip that branch.
2. For each branch below, check its tip still matches the SHA listed. If one moved, someone pushed after this audit: skip it and tell the owner.
3. Delete the rest, plus this PR's own branch:
```sh
# list from this file; remove any skipped branch from it first
branches=$(sed -n 's/^- `\([^`]*\)` [0-9a-f]*$/\1/p' docs/audits/claude-stale-branches-2026-12-13.md)
git push origin --delete $branches claude/project-thread-zsrmlh
```
4. Report to the owner what was deleted and anything skipped.
