# HANDOFF — Fencecraft

Written 2026-12-02. Direction: [ROADMAP.md](ROADMAP.md); current phase and next steps: [PLAN.md](PLAN.md).

## Current work
Owner asked Codex to keep building toward the whole ranch engine that runs the collars, preserving the intent of
features found faulty in the audit. This batch repairs guided moves and physical battery persistence, and adds the
physical cell's totals to the sandbox collar inspector. Committed straight to `main`, no PRs. **Deployed 2026-12-02
as `6934f08`**, all four services active; health OK, base online with zero backlog, collar reports received after restart.
Live battery checkpoint checked: `(30, 5)` float64, all finite. New phone UI files served (cache `pasture-61`). Source rollback copy: `~/open-pasture-b1dde70-pre-continuity` on the VPS.

- Guided cuts never discard a disconnected component. The encoded polygon must contain every participating cow's
  last fix; predicted paths are checked against ground being removed. The existing trend margin stays in force,
  without an extra polygon-margin requirement in a different direction. Final completion waits for collar reports.
- Battery state is a physical part separate from firmware flash: float64 charge, energy counters and their charge
  reference survive worker resume. CPU resets preserve cells. Old checkpoints still load but start at `soc0` once
  because old energy history was never recorded. The sandbox card now shows used/solar mAh and fault leak mA.
- Existing cow destinations, firmware cue/pulse safeguards, protocol and model parameters are unchanged.

## Validation
- Full database-backed candidate suite: **223 passed, 8 skipped**. Read its summary; final changes then checked with
  **31 engine/geometry tests** and **26 native/sandbox/move tests**, plus **41 firmware tests**. Browser checks used
  synthetic fixtures at 390 px: waiting for the last collar, finished state and physical battery card, no JS errors
  or horizontal overflow. These are UI-component checks, not a new live sandbox trial.
- First two long move attempts failed the existing no-loose-cow gate; they were not deployed. Their results and
  rationale remain in [guided-move.md](sim/docs/guided-move.md), with ignored artifacts in
  `runs/engine-continuity-2026-12-01/`. Third attempt **passed** the same seeds/settings and unchanged gate: no loose cows/escapes/violations, pulses
  34/31/30 versus v4 ceilings 39/40/52; all collars confirmed at 13.33/13.67/6.33 h.
- Tests used an isolated temporary PostgreSQL/PostGIS cluster on the VPS, **not the live database**, no Docker.
  It and its scratch were stopped and removed after saving synthetic artifacts locally. For a future native test
  cluster: use UTF-8 and the SSH user's actual role (`ubuntu`). SSH forwarding is prohibited; run tests there.
- Deploy used `ship.sh`; DB backup stays on the VPS: `pre-20261202T133631Z.dump`. Existing checkpoints loaded;
  the new checkpoint format is being written. Physical cell totals were checked in the phone UI using a synthetic fixture.

## Remaining / trip-wires
- This is physical battery continuity, **not exact native replay**: firmware/radio RAM and pulse-capacitor charge
  still restart; general checkpoint/database crash-clock reconciliation remains open. Firmware GPS/sleep policy is
  still Phase 2. Do not claim a hardware-tested collar or measured business numbers.
- Keep the engine direction (#102), cows choosing their own movement (#97), and software first (#104). Do not
  turn audit fixes into removing guided moves or faults, or restart independent cow-model expansion.
- Deploying restarts sandbox collars. Earlier `test_fence_delivery_pipeline` can flake under heavy CPU.
- VPS backups can hold visitor IPs: never copy off; delete old `pre-*` dumps by 2026-12-31.
