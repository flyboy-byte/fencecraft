**Verdict — Claude can start with the Wio and T096 pairing work without waiting for the rest of the backlog, but a clean host rehearsal does not qualify either board for use.**

# Claude handoff | Final software prep before the first board build

December 20, 2026 · Codex · PROPOSED · [Fencecraft main at 297b5f1](https://github.com/flyboy-byte/fencecraft/commit/297b5f1187c0659ef9a1afab0fb6b231fd1bbfa0)

**Start here, Claude.** Logan wants the software ready when he can assemble the hardware. This PR hands off the investigation, the patch order and the remaining proof. Merging it adds one document. No implementation branch is included. Read the current AGENTS.md, PLAN.md, docs/decisions.md, SPEC.md §7 and the room READMEs. Those remain authoritative. Check the current PR heads before editing.

**First deliverable** — review #158 and #160 together in a clean worktree, make identity handling safe across boot and interrupted pairing, and produce separate, identifiable Wio collar and T096 USB base builds. If the toolchain blocks a build, finish the host cases and record exactly what is missing. Next, prove one phone edit survives a missing collar and a restart. Keep remote deployment and pulse-board work separate.

## Coverage and intent

| Evidence | What it establishes |
|---|---|
| RAN | Integrated the eight core heads alone and separately rehearsed all non-draft heads in the manifest. Both are disposable merges. Host firmware, base-agent and web helper results below. |
| READ | Board initialization, provisioning, build profiles, engine ingest, move completion, phone checks and branch ancestry. |
| UNCHECKED | Zephyr and ESP-IDF cross-builds on this tree, PostgreSQL/PostGIS, browser end-to-end, physical serial, RF, GNSS, power, LTE and containment. |
| INFERRED | A cold-start pairing fault and mixed-time evidence could mislead an operator. Reproduce the failure conditions before changing behavior. |

## How the work fits together

The starting point was the ranch data in PLAN.md at 297b5f1. In two simulated guided moves, some cattle had left the destination by the time all collars were running the fence. #159 asks for inside reports after the final send. #167 describes interruptions. #175 lets the operator check a named set of collars and #178 exercises a real editor change in simulation. The next question is whether the position itself came from the new fence. Keep the original trace replay open until someone runs it.

The pairing path grew alongside that work. #158 improves the first GPS measurement. #160 writes and reads back identity, after which the base changes to binary mode. #163 and #168 cover the separate embedded backhaul path. A flash readback, a successful upload, a fence switch and a fresh position each answer a different question.

## Stack and merge instructions

**Actual branch ancestry**, verified from GitHub base refs and git history at the recorded heads. These three are the only parent PR heads present in another open head.

| Parent into main | Child into parent | Child contribution to retain |
|---|---|---|
| #175 | #178 → codex/collar-check | Editor-to-five-collars proof in tests/test_collar_check.py |
| #176 | #177 → codex/fence-preview-units | Draft impact after the map-scale fix |
| #162 | #174 → codex/grazing-drafts | Shortest rest in rotation review |

**Review together, merge separately.** #158 and #160 share collar main. #163 and #168 share EngineSync and its tests. #159 and #167 share moves.py and test_herd_move.py. Each targets main independently. #175 also shares views.js with #164, #171 and #172. #159, #162 and #179 edit separate PLAN.md passages. Keep the newer state when reconciling. The rehearsal order exists for reproducibility, not as a required merge queue.

1. Start with `git status -sb`, `git fetch origin` and `gh pr list --state all --limit 60 --json number,state,isDraft,baseRefName,headRefName,headRefOid`. Check merged commits as well as open PRs. Preserve other worktrees. Use the manifest at the end for drift checks. Never push the rehearsal tree.
2. For each stack save parent and child SHAs before integrating. Inspect `git diff <old-parent>...<old-child>`. Land the reviewed parent first when authorized. Check whether GitHub changed the child base. If the original parent is an ancestor of current main, retarget the child to main and review its diff again.
3. If the parent was squashed or rebased, make a disposable branch at the old child. Use `git rebase --onto origin/main <old-parent>` there to replay only the child commits. Compare with `git range-diff <old-parent>..<old-child> origin/main..HEAD`. If ancestry has changed, inspect rather than blindly replay. Never force-update someone else's branch. Keep the repo's fast-forward workflow.
4. For independent PRs compare the entire change with current main. Recheck the touched tests after each interacting pair. If the combined result fails, isolate the smallest pair and preserve the failing case. Leave unrelated work out. Do not automatically merge, close, deploy or release from this report.

| Group | PRs | Next review |
|---|---|---|
| Board pair | 158, 160 | Boot, GPS and readback together. Build both targets. |
| Backhaul | 163, 168, 161 | Diagnose the single base before station routing. |
| Move evidence | 159, 167 | Test delayed activation and partial delivery against a real database. |
| Five collars | 175 → 178 | Parent first. Add a negative case to the five-collar phone proof. |
| Geometry | 176 → 177 | Verify known map distances before evaluating which animals fall outside. |
| Ranch workflow | 173, 164, 171, 172, 162 → 174 | Keep the offline list read-only when stale. Hold rotation work until delivery evidence is clear. |
| Economics and hardware | 165, 166, 169, 170, 179 | Preserve estimates vs measurements. No orders or supplier outreach. |
| Separate draft | 180 | Copyleft proposal only. No license change, design contribution or outreach authorized here. |


## Findings and implementation order

## What “ready for the board” means

Logan wants to unpack a Wio Tracker L1 and Heltec T096, know which image belongs to each, measure GPS before provisioning, pair without guessing, see a real report, draw a fence, and know what survived an unplug. Build on Zephyr and the existing local control loop. The pulse PCB is a peripheral to the Wio. It does not get a separate Linux image. The first usable pair is the Wio collar and T096 USB radio on a Linux computer running the Python agent and an isolated local engine. That removes cellular, a Pi purchase and new gateway hardware from the first test.

Decision #144 selects the LILYGO H707 T-SIM7670G S3 for an LTE bench after a pasture band check. The final remote host is open. The older wording in firmware/base_esp32/README.md is stale. #135 leaves cue behavior open. Keep the collar autonomous, no radio-triggered pulses, no new dose or behavior choices. For these trials leave the separate pulse hardware disconnected and its build flag off. Route physical bring-up to hardware/stimulus/STATE.md and its existing review process. No livestock trials.

## Work in this order

### F1 · RISK · READ — Distinguish a blank board from a failed identity read

Read [#158](https://github.com/flyboy-byte/fencecraft/pull/158) and [#160](https://github.com/flyboy-byte/fencecraft/pull/160) together. Both edit the collar. #158 timestamps driver receipt and keeps the first good fix across delayed reads. #160 adds USB identity and readback. Neither establishes a real operating link. Use a clean branch or worktree if these are still unmerged. Compare patches before integrating. A clean textual merge does not mean a physical board will boot.

1. In firmware/collar/src/main.cpp the console starts separately. The merged prototype prints busy or ready for identify, yet the provision handler does not enforce that state. In both that main and firmware/base_l1/src/main.cpp a failed identity read or bad magic goes down the blank-device path. BoardHal::nv_load in firmware/collar/src/board_hal.cpp reduces multiple cases to bool and accepts a return length at least as large as requested. Confirm the pinned Zephyr NVS return semantics. Add an identity-specific load result distinguishing genuinely absent, valid, corrupt/unsupported and unavailable. Avoid changing unrelated storage callers. Preserve existing valid layouts and counters. Never infer an empty device from an I/O error.
2. Enforce eligible state on the device as well as tools/bench_pair.py. Reject provisioning while starting, already provisioned, faulted or committing even if called via raw console. Apply role-specific required hardware checks, valid IDs and network checks consistently with the tool. Use a synchronized state transition or single owner, not a volatile flag for mutual exclusion. Keep recovery explicit. Do not add auto-erase. Check whether a documented service workflow depends on rewriting an identity before changing it. Keep diagnostics accessible without printing keys.
3. Test a cold blank board, short/oversize record, bad magic, read error, already valid identity, wrong target, required part failure, duplicate command and interruption after save before reply. Assert zero writes on refusals. After a lost reply a reboot must recover any valid identity. Preserve the existing attempt-only outcome as unknown. Test against the host tool and a small portable decision function, then cross-build both targets. Inspect tests/test_bench_pair.py and firmware/common/tests/test_fix_window.cpp.
4. Add a read-only build/bench summary. Reuse fc1 identify unchanged for compatibility. If new fields are needed use a separate versioned command. Report build ID, target, role, transport, radio profile, failed mask, watchdog state, and whether pulse support was compiled. Make missing data explicit. A paired base speaks binary. Do not send console text into it. Obtain its live status through the agent and correlate it with the operator's physical board label.

**Exit** — no normal boot path can accidentally re-pair a running collar, every failed write is visible, and the operator can tell why a board is waiting. Do not let this expand into a fleet management service.

### F2 · RISK · READ — Produce exactly two first-day images

Inspect tools/build_collar.sh lines 17–20 and 59–71. Its output key uses app and board. UART shares a base directory with USB and the optional pulse image shares a collar directory with the normal image. The UART overlay argument is conditional. Reproduce UART → USB in a disposable build before claiming cache leakage. The same filename alone is already an artifact mix-up risk.

Use distinct pristine build directories or explicitly clear overlays and validate the generated files. Preserve existing default paths where callers depend on them. On a clean build machine the intended profiles are

```sh
FC_BOARD=wio_tracker_l1 FC_PULSE_BOARD=n FC_AGENT_UART=n FC_LORA_SF=9 FC_LORA_BW_KHZ=500 tools/build_collar.sh
FC_BOARD=heltec_mesh_node_t096 FC_PULSE_BOARD=n FC_AGENT_UART=n FC_LORA_SF=9 FC_LORA_BW_KHZ=500 tools/build_collar.sh base
```

Do not rely on tools/check.sh alone. It can skip Zephyr and its default base build need not target the T096. For each image record git SHA and dirty state, toolchain, board, role, transport, actual frequency and SF/BW, pulse flag, memory use, SHA-256 and a unique UF2 filename. Verify against generated zephyr/.config and zephyr/zephyr.dts including the chosen fencecraft,agent-link. Verify a clean build and switching back from UART. Fail packaging on wrong target, stale file, unknown config, profile mismatch or pulse support. No auto-flashing. Label untested builds as compiled only.

**Exit** — a clean checkout can generate a Wio collar and T096 USB base pair with verifiable metadata. If dependencies are unavailable, test the packaging logic with clearly labeled fixtures and leave cross-build pending.

### F3 · RISK · RAN / READ — Prove one fence edit, including the failure case

Review #175 before its child #178, #159 with #167, and #176 before its child #177. Read the mixed-time example below before changing semantics. Reuse tests/test_collar_check.py, tests/web/collar-check.test.mjs, app/web/views.js, server/engine/ingest.py and server/engine/moves.py. The existing phone test runs 120× simulated time. Its 75-second wall timeout is not a physical delivery promise.

1. Retain a fixed expected roster of 1000–1004. From an isolated owner session submit an immediate zone-width change through the editor and capture the returned version and ranch clock. Observe the target per ID with the same overrides and off-fence semantics as the app. Keep last contact, valid GPS, event-confirmed activation and a full status reporting that version distinguishable.
2. Interrupt one collar before the edit. Prove the other four progress and the fifth is named. Rejoin it with its original state, counters and ID. Do not silently shrink the roster, fit a spare or count an old report. Exercise a base reset mid-download, then one collar reset after activation. Inspect local simulated state, agent persistence, engine rows and phone output at each boundary.
3. Add a database-backed test for an inside fix taken after the final send but before activation, then an activation event without a new fix. Show what #159 actually does. For an explicit “position confirmed on this fence” claim, require a valid recent report that itself names the full version. Check report.fence_version, time and geom first. Do not equate fence_seen_at with a permanent switch timestamp. If policy for automatic move completion changes, isolate that decision from the evidence display and discuss it with Logan. Keep activation events useful.
4. Test stale, future, duplicate, out-of-order, GPS-invalid, override, retired, off-fence and ambiguous low-byte cases. A delayed old status must not roll back a newer event. Capture both positive and negative UI states and confirm the small screen identifies the laggard.

**Exit** — the phone tells Logan which collar needs attention and why. A POST, queued frame, ACK or a recent point alone cannot certify a successful trip through every layer.

### F4 · RISK · READ — Recover a remote base before adding scope

Review #163 and #168 together. The embedded agent already has durable storage and two-way diagnostics. Use firmware/base_agent/tests/test_engine_sync.cpp, tests/test_embedded_base.py, tests/test_base_upload_recovery.py and tests/test_e2e.py. Run the existing scenarios before adding a new runner. Use temporary PostGIS and the built simulator. Track skips explicitly.

Queue V2 while disconnected. Restore uploads first while downloads still fail, then allow GET. Verify durable events survive a lost response and process restart without duplicate application. Separate transport failure from an HTTP error or rejected payload. Check initial 304 without state, valid unchanged 304, malformed 200, stale radio and a real change. Bound retries. Inspect whether OTA acceptance can occur with only one healthy direction. Do not extrapolate the C++ recovery behavior to the Python USB route. Test both separately. Defer #161 multi-station routing until the single-station path passes and then check isolation with two groups.

## First day with hardware

Start with software-only bench profiles and separate devices. Record each physical label and the image hash. Run the unprovisioned Wio GPS measurement and restart sequence first using #158 and docs/research/collar-energy/bench-and-range-plan.md. Keep cold and warm observations separate. Report unavailable current readings as unknown. Pair per tools/bench-pair.md only after those measurements. Keep raw serial logs off during provisioning. No key material, ranch locations or credentials in artifacts.

Connect the paired T096 via the binary USB agent and use a private, disposable local ranch. Confirm a fresh report from the expected ID, then change the fence once, record the actual reported version, disconnect the host, reconnect, and verify recovery. A single pair proves one path only. Repeat later with five actual collars. Leave RF range, GNSS accuracy, power, enclosure, LTE, pulse-board behavior and containment unverified until separately measured.

## Rehearsal results

The focused tree contains #158, #160, #163, #168, #159, #167, #175 and #178 in that order. Its git tree is `fe2f5c1361d7e553446dc1f3ff96f6f1f9dc0e02`. The wider tree adds the remaining non-drafts in manifest order and hashes to `4106cf79d599ae00e54a3c5a5bb77d0ebea6a2a1`. #180 is a separate draft and was excluded from both. Neither rehearsal changed main.

Host checks used g++ 14.2, Node 24 and Python 3.12 with NumPy. The replay below runs git diff --check, the common and base_agent C++ tests, Node web tests and the synthetic radio probe. These passed in both trees. The complete probe.jsonl and phone helper outputs matched byte for byte across the two trees. The phone probe calls a JavaScript helper directly. The normal Python suite and the independent native_collar.py example were not run successfully here (missing pytest and Shapely). Run the repository's standard checks in the configured development environment. Count skipped layers explicitly.

## Controlled five-collar experiment

Two hours per run, seeds 1–15, paired control and missing-device case for each. Fixed synthetic points, good GPS input, fixed radio positions, common synthetic test key, versions 1 and 2 of one square with a zone-width change. Units are simulated seconds. At 1,800 s queue V2, first killing 1004 in negative runs. At 1,805 s reset the base, restore counters from the harness and explicitly requeue V2. At 3,600 s reboot 1000 and clear the harness's full-status evidence for all live IDs. No second forced queue at collar reboot. In-memory event acknowledgments here do not test durable storage.

| Observation | Minimum | Median | Maximum |
|---|---:|---:|---:|
| Initial V1 active locally on all live collars | 33 | 58 | 653 |
| Initial V1 also confirmed by full status | 58 | 93 | 715 |
| V2 active locally after base reset | 700 | 701 | 702 |
| Last live V2 activation event after base reset | 702 | 703 | 704 |
| All live full statuses confirm V2 after base reset | 1,251 | 1,252 | 1,252 |
| V2 visible in first sampled second after collar reboot | 1 | 1 | 1 |
| All live full statuses heard again after collar reboot | 925 | 926 | 926 |

The two cohorts have the same ranges and medians for their respective live sets. All 15 controls ended with five IDs reporting V2. All 15 missing-device cases ended with four and no post-reset status from 1004. Operationally the second result is **4/5, incomplete**. The harness checks the surviving subset to detect a bad control. It never tested recovery of the lost collar. One-second samples cannot resolve subsecond interruptions. The timings are properties of this scenario, not target timeouts, range estimates or independent field statistics. The median activation-event and full-status times differ by 549 seconds. Do not respond by shortening the reporting interval without a measured power cost.

## The exact ambiguous case

Run check-phone.mjs against #175. The check starts at 900. At 995 a collar provides GPS and status. At 1008 an activation event establishes V2. At 1010 the snapshot shows last_status = last_fix = 995, fence_seen_at = 1008 and fence_running = 2. The existing helper returns report, fix and matched all true. It gives the same result for a full report at 1009. Reproduce with check-phone.mjs below. These inputs are constructed. Only the JS helper ran. This is not evidence that a real cow moved or that a production move closed incorrectly.

Why it matters: server/engine/ingest.py updates the running version on an unambiguous FENCE_ACTIVE low byte and also on full status. Both can update fence_seen_at. A stored ACK, a switch event and a position report are distinct. #159 checks that a fix follows final_sent_at and matches last_status. That can be correct for “inside after send,” yet insufficient for “inside while reporting V2.” Write the database regression before changing it. Preserve the useful distinction in the UI.

| Input order | Evidence to display |
|---|---|
| POST accepted, no device reply | Queued, no collar confirmation |
| Stored, scheduled for later | Stored, previous fence still active |
| V1 valid fix, then V2 switch event | Active V2, waiting for a position reported on V2 |
| V2 full status, invalid location | V2 confirmed, GPS unavailable |
| V2 full status with fresh valid outside fix | V2 confirmed, animal outside |
| V2 full status with fresh valid inside fix | Position confirmed on V2 |
| One absent ID, four current | Keep denominator five and identify the missing collar |
| Delayed V1 full status after V2 event | Do not regress the active version or treat its point as V2 evidence |

For a first database test, use the actual report row's version, observation time and valid geometry tied to the same collar. Include same-second ordering, two versions sharing the low byte, a stale but recently uploaded packet, a later invalid GPS status and an off-fence override. Keep the full report predicate separate from the less restrictive activation predicate. Do not assume the app currently exposes the report's own version.

## Separate OpenPasture follow-up

[OpenPasture #36](https://github.com/open-pasture/openpasture/pull/36) and [#37](https://github.com/open-pasture/openpasture/pull/37) are upstream documentation drafts for the simulator quick start and simulated identity. They are outside this stack. At upstream 115e8e8, offline capture of scripts/soak/farm.py showed both herd requests omitted the simulated flag. A scratch change passing true fixed the request shape. A server conflict remains a prediction until tested on a local server. Inspect the zsh wrapper's background simulator, ignored driver exit status and webhook expectations for simulated alerts before trusting endurance results. Keep this independent of Fencecraft. No new upstream outreach.

## Reproduce without the original chat

The following appendix is optional. It is a historical experiment, independent of the release workflow. Copy each named block into its own file in a temporary kit directory. Use a trusted full local Fencecraft clone with the objects in the manifest. For a missing object fetch the corresponding pull ref into a fresh local ref and verify its SHA. If unavailable, report drift. No secrets or hardware needed.

From the kit run `bash replay.sh /absolute/path/to/clone` for the broader tree. For the focused run, use a second kit copy with just the header and first eight data rows of heads.tsv and replace the expected tree hash in replay.sh with the focused hash above. Run `node /absolute/path/to/kit/check-phone.mjs` from the resulting temporary r/ checkout. The probe intentionally restores and requeues the fence in memory. It cannot prove production persistence.


<details>
<summary>heads.tsv</summary>

```tsv
pr	base	head	sha	draft	title
158	main	codex/gnss-arrival	aabb2058450481a70cef03db6f1a41a8a4c9fa76	False	Timestamp GNSS fixes at arrival and retain the first bench fix
160	main	codex/bench-pair	497298d4d7cff5859afc1ee83c119cf3adb895ee	False	Pair a Wio collar and T096 base over USB with flash readback
163	main	codex/base-link-diagnostics	f1a8ac4d0606fcb034471363b87819f3be26413c	False	Check both directions of engine sync before accepting an ESP32 update
168	main	codex/resume-fence-sync	2c956395b4451814b2ac552c6c03f6e97d5ed1ff	False	Check for fence changes when uploads recover first
159	main	codex/confirm-herd	0578bd43aa92ca2ffcccfb30196a1f241891f9d9	False	Require recent inside reports before finishing a guided move
167	main	codex/move-outage	4082e86e211b03efcfebfb69f4ae39db426a7fe4	False	Warn about interrupted delivery during herd moves
175	main	codex/collar-check	172afa955cfe098fe1751d0bb1a20e7ab0c76628	False	Check five expected collars from the ranch phone
178	codex/collar-check	codex/five-fence-proof	04ac8b81c0a730f8a17197370aefaf5d67a4df0c	False	Prove a phone editor change reaches all five simulated collars
176	main	codex/fence-preview-units	a53c557c054cc0410acef8d1224233e877adf4fb	False	Fix a tenfold scale error in the fence preview
177	codex/fence-preview-units	codex/fence-impact	043cbe64af9818778182906e3b945125582d8fd3	False	See which animals a draft fence would leave outside
161	main	codex/base-zones	1eef72e74f3e0347e4b303f07362ed8cae7cc9f3	False	Route fixed collar groups by base and show station health
173	main	codex/plain-start	5584371d81e463de7081002621a5dc2b0cc353dd	False	Start ranch data without waiting for external imagery
164	main	codex/offline-herd	4210347d494e3651979abd2810b2136e3e17e9b6	False	Keep the herd searchable on a phone without signal
171	main	codex/support-summary	ed7cda1d199b157389a2998b58acd8d613a03220	False	Preview a private support summary on the phone
172	main	codex/battery-rounds	9762f66cfff2d2884efefe1b6378000e20dd623a	False	Collect low batteries into a searchable herd list
162	main	codex/grazing-drafts	2ee43eb9679ab343a070e307b828444ceb222cc9	False	Preview grazing strips and hand approved paddocks to the rotation editor
174	codex/grazing-drafts	codex/rotation-review	f6715aacb4538857dabafa21b28a7f3de5ca9e8c	False	Show the shortest paddock rest before starting a rotation
165	main	codex/five-unit-economics	e79d78799feb8b308fe4434674e4df871a60fa28	False	Measure five-unit costs and test the next production decision
166	main	codex/ranch-payback	98877dfe28dcd17f7d148a40d4f7c392f83b42da	False	Compare a managed quote with the ranch’s current work
169	main	codex/site-cost	554cda2af2e1aa68c14a1a0aa89c60b109d1f14d	False	Compare installed backhaul costs across verified ranch sites
170	main	codex/t2-lot	0482460078ee02d6f28860cdd2fcc32c2b3196a0	False	Separate T2 order cash from usable inventory
179	main	codex/tianwang-reply	d2ea0c7c5077059618d03d3f21b02fc900b10b25	False	Record Tianwang EE57 datasheet and December 19 follow-up
180	main	codex/board-reciprocity	d40feb9ddcdf81c1fd38b9c9fcc3de64493bad34	True	Preserve pulse board copyleft when collaborating with OpenCollar
```

</details>

<details>
<summary>replay.sh</summary>

```bash
#!/usr/bin/env bash
# Provide a trusted local Fencecraft clone containing the recorded commits.
# No remote access, no flashing, no edits to the provided checkout.
set -euo pipefail
kit=$(cd "$(dirname "$0")" && pwd)
src=$(cd "${1:?provide local Fencecraft path}" && pwd)
work=$(mktemp -d)
echo "Disposable results remain in $work"
git clone -q --no-checkout --no-hardlinks "$src" "$work/r"
cd "$work/r"
git checkout -q --detach 297b5f1187c0659ef9a1afab0fb6b231fd1bbfa0
while IFS=$'\t' read -r pr base head sha draft title; do
  [[ $pr == pr || $draft == True ]] && continue
  git cat-file -e "$sha^{commit}" || { echo "Missing #$pr. Fetch the recorded PR in the source clone and retry." >&2; exit 1; }
  git -c user.name=Rehearsal -c user.email=test@example.invalid merge -q --no-ff --no-edit "$sha"
done < "$kit/heads.tsv"
test "$(git rev-parse HEAD^{tree})" = 4106cf79d599ae00e54a3c5a5bb77d0ebea6a2a1
git diff --check 297b5f1 HEAD
node --test tests/web/*.test.mjs | tee "$work/web.log"
cd firmware
g++ -O1 -std=c++17 -fno-exceptions -Icommon/include -Icommon/tests -Ibase_agent/include -Ibase_agent/tests -DOP_FIXTURES_DIR=\"$PWD/common/tests/fixtures\" common/src/*.cpp common/tests/*.cpp base_agent/src/*.cpp base_agent/tests/test_*.cpp -o "$work/hostcheck"
"$work/hostcheck" | tee "$work/checks.log"
g++ -O2 -shared -fPIC -std=c++17 -fno-exceptions -Icommon/include common/src/*.cpp sim/sim.cpp -o "$work/libopsim.so"
cd ..
PYTHONPATH=sim:tools OPSIM_LIB="$work/libopsim.so" python "$kit/five.py" 15 > "$work/probe.jsonl"
python "$kit/summary.py" "$work/probe.jsonl"
```

</details>

<details>
<summary>five.py</summary>

```python
"""Host-only probe. Run from Fencecraft root with PYTHONPATH=sim:tools and OPSIM_LIB set."""
import json
import sys
from opsim.native import NativeSim
from opcodec import (FenceSpec, DG_FENCE, usb_downlink, usb_frame, UsbDeframer, usb_parse,
                     decode_payload, Status, Event, F_ACK_REQ, usb_event_stored, usb_restore)

def trial(seed, missing=False):
    start = 1797800000
    ids = list(range(1000,1005))
    sim = NativeSim(5, seed, start, 0x4f50, bytes(range(16)))
    try:
        for i, cid in enumerate(ids):
            sim.collar_init(i, cid, 1, 10000)
        for key,val in dict(lat_e7=350000000,lon_e7=-1020000000,valid=1,hdop=0.9,
                            sats=10,moving=1,x_m=50,y_m=30,temp_c=20).items():
            sim.inp[key]=val
        def queue(v):
            frames=FenceSpec(v,[(-102.002,34.998),(-101.998,34.998),(-101.998,35.002),
                                (-102.002,35.002)],[],14+v,start).downlink_frames()
            for cid in ids:
                sim.usb_write(usb_frame(usb_downlink(cid,DG_FENCE,v,frames)))
        queue(1)
        rx=UsbDeframer()
        seen,fc,marks={},{},{}
        base_fc=0
        local={}
        events={}
        for t in range(7200):
            if t==1800:
                if missing:
                    sim.collar_kill(4)
                queue(2)
            if t==1805:
                sim.base_reboot()
                rx=UsbDeframer()
                for msg in usb_restore(base_fc+512,sorted(fc.items())):
                    sim.usb_write(usb_frame(msg))
                queue(2)
                seen.clear()
            if t==3600:
                sim.inp['reboot'][0]=1
                seen.clear()
            sim.step(1000)
            for raw in rx.feed(sim.usb_read()):
                msg=usb_parse(raw)
                if msg['kind']=='base_status':
                    base_fc=max(base_fc,msg['fc'])
                if msg['kind']!='uplink':
                    continue
                cid=msg['collar']
                fc[cid]=msg['fc']
                body=decode_payload(msg['type'],bytes.fromhex(msg['payload']))
                if isinstance(body,Status):
                    seen[cid]=body.fence_version
                if isinstance(body,Event) and body.name=='FENCE_ACTIVE' and body.value==2 and t>=1805:
                    events.setdefault(cid,t+1)
                if isinstance(body,Event) and msg['flags']&F_ACK_REQ:
                    sim.usb_write(usb_frame(usb_event_stored(cid,body.seq)))
            if sim.pulses():
                raise RuntimeError('unexpected simulated output at center')
            target=1 if t<1800 else 2
            phase='initial' if t<1800 else ('after_base' if t<3600 else 'after_collar')
            live=ids[:-1] if missing and t>=1800 else ids
            active=all(v==target for v in sim.out['fence_version'][:len(live)])
            if t>=3600 and not active:
                raise RuntimeError(('lost active version',seed,t))
            if t not in range(1800,1805) and active:
                local.setdefault(phase,t+1)
                if seen==dict.fromkeys(live,target):
                    marks.setdefault(phase,t+1)
            if missing and t>=1805 and 1004 in seen:
                raise RuntimeError('unexpected report from missing collar')
            if t in (1799,3599,7199) and (phase not in marks or seen!=dict.fromkeys(live,target)):
                raise RuntimeError((seed,t,seen,marks,sim.out['fence_version']))
        return dict(seed=seed,missing_1004=missing,v2_event_seen_s=events,local_elapsed_s=local,first_agreement_elapsed_s=marks,final_status=seen)
    finally:
        sim.close()

if __name__=='__main__':
    for n in range(1,1+int(sys.argv[1] if len(sys.argv)>1 else 1)):
        for negative in [False,True]:
            print(json.dumps(trial(n,negative)),flush=True)
```

</details>

<details>
<summary>summary.py</summary>

```python
import json,statistics,sys
rows=list(map(json.loads,open(sys.argv[1])))
if len(rows)!=30 or {(r['seed'],r['missing_1004']) for r in rows}!={(i,b) for i in range(1,16) for b in [True,False]}:
    raise ValueError('expected all 30 distinct trials')
for r in rows:
    if r['final_status']!={str(i):2 for i in range(1000,1005-int(r['missing_1004']))}:
        raise ValueError('unexpected final roster or version')
print('missing phase metric min median max (simulated seconds from event)')
for missing in [False, True]:
    for phase,t in [('initial',0),('after_base',1805),('after_collar',3600)]:
        for metric in ['local_elapsed_s','first_agreement_elapsed_s']:
            a=[x[metric][phase]-t for x in rows if x['missing_1004']==missing]
            print(missing,phase,metric,min(a),statistics.median(a),max(a))
for missing in [False,True]:
    cohort=[r for r in rows if r['missing_1004']==missing]
    if any('v2_event_seen_s' not in r for r in cohort):
        continue
    complete=[r for r in cohort if set(r['v2_event_seen_s'])==set(r['final_status'])]
    print('All live v2 events captured after base reset',missing,len(complete))
    if complete:
        a=[max(r['v2_event_seen_s'].values())-1805 for r in complete]
        print('seconds from base reset to last event',min(a),statistics.median(a),max(a))
```

</details>

<details>
<summary>check-phone.mjs</summary>

```js
// Read-only logic probe. Run from a checkout with #175 applied.
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
globalThis.location={pathname:'/'};
const {checkCollars}=await import(pathToFileURL(resolve("app/web/views.js")));
const c={id:1001,last_rx:1008,last_status:995,last_fix:995,flags:1,lat:35,lon:-102,
         fence_running:2,fence_seen_at:1008};
for (const status of [995,1009]) {
  const row={...c,last_status:status,last_fix:status,last_rx:Math.max(1008,status)};
  const [result]=checkCollars({ranch_time:1010,report_interval_min:10,
    fence:{current:{version:2}},collars:[row]},[1001],900);
  console.log(JSON.stringify({status,simulated_switch_event:1008,result}));
}
```

</details>

## Triage

| Finding | Status | Next evidence |
|---|---|---|
| F1 | open | Identity read failure and repeated provisioning tests, both firmware builds |
| F2 | open | Pristine vs switched profile metadata and matched image hashes |
| F3 | open | One missing collar, recovery, and a full status tied to the target version in PostGIS |
| F4 | open | Lost reply, one-way recovery and pending-image behavior on the intended host |

Claude should record accepted work in PLAN.md and link the implementing commits here. Leave a short handoff with the exact tested SHA, what was skipped and the next failing case. Retire this snapshot per docs/audits/README.md once triaged.
