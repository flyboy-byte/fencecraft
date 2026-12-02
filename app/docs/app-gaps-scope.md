# Closing the app gaps (scope, 2026-11-30)

Status: **scope; PROPOSED (Claude)**. The owner asked to scope "what we do to get there" and make a plan (2026-11-30),
after [commercial-app-screens](../../docs/research/commercial-app-screens.md) §6. Order and "next" live only in
[ROADMAP.md](../../ROADMAP.md) (then PLAN §3). Walking the herd has its own scope: [herd-move-scope](herd-move-scope.md). Sizes are
relative (S, M, L), not measured. Checked against the code at `33fd433`.

## 0. Groundwork before any of it
Built, tested and deployed 2026-11-30 ([the old PLAN](../../docs/history/plan-to-2026-12-01.md) §7 step 3).

| Item | Why | Work | Done when |
|---|---|---|---|
| Existing sandboxes pick up database changes (S) | `schema.sql` is applied to a sandbox only when it is created. The first new table or column would break every older sandbox. The live ranch is fine | Apply `schema.sql` to each sandbox at engine start (every statement already repeats safely), or on first use; add new table names to `RANCH_TABLES` in `db.py` and to `rollback-live.sql` | a test upgrades an old sandbox; rollback rehearsal passes |
| Engine restart leaves the sim running (S) | `Requires=` in `open-pasture-sim.service`: every deploy reboots the demo's collars for 1-3 min. This plan has many deploys | `Wants=`/`After=`, check the agent buffers while the engine is down | a deploy leaves the sim's uptime unchanged |

## 1. Paddock facts: area and fence length (S)
Built and deployed 2026-11-30; as built in [engine.md](../../server/docs/engine.md). Choices made while building (decision #88):
length is the outer line only; feet under half a mile, miles above.

- Editor and fence card show **acres** and fence length, live while corners move; the move preview shows both paddocks.
- Compute in `fences.check` (the collar's own metre frame, keep-outs subtracted) and return it with validation and in
  `fence_json`; no schema change.
- Done when: a known rectangle reads right to 1 %; phone test sees the number change while drawing.

## 2. Water, gates and other marks (S-M)
Built and deployed 2026-11-30. Choices made while building (decision #88): the water warning appears only once water is
marked on that ranch; water inside a keep-out counts as outside; marks can't be moved or renamed.

- Put a mark on the map: water, gate, other; name it; delete it. View only on the live ranch except the owner.
- New table `mark` (id, kind, name, lat, lon) per ranch (needs §0); `GET/POST/DELETE /api/marks`; a map layer with our
  own icons. Sandbox presets seed marks where the sim's troughs are, the demo likewise.
- The editor and the move preview warn **"no water inside this fence"**. A warning, never a block.
- Done when: a mark survives reload; a fence without water warns; the sandbox shows its troughs.

## 3. Who has learned the fence (M)
- Per cow: warnings and pulses over the last 1, 3 and 7 days, warnings answered **without** a pulse, days since the
  last pulse. A Herd filter "still learning".
- All from `report.warnings` and `event`; no radio or firmware change.
- The rule for the label is a proposal to test against the sim before showing it: *learned* = at least 20 warnings seen
  and none of the last 20 ended in a pulse (Nofence's published count is 20). Our reports give counts per interval, not
  each warning's outcome, so "the last 20" is approximate; say so in the app.
- Done when: the numbers match the sim's own per-cow record on a week's run.

## 4. Choose alerts, and "hasn't moved" (S-M)
- The owner picks which alert types push to the phone (all stay listed in the app). Stored in `meta`, edited under
  More; welfare alerts (escape, many pulses, base offline) can't be switched off, only listed (PROPOSED).
- New alert: an animal reported within a few metres for many hours while others move. Threshold tuned on sim data so a
  resting night doesn't fire it.
- Done when: a switched-off type is listed and not pushed; a stopped sim cow raises the alert within the window and a
  normal week raises none.

## 5. Last data on the phone (S-M)
- Keep the last herd state, fence and marks on the device; with no connection show them **labelled with their age**,
  editing disabled. Cleared on log out.
- App only (`sw.js`, `app.js`). Map photos stay online-only for now.
- Done when: a phone test goes offline, reloads and sees cows with "as of" text.

## 6. Groups with their own fence (L)
- Builds on per-collar fences ([herd-move-scope](herd-move-scope.md) step 5). Radio: fences are already sent collar by
  collar, so a second fence adds no per-collar traffic. Firmware: no change found (a collar only knows its own fence).
- Work: a `herd_group` table and membership; fence tab picks a group; map draws each group's fence in its colour; state,
  delivery, alerts, playback, herd moves and the sim owner stop assuming one fence.
- Open: may two groups' fences overlap (default: yes, with a warning); what a new collar joins (default: first group).
- Done when: two sandbox groups hold two paddocks for a sim week with no safety violation and no cross-group delivery.

## Not planned
Pasture feed planning (needs measurements), tasks, 3D terrain, finding a cow by distance from the phone (cheap later),
a vendor-style moving fence ([herd-move-scope](herd-move-scope.md) §2).
