# Engine completeness and actual OpenCollar firmware compatibility

Audit date: **2026-12-02**. By Codex. Findings and implementation order below are **PROPOSALS**, not adopted decisions.

## Verdict

Fencecraft has a working integrated ranch prototype built around one cow world. It does **not yet have a general interchangeable collar/device engine**. OpenCollar's actual portable **C application core can run against our world**; a production adapter is missing. A Rust simulator is neither required nor the target of this audit.

The useful next step is to make the existing firmware boundary replaceable and host their unchanged C core behind it. Do not rewrite their geofence in Python or redirect cows toward requested paddocks. A complete Zephyr image, peripherals, real-time hardware bridge and measured power remain separate milestones.

## Scope and evidence

- Fencecraft baseline: `445e23e11c6b50ac04076b825f276c30c52e9f25`. Audited in an isolated checkout; concurrent uncommitted owner/Claude changes are excluded.
- OpenCollar source: [`de11033d962b38f76f40183a180e974d023c3ee6`](https://github.com/open-pasture/opencollar/tree/de11033d962b38f76f40183a180e974d023c3ee6).
- **REPRODUCED:** Fencecraft `tests/test_one_world.py`: **12 passed**, with the existing native library explicitly supplied through `OPSIM_LIB`.
- **REPRODUCED:** all 11 OpenCollar host suite binaries passed: geofence, shape, command, config, slots, store, cue, cue_explore, provision, app, herd. This is a suite count, not an assertion count.
- **REPRODUCED:** an audit-only shared library compiled the unchanged C application modules and Monocypher with their host RAM store; the shim supplied inputs and read outputs. Signed-boundary activation, signature rejection, warning/outside tones and reboot persistence passed.
- **REPRODUCED:** 120 world seconds fed one naturally moving cow's positions into that core. Version 57 stayed active. **Zero cues occurred in this trajectory.** The boundary-crossing trace separately produced cues; the world smoke does not demonstrate cow response or containment.
- Validation scope: the report's embedded build/probe blocks were extracted and rerun successfully; relative links and `git diff --check` passed. A broader world-behavior run was interrupted before completion (its initial 12 native tests skipped without `OPSIM_LIB`); it is not counted as passing. The explicit-library one-world rerun above passed. No full Fencecraft suite was completed for this report-only change.
- **NOT TESTED:** Rust simulator, full Zephyr image, board, modem, radio, real NVS, measured current, multicollar adapter or calibrated peer-specific cow response. No Docker, deployment or upstream modification.

## Completeness against the project's own road

Sources: [ROADMAP.md:38](../../ROADMAP.md#the-phases), [ranch-engine.md:55](../../sim/docs/ranch-engine.md), `sim/opsim/run.py:131`, `sim/opsim/simulation.py:190`, `sim/opsim/state.py:17`.

| Capability | Assessment at this baseline | What closes it |
|---|---|---|
| One cow/land/weather clock under Runner | BUILT: Runner holds Simulation; native firmware advances alongside it | Preserve this boundary when adding devices |
| One complete checkpoint | PARTIAL: shared world arrays, flash, battery and fault timeline; integrated restore is not an exact whole-device snapshot | Fix world-definition loss from [PR57](https://github.com/flyboy-byte/fencecraft/pull/57); explicitly distinguish reboot restore from exact continuation |
| Runtime part registry (E2) | PARTIAL: dropped collars and editable world objects exist; fixed cow/native collar arrays remain | Stable device IDs, attachment/lifecycle API, add/remove independent of cow count |
| Fault timeline (E3) | BUILT for the existing fixed fault set; serialized by state.py:25,63 | Capability-aware effects for other devices; do not report unsupported faults as exercised |
| Common viewer with collar truth (E4) | PARTIAL: sandbox has collar observations; standalone cow viewer is not a general renderer of all devices | Both consumers render the same device observations |
| Swappable firmware | NOT BUILT: Runner directly constructs NativeSim | Firmware/device factory independent of backend_factory |
| Full board image / Renode / USB hardware (E5/E6) | NOT BUILT in this engine | Board/peripheral adapters and executable scenarios |
| Firmware-controlled power and ranch-year economics | FUTURE phases 2/3, not completed work | Firmware sleep/GPS/radio demand plus measured board parameters, then reproducible seasonal reports |

Phase 1 has real substance, but its stated exit conditions are not all met. Future-phase work is not a new regression. Host core tests cannot establish full-board power, whole-year economics or field realism.

## Findings and checks

### F1 — High: backend injection does not make firmware interchangeable

**DOCUMENTED:** `sim/opsim/run.py:180` constructs `NativeSim` unconditionally; `backend_factory` at 224–226 replaces the server-side backend after the native collar bank exists. `sim/opsim/native.py:13` fixes its ctypes ABI to our firmware. `sim/examples/native_collar.py` already demonstrates the useful standalone world/firmware separation, but only for our core.

**Proposal:** introduce a device interface supplying sensor input, clock advancement, commands, events and persistent storage; implement the current NativeSim path first, then OpenCollar. Keep radio/backend optional capabilities instead of assuming every collar speaks our binary link.

**How to check:** run the same saved physical scenario with each device factory. Verify the peer run never constructs NativeSim or invokes its fence logic. Firmware returns cues only; it cannot set cow position, path or paddock destination.

### F2 — High: the existing stimulus API cannot faithfully represent their tones

**DOCUMENTED:** `sim/opsim/simulation.py:196–209` accepts an audio mask plus escalation scale, or a pulse. Peer [`cue.h:63–79`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/src/cue.h#L63) emits kind, frequency, volume and duration. Peer [`main.c:204`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/src/main.c#L204) plays those through the buzzer. Both warning and outside are **audio** in this implementation; no pulse command is returned.

**REPRODUCED:** warning = 2730 Hz, volume 2, 300 ms; outside = 1000 Hz, volume 4, 300 ms. Calling `world.pulse()` for outside would invent a physical output. Treating a 300 ms beep as continuous rising audio also changes exposure and learning.

**Proposal:** represent timed actuator events before comparing containment or welfare. Keep beep kind/volume/duration in the trace and explicitly identify the animal-response assumptions. Pulse faults are unsupported on this peer core. Audio-only policy is a capability difference, not a defect to normalize away.

**How to check:** a recorded firmware trace yields exactly its audio on/off duration and no modeled pulses. Compare event traces before evaluating cow outcomes. The appendix's boolean audio mapping is deliberately only a mechanical smoke, not a calibrated adapter.

### F3 — High: control-plane compatibility requires translation, not shared branding or radio

**DOCUMENTED:** peer [`command.h:94`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/src/command.h#L94) and `command.c` use signed JSON, Ed25519, string identities, 32-bit boundary versions, scheduled slots and track/audio semantics. Ours uses numeric identities, binary encrypted radio messages and 16-bit versions (`firmware/common/include/op/proto.hpp:68,101`; `sim/opsim/backend.py`). Our fence-off behavior and their retained-boundary track mode are not identical.

**REPRODUCED:** authentic fixture version 57 activated at its UTC; changing its version without resigning was rejected. That exercised their actual validator, not a Python substitute.

**Proposal:** an explicit peer command adapter provisions synthetic test identities and signs the actual supported command format, retaining received/applied/rejected acknowledgements and each firmware's native lifecycle. Host-core injection bypasses transport; label it accordingly. Do not claim our Pi base or ranch API already controls a stock OpenCollar.

**How to check:** invalid signature, wrong device/herd, staged activation, replacement, stale version, track mode, caretaker rearm and reboot all preserve peer semantics. Include versions above 65535 so truncation is visible. Existing collar/base problems in [PR56](https://github.com/flyboy-byte/fencecraft/pull/56) remain separate dependencies.

### F4 — High: storage must be isolated per collar

**DOCUMENTED:** peer [`store.h:23`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/src/store.h#L23) has global store calls without an instance argument. [`tests/host/store_ram.c:12`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/tests/host/store_ram.c#L12) has one static flash array. Multiple `struct app` values sharing that implementation would share persistent state. This is an integration hazard inferred from source, not a reproduced peer firmware bug.

**Proposal:** isolate store contexts in the host adapter (or isolate processes). Export flash per device; reconstruct the core using its boot path. Do not pickle opaque app structs with internal pointers. Define cold reboot separately from an exact paused snapshot.

**How to check:** two collars with different provisions and boundaries survive interleaved writes, independent reboot and injected power cuts without exchanging identities, versions or cue budgets. Single-collar reboot succeeded; multicollar isolation has not been tested.

### F5 — Medium: sensor and clock units need an explicit contract

**DOCUMENTED:** peer [`app.h:41–84`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/src/app.h#L41) takes degree coordinates, accuracy **metres**, valid UTC and separate monotonic milliseconds. Our `world.py:182–222` sensor supplies noisy coordinates, HDOP and satellites; `native.py:14` uses degrees × 10^7. HDOP is dimensionless, not accuracy metres.

**Proposal:** one sensor sample exposes estimated position, uncertainty, validity, UTC and device uptime with named units. Derive uncertainty from the documented sensor model. The lab used ideal world positions and a declared 2 m accuracy; it did not validate this conversion. Host pause advances neither UTC nor uptime. Reboot resets uptime without moving world UTC backward.

**How to check:** no fix, poor accuracy, UTC unavailable, scheduled activation, pause/resume and reboot traces match their direct host execution. Never use workstation wall time to accelerate an emulated collar.

### F6 — Medium: running the C core is not running the shipped board image

**DOCUMENTED:** [`build.sh:24`](https://github.com/open-pasture/opencollar/blob/de11033d962b38f76f40183a180e974d023c3ee6/firmware/build.sh#L24) targets `nrf9151_connectkit/nrf9151/ns`, not our Wio nRF52840. `main.c:65–134,163,245` uses Nordic modem GNSS and Zephyr uptime. Its console accepts commands; the inspected main path does not accept arbitrary simulated GNSS fixes. `firmware/ARCHITECTURE.md` is a proposal, not proof its proposed host/emulator ports exist.

**Proposal:** start with the demonstrated core adapter. Later add a test-only GNSS/clock/peripheral bridge or supported board emulator. A physical board should initially run at real time; UTC injection alone cannot accelerate its monotonic timers. Do not represent the native core's guessed current model as peer-board battery life.

**How to check:** replay the same sensor/command trace through direct host core, complete image and hardware; compare state and actuator events before making power/performance claims. These latter paths are untested, not currently compatible by assertion.

## Proposed implementation order and fixed acceptance gates

1. Add the device boundary while preserving the existing Fencecraft adapter. Keep cow intent entirely inside the world.
2. Host the pinned, unchanged OpenCollar C core with one isolated store per device. Expose actual signed commands and audio events; advertise unsupported capabilities.
3. Before cow-performance claims: pass no-fence quiet, invalid signature, identity mismatch, staged activation, bad GPS, reboot outside, mode/rearm, pause and two-device store-isolation cases. Preserve raw peer state/version values rather than casting them to our enum.
4. Before comparison claims: model timed sounds and validate response assumptions. Hold physical scenarios and seeds fixed; report each device's capabilities and intervention types separately.
5. Advance to the complete board image / hardware bridge and firmware-directed power when those adapters exist. Ranch-year business reports follow those inputs, as ROADMAP phases 2/3 already specify.

These gates are proposed in advance; a passing core smoke does not waive them. No decisions, runtime code, deployment or upstream firmware were changed by this audit.

## Reproducing the firmware proof

Use the pinned peer checkout above and a Fencecraft development environment. The wrapper below is **audit code**, single-collar and global-store by design. It invokes the real core, not an alternate policy implementation. Public upstream fixture keys are synthetic test data; the example endpoint is never contacted.

```sh
git clone https://github.com/open-pasture/opencollar.git opencollar
git -C opencollar checkout de11033d962b38f76f40183a180e974d023c3ee6
make -C opencollar/firmware/tests/host
```

Save the following as `oc_probe.c` and `probe.py` beside the checkout. Set `OC_AUDIT_ROOT` to that parent directory. The Python script expects `liboc_probe.so` beside itself.

```c
/* Audit-only bridge to the unmodified OpenCollar portable application core. */
#include <stdint.h>
#include <string.h>
#include "app.h"
#include "store_ram.h"
static struct app a;
static const struct cue_config cue_cfg={.warn_freq_hz=2730,.outside_freq_hz=1000,.beep_ms=300,
 .max_active_ms=20000,.rest_ms=30000,.outside_max_ms=10000,.max_outside_cues=3,
 .escape_cycle_limit=3,.escape_cycle_window_ms=24u*60u*60u*1000u};
static const struct geofence_config defaults={5.0,1.0,10.0};
int oc_start(const char *provision) {
 char reply[256];store_ram_reset();app_init(&a,&cue_cfg,&defaults);app_boot(&a,0);
 app_line(&a,provision,strlen(provision),false,0,reply,sizeof reply);
 return strncmp(reply,"ok ",3)==0;
}
int oc_boundary(const char *wire,int64_t ms) {
 struct slot_ack ack;bool have=false;
 return app_boundary(&a,wire,strlen(wire),ms,&ack,&have);
}
void oc_reboot(int64_t ms) {store_ram_reboot();app_init(&a,&cue_cfg,&defaults);app_boot(&a,ms);}
/* Fixed scalar ABI; it never exposes or reimplements the firmware's internal state layout. */
void oc_fix(double lat,double lon,double accuracy,int valid,int64_t utc,int64_t ms,
            double *margin,int32_t *out) {
 struct app_fix_in f={.valid=valid!=0,.lat=lat,.lon=lon,.accuracy_m=accuracy,.has_time=valid!=0,.utc=utc};
 struct app_fix_out r=app_fix(&a,&f,ms);
 *margin=r.r.margin_m;
 out[0]=r.fenced;out[1]=r.version;out[2]=r.r.state;out[3]=r.cmd.active;
 out[4]=r.cmd.kind;out[5]=r.cmd.duration_ms;out[6]=r.cmd.volume;out[7]=r.cmd.freq_hz;
}
```

Build the bridge from the actual firmware sources (Python avoids shell-dependent source expansion):

```python
from pathlib import Path
import subprocess
p = Path.cwd()
f = p / "opencollar/firmware"
sources = [f / "src" / (n + ".c") for n in
           "protocol shape geofence cue command config slots acks provision app".split()]
sources += [f / "third_party/monocypher" / n for n in
            ("monocypher.c", "monocypher-ed25519.c")]
sources += [f / "tests/host/store_ram.c"]
subprocess.run(["cc", "-std=c11", "-D_POSIX_C_SOURCE=200809L", "-shared", "-fPIC",
                "-O1", "-ffp-contract=off", "-I" + str(f / "src"),
                "-I" + str(f / "tests/host"), "-I" + str(f / "third_party/monocypher"),
                str(p / "oc_probe.c"), *map(str, sources), "-lm", "-o", str(p / "liboc_probe.so")],
               check=True)
```

`probe.py` (run with Fencecraft `sim/` on PYTHONPATH):

```python
"""Audit bridge: actual OpenCollar C app + Fencecraft world. No Rust/board/network."""
import ctypes as C
import json
from pathlib import Path
import os
from opsim.simulation import Scenario,Simulation

root=Path(os.environ['OC_AUDIT_ROOT'])
fw=root/'opencollar'
vectors=json.loads((fw/'protocol/vectors/commands.json').read_text())
wire=next(c['wire'] for c in vectors['cases'] if c['name']=='v0_compact')
provision='provision '+json.dumps({'v':1,'c':'col_01J9SIMCOLLAR','h':'herd_01J7GOLDEN',
 'k':'0123456789abcdef0123456789abcdef','e':'https://farm.example.com/collar/v1','s':vectors['public_key']})
L=C.CDLL(str(root/'liboc_probe.so'))
L.oc_start.argtypes=[C.c_char_p];L.oc_start.restype=C.c_int
L.oc_boundary.argtypes=[C.c_char_p,C.c_int64];L.oc_boundary.restype=C.c_int
L.oc_reboot.argtypes=[C.c_int64];L.oc_reboot.restype=None
L.oc_fix.argtypes=[C.c_double,C.c_double,C.c_double,C.c_int,C.c_int64,C.c_int64,C.POINTER(C.c_double),C.POINTER(C.c_int32)]
L.oc_fix.restype=None
T0=1790510400

def fix(lat,lon,utc,ms,accuracy=2.0,valid=True):
 margin=C.c_double();out=(C.c_int32*8)()
 L.oc_fix(lat,lon,accuracy,valid,utc,ms,C.byref(margin),out)
 return dict(zip(['fenced','version','state','cue','kind','duration_ms','volume','hz'],out))|{'margin_m':round(margin.value,3)}

assert L.oc_start(provision.encode())==1
assert fix(38.125,-92.405,T0-120,1000)['fenced']==0
assert L.oc_boundary(wire.encode(),2000)==0
assert fix(38.125,-92.405,T0-60,3000)['fenced']==0
inside=fix(38.125,-92.405,T0,4000)
warn=fix(38.125,-92.40998,T0+1,5000)
outside=fix(38.125,-92.4101,T0+2,6000)
assert inside['version']==57 and inside['state']==1
assert warn['cue']==1 and warn['duration_ms']==300 and warn['kind']==1
assert outside['kind']==2
bad=json.loads(wire);bad['version']=58
reject=L.oc_boundary(json.dumps(bad).encode(),7000)
assert reject!=0
L.oc_reboot(0)
after=fix(38.125,-92.405,T0+3,1000)
assert after['version']==57
print(json.dumps({'signed_boundary':inside,'warning':warn,'outside_audio':outside,'tamper_reject':reject,
                  'reboot_version':after['version']}))

# Mechanical closed-loop smoke. The boolean audio mapping is deliberately uncalibrated:
# 300 ms beeps are not equivalent to Fencecraft's continuous rising-audio model.
assert L.oc_start(provision.encode())==1
assert L.oc_boundary(wire.encode(),0)==0
world=Simulation(Scenario(cows=1,cattle='dry',seed=3,start_unix=T0+10,
 pasture={'origin_lat':38.124,'origin_lon':-92.4105},start_box=[44,100,65,121]))
cues=[]
for t in range(120):
 world.step()
 lat,lon=world.pasture.to_latlon_e7(world.herd.x,world.herd.y)
 r=fix(float(lat[0])/1e7,float(lon[0])/1e7,world.now,(t+1)*1000)
 if r['cue']:cues.append((t+1,r['kind'],r['duration_ms']))
 world.audio([0] if r['cue'] else [])  # no goal/position inputs from the firmware
assert r['version']==57 and world.elapsed_s==120
print(json.dumps({'world_seconds':world.elapsed_s,'actual_firmware_version':r['version'],
 'audio_commands':len(cues),'duration_ms':sorted({c[2] for c in cues}),
 'rust_executed':False,'physical_board_executed':False,'audio_mapping':'boolean mechanical smoke only'}))
```

Observed: version 57; warning 2730 Hz / volume 2 / 300 ms; outside audio 1000 Hz / volume 4 / 300 ms; tamper rejected; reboot retained version 57. World smoke: 120 seconds, zero audio commands. No claim of peer-specific animal realism follows.
