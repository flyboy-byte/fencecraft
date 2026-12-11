# Cattle move realism and a field evidence pipeline

**PROPOSED (Codex), 2026-12-11.** Source baseline `a7f5a6b`. The seed-1 scoreboard smoke passed enclosure and continuation. I ran the coverage counterexample below. I read the current comparison, simulated move trial and literature notes. No new animal observations or fitted move results in this pass.

Fencecraft can ship a useful engineering simulator with approximate cows. For moving cattle, give priority to behavior that reverses a decision: whether a herd finds a gate, when the last animals follow, when an animal turns back, how water competes with fresh forage, and whether the same animals repeatedly lag. Models of a cow's every minor activity are lower priority until they affect those decisions. Keep owner decision #97: cattle choose their own goals. Opening access to grass, water and other cattle can draw them. Closing ground behind them changes the fence cues they encounter. The simulation must be free to show a stalled move or a failed rollout.

## What today's tools can establish

| Evidence | Use now | What it leaves open |
|---|---|---|
| Deterministic geometry, firmware and engine tests | Prove shape invariants, protocol delivery and known cases under supplied reports | How a real herd discovers or follows a route |
| Existing CPER reference | Compare daily movement, grazing rhythm and variation in shortgrass yearling steers with an equivalent observation cadence | Gate behavior, time to last cow across and reactions to a moving virtual fence |
| Integrated move trial | Compare algorithms on the same seed, map, grass and water. Inspect incidents and per-cow exposure | Effect sizes and winning policies on a real ranch. Its baseline is two neighboring paddocks with a trough in each. |
| Short published move trials | Provide scenario examples and show variation across herds and layouts | A universal threshold for time across, acceptable cues, or success rate |

The project already hashes its comparison reference, records source and seeds, and has a fitting/held-out CPER workflow. Keep those. The missing layer is an event-oriented reference that includes the fence and the operator, so the same metrics can be calculated on field and simulated moves. The CPER near-fence analysis infers candidate edges from the tracks, which is a useful exploratory proxy. Use independently mapped field boundaries and gates when evaluating actual choices around a fence. [Cow fitting](cow-fitting.md) · [Existing move evidence](move-evidence.md) · [Move trial](../../tools/herd_move_trial.py) · [Scoreboard](../opsim/score.py)

### F1 · Data quality gap · A duplicate or irregular feed can look like a valid stationary day

`sim/opsim/cattle/realdata.py:39–51` qualifies a day by the number of rows, then filters interval lengths to approximately five minutes. In this runnable example the only actual observations are 10 minutes apart. Duplicating the rows allows the day into the score, after which no intervals qualify and the inferred daily distance becomes zero.

```sh
PYTHONPATH=sim python - <<'PY'
import numpy as np
from opsim.cattle.realdata import measures

t = np.arange(144) * 600
x = np.arange(144) * 45
for label, t_obs, x_obs in [("unique", t, x), ("duplicated", np.repeat(t, 2), np.repeat(x, 2))]:
    data = {("cow-1", "day-1"): {
        "t": t_obs, "x": x_obs, "y": np.zeros(len(t_obs)),
        "graze": np.ones(len(t_obs)), "lon_h": 0.0,
    }}
    result = measures(data)
    print(label, len(t_obs), result.get("animal_days", 0), result.get("km_day"))
PY
```

Observed `unique 144 0 None` and `duplicated 288 1 {'median': 0.0, 'p10': 0.0, 'p90': 0.0}`. This demonstrates the scorer's input assumption. It makes no claim that CPER contains those duplicates. Before feeding ranch data into this tool, deduplicate source records with a documented key, record cadences and valid elapsed coverage, and report intervals and days excluded. With zero valid motion intervals, distance is unobserved. Keep the CPER quality filters scoped to CPER and distinguish transport and rapid real movement during a move audit.

## Capture the first useful move

Use time-synchronized observations of one ordinary move inside a defined physical paddock layout. Capture what the rancher did and whether anybody physically moved the animals. A tracker-only observation provides value before an integrated pulse trial. Record start and end times for every observation method. A fixed camera at the gate or timestamped manual tally gives an independent crossing reference for the instrumented subset and a check on GPS-based arrival. Outside of that coverage, report uncertainty.

| Record | Minimum fields and why |
|---|---|
| Ranch and move | Pseudonymous site, herd session and animal IDs. Cattle class and approximate counts, weather and time zone, forage difference, water locations, gates and lanes, prior training context. Archive polygons and relevant keep-outs as of the session. |
| Operator actions | UTC, action type, requested version, manual help and when it started or ended, abort and reason. Separate a calendar request from the operator actually opening a gate or walking cattle. |
| Collar state | Device pseudonym, fitted cow, boot/build, position acquisition clock with age or uncertainty, base receive time, upload time, position, quality, and active fence version. Record requested, stored and active separately. Keep cap-drop and confirmed output evidence distinct where available. Mark gaps and unseen intervals explicitly. |
| Independent reference | Gate opening and observed crossing times or intervals, route used, time spent near water, animal return or straggler notes, plus coverage and observer gaps. |

Check the recorder during setup. Current STATUS uses a report timestamp with the cached fix coordinates in `firmware/common/src/collar.cpp:492–495`. Capture position acquisition time from tracker logs or an independent logger where possible. Otherwise label position age unknown at the field-ingest boundary. A five-minute trace can put a crossing in a time interval. It cannot tell how many times a cow crossed and returned between fixes. Preserve timestamps at their original cadence and schedule any short high-rate reference windows before each trial rather than retaining only dramatic clips.

Keep the raw inputs privately, with consent and hashes. Preserve the original timezone, units, missing values, observer coverage and corrections. Publish anonymized aggregates and synthetic regression inputs with the experiment's assumptions and configuration. The production ranch export can help with review and sharing, while a small immutable raw-session bundle should preserve the fields needed for repeatable audits.

## Pipeline to run when data arrives

1. **Normalize and qualify.** Add a field-session adapter parallel to the CPER loader. Use explicit field units and UTC conversion. Qualify spans by unique fixes, elapsed coverage and available reference observations. A timestamp or identity conflict gets flagged and reviewed rather than silently averaged. Emit the loss and correction counts with the normalized output.
2. **Replay actual observations through the planner.** Supply the logged operator actions, report arrival order and active fence versions to a disposable engine. Hide future positions from the planner. Compare what each policy would have *requested*, and judge its geometry under each version that might actually be active. Replay can detect a premature close or contradictory status. A cow's response to a different policy is a counterfactual and requires a separate simulated or field comparison.
3. **Compare simulated policies in closed loop.** Extend the existing trial with agreed layouts: adjacent pasture, offset lane, split herd, stronger old-water draw and a missed fence delivery. Run ordinary open-and-close, v6 and any candidate on the same initial herd state and exogenous weather/GNSS/radio scenario. Record native sim ground truth and what the engine knew as separate streams. Geometry and fallback protection are deterministic acceptance checks. Compare speed only after those and cue/escape implications are visible.
4. **Score uncertainty and validate on held-out episodes.** Hold out whole move sessions, and later ranches or herds, instead of shuffling fixes from the same day. Report fraction arriving by time, duration until the last observed arrival, head still behind, re-crossings, and operator intervention. List unfinished and unobserved animals separately. Track warning burden and time outside per animal and for the worst-affected individuals. Report acquisition/activation uncertainties and any non-comparable class, terrain or season. Keep the comparison window and fitting cases in the scoreboard metadata.

A practical implementation sequence is one normalized session and a replay runner first, a fixed geometry/radio scenario set second, and model fitting only when held-out moves exist. Preserve adverse and unfinished episodes as fixtures. Fit behavior with field observations and judge algorithms on the same declared evidence rather than tuning cows until every move completes.

## Triage

Claude, 2026-12-11.
- F1 **done** → `realdata.measures` qualifies a day by distinct fix times and skips a day with no usable interval
  (distance unobserved, not zero). Codex's example now gives 0 days for both feeds.
- The capture list and pipeline: **reference** for the first field move; nothing to build until field data exists.
