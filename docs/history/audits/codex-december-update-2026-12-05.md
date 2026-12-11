# Codex audit of the December 5 Fencecraft update

Reviewed `main` at `ee772a25c419559bc6bd45e577f1d2b1e313bb23`, against the previous audit at `2afe9e2`. The batch is 39 commits and 62 changed files. The prior session records a deployed `48d1647` and 340 passing checks with zero skips. The two commits differ only in HANDOFF and PLAN. No separate live verification was performed. [Previous audit](codex-intent-readiness-parity-2026-12-04.md) · [Current handoff](../../HANDOFF.md)

This is the audit snapshot. The accompanying fix branch is based on the later `aa2d36c`, which already limits
unwatched simulation to three days. See [PLAN §3](../../PLAN.md#3-now-audits-and-ui-plan-redone-2026-12-04-owner)
for implementation updates, including the scope of the peer replay and the migration for older default lengths.

## Overall assessment

The batch made the product more usable. The ranch's phone workflow and PostGIS walk, a single UI system, editable sandboxes, and real work on restart and provenance are significant progress. The previous manager HTTP routing bug, the process-wide bank overwrite, and the short paused fast-forward bug have specific fixes. Latest PLAN is a better guide to status than older rows retained in the handoff. The next audit priority is where displayed state and CLI success can be ahead of evidence. [PLAN](../../PLAN.md#3-now-audits-and-ui-plan-redone-2026-12-04-owner) · [Design system](../../app/docs/design.md)

### P1 · Training advertises a sound-only phase before collars confirm the setting

**Local state-path probe and source review.** Starting training records the clock and queues a normal ranch config immediately, with no evidence from any collar. The card says “sound only” and the engine can advance based solely on elapsed time, even if the base was disconnected for the entire settle window. That is a discrepancy between requested config and effective state. The test checks the config row and injected report/event counts. It gives no evidence of per-collar delivery or application. Separate training, move and manual config writers also need a clearly defined owner for overlapping settings. [Training start and phase](../../server/engine/training.py#L50) · [UI promise](../../app/web/views.js#L105) · [Training tests](../../tests/test_training.py)

**Proposal and check.** Put training in a pending state until the eligible cohort has evidence of the effective setting. Show the late collar and keep the phase clock pending during a base outage. Clarify the behavior for temporary move settings, a manual override, cancellation, and a collar joining after the start. Test it through the normal config path and verify an outage longer than the nominal phase cannot consume the settle window.

### P1 · A Python simulator change still reuses the old trial result

**Reproduced with a local worker and two mocked revisions.** The new job key hashes settings, directly named inputs and library bytes, which fixes the original same-path edit case. Python revision is still recorded after lookup and changes generate a warning. With identical settings and binary, a result created under `first_rev` was kept under `changed_python`. A study can therefore combine Python behaviors after a cow-model, report-metric or engine change. The current D1 done-when specifically includes simulator revision. The ranch-year worker also writes raw artifacts to `<out>/<season>` or `<out>/<season>-faults`, so a different job key for the same season can still share an artifact path. [Job key and resume](../../tools/trial_jobs.py#L65) · [Season path](../../tools/ranch_year.py#L54) · [PLAN D1](../../PLAN.md#d-study-tools-results-that-cant-lie-audit-68-code-fixes-only-no-long-runs)

**Proposal and check.** Keep old results discoverable. Require a matching Python revision or explicitly verified implementation identity for decision-grade reuse, including a meaningful dirty-tree digest when needed. Store raw outputs under the same job identity. Check a Python-only change, a same-path edit and exact-input resume.

### P1 · Ranch-year collection can finish with safety violations and exit successfully

**Reproduced through the CLI with a synthetic season result.** One requested winter returned nine invariant violations. The printed artifact exists, JSON says `complete`, and the CLI exits 0. The simulator's code 2 is deliberately accepted to preserve the data, which is useful. The CLI only checks collection completeness. The annual aggregate also excludes fault runs, so callers must inspect those rows separately. [Worker exit handling](../../tools/ranch_year.py#L70) · [Evidence state](../../tools/ranch_year.py#L131) · [CLI exit](../../tools/ranch_year.py#L295)

**Proposal and check.** Represent collection status and the decision verdict separately, in both the report and machine-readable result. When running a gate, fail on invariant violations in either the clean or requested fault scenarios while preserving outputs. Test a clean season, a completed unsafe season, a fault-only violation, and incomplete evidence.

### P2 · Ranch-year base sizing still uses default radio assumptions for a configured ranch

**Reproduced with a temporary TOML.** The trial parsed a 45-minute regular report interval, SF12 and 125 kHz in its ranch settings. The bases line still calculated 96 collars per base and four capacity-limited bases for 300 collars, using the helper defaults. The revised report correctly resolves layered herd counts and labels reach sites and capacity separately. The report's ranch-year call still only passes geometry and herd size. [Base summary call](../../tools/ranch_year.py#L249) · [Model parameters](../../tools/bases_needed.py#L199)

**Proposal and check.** Use the same resolved configuration for the report and the trial, or explicitly label the estimate as a fixed baseline. Include the rate and radio assumptions in the report. Verify that a substantial change to reporting cadence, bandwidth or link model changes the applicable estimate.

### P2 · The manager can lose the first valid journal entry after a torn write

**Reproduced with a temporary log.** The journal reader skips malformed lines, but the writer appends to the file as-is. A partial final line with no newline absorbs the next valid entry. On the next restart, the joined line is skipped and the valid entry is lost. The `--log` default is also shared across ranch targets even though HTTP now has an explicit target. Pending intents and takeover state could follow the wrong run if the same file is reused. [Read and append](../../sim/opsim/manager.py#L175) · [CLI log default](../../sim/opsim/manager.py#L289)

**Proposal and check.** Recover an incomplete tail before appending and bind the journal to a ranch/run identity. Exercise a torn write, one successful append after restart, a second restart, and an attempt to load the file for a different ranch.

### P2 · The year-long sandbox cap changes background cost and leaves old deadlines in place

**Source-confirmed.** `sandbox_end` is persisted at session creation and reused, so an already-running ranch with a stored Day 60 deadline still ends at Day 60. The new default affects new/reset ranches. A sandbox can keep simulating in a free slot while unwatched. The 365/60 change allows roughly 6.1 times as many simulated days per unobserved default run. This is a workload multiplier, with actual disk and DB impact to measure. [Saved end time](../../server/engine/sandbox_runner.py#L130) · [Unwatched speed and admission](../../server/engine/sandbox_runner.py#L236) · [Recorded disk observation](../../HANDOFF.md#L10)

**Proposal and check.** Decide whether active old defaults should migrate while preserving explicitly shortened scenarios. Measure disk growth per simulated day and cap unwatched work before larger public traffic. Check that returning to an idle sandbox resumes it, the last snapshot survives, and shared ranch ingest stays responsive.

## Product and integration

The next usability check should be a rancher finishing a move while a collar is silent, followed by the training delivery case. The batch's phone tests are encouraging. Usability, field performance and a sustained VPS soak are separate milestones. Keep a scoped move outcome and its source tagged in exported learning data rather than treating usage counts as operator success.

OpenPasture F1 now has a licensed geometry fixture that exercises sandbox validation and persistence. That is concrete progress. The browser import, calibrated interpretation of OpenCollar's timed sounds, the two-core replay and full app transport remain separate work. The one-bank guard is a sensible limit for now. Run each replay in its own process, keep the start and scoring windows the same, and preserve raw adapter observations. [Fixture test](../../tests/test_openpasture_paddock.py) · [Device boundary](../../sim/opsim/devices.py)

## Checks

Verified the remote head and compared against the last audit and recorded deployed SHA. Both current trial job tests passed. Short local probes reproduced training clock behavior, Python-only reuse, the ranch-year success status, the settings mismatch in base sizing, and the torn journal tail. The sandbox duration finding was source-reviewed. No full suite, live mutations, or deployment were performed.
