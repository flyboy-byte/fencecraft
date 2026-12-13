# Decision rows moved out of the active list (2026-12-12)

Decisions audit, owner 2026-12-12: "We also don't want to enforce all these small things by decision number." Each row
below is verbatim as it stood in `docs/decisions.md` that day, with where it went. Numbers stay valid: a citation of one
of these in an older doc means this row.

| Row as it stood | Went to |
|---|---|
| 106 · Off fence / back on per animal (`FENCE_OFF`) · CHOSEN 2026-12-01 · trailer, barn, vet | built (`FENCE_OFF` per animal) |
| 140 · Archive used paddocks when removed from active planning; retain their history · CHOSEN 2026-12-12 · "Archive used paddocks and retain their history" | built (paddock archive, live 2026-12-12) |
| 141 · OpenPasture parity, first four: paddock import (KML/KMZ/GeoJSON), herd records (sold/died/culled/moved off, CSV import), chute day records (fit checks, grass heights), phone push alerts (web push, no account) · CHOSEN 2026-12-12 · "I want more parity with open pasture"; picked all four | built (parity first four, live 2026-12-12) |
| 65, 76, 91 · Sandbox per browser id, on its own fast clock; live ranch view-only · CHOSEN 2026-11-27/30 · built; why in history | built (sandboxes) |
| 122 · Simulated-ranch presets run continuous GPS · CHOSEN 2026-12-10 · 29 vs 11 crossings, same seed | built (sim presets) |
| 108 · Move-mode report rate stays a setting until mesh and battery tests · CHOSEN 2026-12-02 · "shouldn't fully pick permanently" | built (the rate is a setting); small |
| 121 · Store 10 + 5 µF KNSCHA film (15 µF) · CHOSEN 2026-12-10 · only rated parts in stock; fault case under 1 J | pulse room: `hardware/stimulus/STATE.md` "Decisions in force" |
| 129 · v1 prep in three stages (design; audits and math; ready to order?), any stage can send it back · CHOSEN 2026-12-10 · not recorded | pulse room: `hardware/stimulus/STATE.md` "v1 prep: three stages" |
| 132 · Lockout at the species energy ceiling, not the charge target; vmax and charge timeout per collar from bring-up · PROPOSED (Claude), applied 2026-12-11 on "act on assessment" · proportionality review | pulse room: `hardware/stimulus/STATE.md` "Decisions in force" (an agent proposal, not an owner choice) |
| 137 · T2 path: measure a fence energiser he already has (transformer and output waveform) as the reference, alongside v1; buy nothing for it · CHOSEN 2026-12-11 (question tool) · not recorded | PLAN.md "Next" and `hardware/stimulus/STATE.md` (a plan step) |
| 123, 124 · A cow outside a newly sent fence, or escaped and still within 5 m: the way-home sound, no pulse. Interim (#135) · approved 2026-12-10; reasons Claude's · "Fix notes, then merge" | folded into #135 (interim cue behaviour) |
| 110 · Three parts (FOSS, openpasture, business) in one public repo · LEANING 2026-12-07 · "how I would do it for now" | merged into #115 |
| 127, 128 · Top unit grows around v1 and T2: concept 1, 75 × 141 × 58 mm, two 18650 cells. Weights wait for real parts · CHOSEN 2026-12-10 · "plan the weights till I have ordered stuff" | merged into #138 (top unit) |
| 130 · A guided move shrinks again only once the herd runs the last step (2/3 share PROPOSED) · CHOSEN 2026-12-11 · "Wait for the herd" | merged into the guided-move row (107, 109) |
| 119 · No water hold in guided moves; the move screen warns when the new paddock has no water · LEANING 2026-12-09 · "cows will follow each other too" | merged into the guided-move row (107, 109) |
| 114 · PLAN.md is the one state file; questions go through the question tool · CHOSEN 2026-12-07 · "U keep dumping questions on me" | AGENTS.md "How to work" (a working rule) |
| 125 · Codex work arrives as one PR per task; Claude commits straight to `main` · CHOSEN 2026-12-10 · not recorded | AGENTS.md "How to work" |
| 126 · Demos and results are never staged · CHOSEN 2026-12-10 · not recorded | AGENTS.md "How to work" |
| 134 · Active docs hold current state only; history lives in `docs/history/` and git. Process cut to the rules in AGENTS.md · CHOSEN 2026-12-11 · "too expensive in context, maintenance and instructional complexity" | AGENTS.md "How to work" |
| (2026-12-04) · Reason first, test last; deploy, order or post outside only on the owner's word (replaces #98, #99's deploy-without-waiting) · CHOSEN 2026-12-04 · AGENTS.md rule, owner | AGENTS.md "How to work" |
