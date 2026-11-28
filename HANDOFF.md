# HANDOFF — open-pasture (replaced at each pause point, not appended)

Last updated 2026-11-28. **Direction (owner, #58): a full ranch sim with geofencing as a public demo on the VPS,
PWA + TWA, cows living there; no commitment to hardware.** Hardware path paused, not cancelled.

## Verify first
```sh
cd ~/projects/open-pasture
git status && git log --oneline -3   # clean, main = origin/main
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build && firmware/build/op_tests   # 40 tests
.venv/bin/python -m pytest -q        # 39 passed, ~6.5 min (needs docker)
```
Docs were reorganised into folders on 2026-11-27: **`docs/README.md` lists every doc** and says where new ones go.

## Done today
- **Cows fitted to real USDA steer collars** (`docs/sim/cow-fitting.md`): 6 of 9 on held-out steers (was ~4 and
  grazing all night). Fitted settings are now the defaults (`params.py`, marked `fit 2026-11-27`).
- Bug fixed: cow timers counted steps, not seconds (`Herd.due`); fast 5 s runs now match 1 s runs.
- Fence targets changed on outside evidence before tuning (`docs/sim/cow-model.md` §10): B2 "roughly flat", new B7
  (pulses per warning fall), new G1 (use of the strip by the virtual line vs a real fence: CPER steers 1.37×).
- Breeding states planned (#62, §4F); data leads for calving, heat, fenced cattle in
  `docs/audits/cow-audit-2026-11-27.md` and `docs/research/ref/virtual-fence-collars.md`.
- PRs #5-#13 merged (competitor collars; 8 scope docs; #63 sensor network, owner LEANING).

## Sim knobs (2026-11-27)
Ranch files (`sim/ranches/`, `opsim --ranch FILE`, stackable): 150 knobs across pasture, troughs, trees, grass, herd,
cow model, weather, GPS, radio, power, battery, solar, pulse board, collar settings, fence plan, faults.
`python -m opsim.ranchfile knobs`. Presets: demo, nm-dry-cows, cper-yearlings, big-rangeland, plus collar/radio/GPS
layers. The VPS sim runs `SIM_RANCH` (default demo.toml).

## Deploy — LIVE (2026-11-27)
- **https://ranch.flyboybyte.com is public** (owner OK 2026-11-27). Engine, sim (demo ranch, 30 collars) and agent on
  the VPS (ssh flyboybyte), nginx + Let's Encrypt (certbot timer renews). Logged in the box's ~/security/hardening-log.md.
- Owner password: `sudo grep OP_PASSWORD /etc/open-pasture/env` on the box.
- 2026-11-27 polish for ranchers: demo ranch now strip-grazes (fence front moves daily, plus ~3 random edits/week)
  so the herd meets the line; "What is this?" explainer (shown once on first visit); PR #14 (cow expansion plan) merged.
- A sim restart reboots every collar: ~10 min of "Check collar" (no GPS fix, no fence yet) until each one's next
  report. install.sh now restarts the sim only when sim/opsim, sim/ranches or firmware changed (FORCE_SIM=1 forces).
- **Live data pipeline:** `tools/vps-pull.sh` -> runs/vps/<stamp>/ + report (per day, per fence learning, B1/B2/B7
  after 5 full days). Sim writes true positions every 5 min (sim-track.csv). See sim/README.md.
- Radio loss is ~30-50 % in the first hour after a sim start (all collars boot and fetch the fence together), ~4 % after.
- PR #14 merged without the owner's review (Claude's slip); its Phase 0 (0.1 dry-cow drop, 0.2 score pairs C/D,
  0.3 explain B2 via items 1.1/1.2) is the proposed order for tuning.
- Feedback form live (demo bar "Feedback"; owner reads GET /api/feedback; included in tools/vps-pull.sh report).
- Firmware: a collar reports within a minute of leaving safe mode (test collar_reports_soon_after_leaving_safe, 40 tests).
  Live restart 2026-11-27: all 30 green after 2.5 min (was 10+).
- **Sandbox (#64, owner LEANING):** real-time demo stays; sandbox per visitor with speed and every knob. Scope:
  docs/scope/sandbox-scope.md. Owned by a browser id (#65). #66 CHOSEN: the next chapter, scoped fully, build later. Design (PROPOSED): schema per
  ranch, one sandbox runner, phases P1-P5 in the scope doc.
- **PLAN.md is the whole picture** (status, parity, expectations, open items, tracks); keep it current with HANDOFF.
- Visitor IP log kept 30 days (Claude's placeholder, OP_VISITOR_DAYS in /etc/open-pasture/env).
- Redeploy: `deploy/vps/push.sh`, then `ssh flyboybyte 'bash ~/open-pasture/deploy/vps/install.sh ranch.flyboybyte.com'`.
- Fence check on the fitted cows: 5 of 8, 0 violations, 100 % inside (cow-model.md §9).

## Next: question rounds, then more sandbox scoping (owner, 2026-11-27)
The owner asked for rounds of 5 questions to narrow direction and tidy the docs ("do it. then we'll prob keep scoping
the next big plan here with sandbox"). Process: ask 5 (options plus Claude's recommendation); read the intent back and
follow up only where it changes an edit; "idk" is logged as open; log decisions with the owner's words as Why, apply
across the repo, commit; next 5. Rounds: 1 direction · 2 product (sandbox, matching commercial apps, what to leave
out) · 3 docs and tech (merge or move to background, which Claude proposals to accept) · 4 leftovers. Superseded docs
move to `background/`, never deleted; no code behaviour changes during the rounds.
Done 2026-11-27: every doc read; stale facts, broken paths and UTC-dated entries fixed.
**Round 1 answered 2026-11-28** (#70-#73, #10): real collars to sell, demo as proving ground · rancher beats fun ·
all three month goals · cattle first · rename now (name pick pending). Whether the demo link has gone out: unanswered.
**Round 2 answered 2026-11-28** (#74-#78): best of each app from public pages (leaning) · walk-the-herd first · live
ranch view only once sandboxes exist · believable = fix doubling warnings plus on-screen oddities (leaning) · sandbox
and cows first; demo link not sent to anyone.
**Name:** waiting on an OK for Linecamp (#10); nothing renamed yet.
**Round 3 sent, awaiting answers (docs and tech):** 11 old docs to background · 12 trim overlapping state docs ·
13 accept built safety proposals #30-#35 · 14 mark paused hardware docs · 15 hide demo login (#69).
**Next scoping step after the rounds:** research public app screens (sandbox-scope §3b), design walk-the-herd.
Later-round material found in the read: no research yet on commercial apps' screens although #68 aims to match them;
22 PROPOSED rows, several already built into firmware (#30-#35); pulse ceiling docs vs code (R7); ROADMAP and SPEC
phases still describe the hardware order; three superseded background docs and the Phase 1 bench plan still in the
reading list; 0 rancher interviews logged (validation.md target 5+).

## Sandbox build plan (when the owner says build)
docs/scope/sandbox-scope.md §10 and §10a, one phase per session or two:
1. **P1 schema per ranch**: the engine resolves a ranch per request and sets `search_path`; the live ranch moves into
   schema `ranch_live` with no visible change. Every single-ranch spot is listed in scope §2a. The clock must carry
   speed and paused (§4.2). Done when every engine test passes against `ranch_live` and a redeploy leaves the live demo
   unchanged (check with tools/vps-pull.sh).
2. P2 registry + browser-id cookie (hash only) + create/reset/delete + per-IP limit.
3. P3 sandbox runner (start/sleep/wake/speed, in-process agent), 8 awake at 60x for an hour on the laptop.
4. P4 app: "Make your own ranch" at `/mine`, Ranch tab with the §3a tuning settings only (#68).
5. P5 limits, retention, VPS load test, docs (PLAN.md, engine.md).
Open questions keep their defaults (scope §11). Other tracks wait (PLAN.md §7).

## Open findings
- Radio loss 5.8 % with 100 collars (soak, docs/design/engine.md). GPS error near the line raises false escape alerts.
- Pulse target ~0.7 J (AGENTS.md) vs firmware cattle ceiling 450 mJ, unresolved (from PR #5).
- Repo audit R2, R4-R10: docs/audits/repo-audit-2026-11-27.md.
- Norway Nofence raw GPS (doi:10.18710/TUCMOJ) needs a browser download into `runs/data/nofence-no/` (the site
  refuses scripts).

## Running on the laptop
The laptop was rebooted 2026-11-27 evening. Not re-checked since: the local ranch (`tools/local-ranch.sh status`, :8800;
it was on the old cows) and Docker port publishing (was broken before the reboot; `--network host` worked).

## Facts a cold session would otherwise re-derive
- Fit tool: `python -m opsim.cattle.fit --try "<settings>" ...` (3 seeds × 7 days pooled, 5 s steps, ~10 min per 4
  tries). Real measures in `runs/data/cper/real_{trm,carm}.json`. Never tune on CARM.
- A 40-cow sim week at 1 s steps is ~13 min; at 5 s ~3 min.
- zsh doesn't split `$VAR` into words: use a function or array for commands in variables.
- Foreground `sleep` is blocked in Claude Code. `pkill -f` with a pattern from the same command line kills the shell.

## Do not re-raise
Lambs; collar mass; species over the air; Heltec as the owner's pick; enclosure/collar layout; regulations; the
collaborator; where the server runs; anything past Scale 3. Sim cows are trained and don't bolt or trot. Calves never
get collars.
