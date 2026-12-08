// The collar firmware core (WebAssembly, built by firmware/web/build.sh) behind a small JS class. Used by the walk page
// on a phone and by tools/walk_replay.mjs in Node, so a recorded walk replays through the same build.

export const STATES = ["idle", "warning", "pulsing", "escaped", "outside at start", "safe"];
export const SAFE_REASONS = { 1: "no fence", 2: "GPS not good enough", 4: "low battery", 8: "pulse board fault", 16: "too hot", 32: "watchdog" };

// The phone gives an accuracy radius (metres, ~68 %), not HDOP and satellites. The collar wants HDOP <= 2 and 6+
// satellites before it will pulse (limits.hpp PULSE_HDOP_MAX, PULSE_SATS_MIN), and treats HDOP < 5 as a good fix.
// Mapping (an assumption, stated on the page): HDOP ~ accuracy / 2.5 m, so a phone at 5 m or better may pulse, 12.5 m
// or worse is a bad fix. Satellites: 9 when accuracy <= 10 m, else 5.
export function phoneFixQuality(accuracyM) {
  const hdop = Math.max(0.6, accuracyM / 2.5);
  return { hdop, sats: accuracyM <= 10 ? 9 : 5 };
}

export async function loadCollar(wasmBytes) {
  const env = { sin: Math.sin, cos: Math.cos, atan2: Math.atan2 };
  const { instance } = await WebAssembly.instantiate(wasmBytes, { env });
  const x = instance.exports;
  x.__wasm_call_ctors();
  return new Collar(x);
}

export class Collar {
  constructor(x) {
    this.x = x;
    this.nextWake = 0;
  }
  setFence(points, { version = 1, zoneM = 10 } = {}) {
    // points: [[lat, lon], ...] in degrees, the inclusion ring.
    this.x.wf_fence_clear();
    for (const [lat, lon] of points) this.x.wf_fence_add(Math.round(lat * 1e7), Math.round(lon * 1e7));
    return this.x.wf_fence_commit(version, Math.round(zoneM * 10)) > 0;
  }
  boot(nowMs, { species = 1, motionMode = 0 } = {}) {
    this.x.wf_boot(nowMs, species, motionMode);
    this.nextWake = this.x.wf_wake(nowMs);
  }
  fix(nowMs, f) {
    // f: { lat, lon, accuracy, speed, heading, timeS }
    const q = phoneFixQuality(f.accuracy);
    this.x.wf_fix(nowMs, f.timeS >>> 0, Math.round(f.lat * 1e7), Math.round(f.lon * 1e7), q.hdop, q.sats,
      f.speed ?? 0, f.heading ?? 0);
    this.run(nowMs);
  }
  motion() { this.x.wf_motion(); }
  // Wake the firmware every time it asked to be woken up to nowMs, in order, and once at nowMs.
  run(nowMs) {
    let guard = 0;
    while (this.nextWake < nowMs && guard++ < 10000) this.nextWake = this.x.wf_wake(this.nextWake);
    this.nextWake = this.x.wf_wake(nowMs);
    return this.nextWake;
  }
  read() {
    const x = this.x;
    const margin = x.wf_margin_m();
    return {
      state: STATES[x.wf_state()] ?? String(x.wf_state()),
      stateCode: x.wf_state(),
      zone: x.wf_zone(),
      buzzerHz: x.wf_buzzer_hz(),
      gnssOn: !!x.wf_gnss_on(),
      safeReason: x.wf_safe_reason(),
      fenceVersion: x.wf_fence_version(),
      marginM: margin > 1e8 ? null : margin,
      headingOut: !!x.wf_heading_out(),
      stationary: !!x.wf_stationary(),
      speed: x.wf_speed(),
      pulses: x.wf_pulses(),
      audioCues: x.wf_audio_cues(),
      eventId: x.wf_event_id(),
      lastPulseJ: x.wf_last_pulse_j(),
      stimFaults: x.wf_stim_faults(),
    };
  }
}

// Speed and course from two fixes, for phones that report neither (iOS Safari often gives null).
export function derivedMotion(prev, cur) {
  if (!prev) return { speed: 0, heading: 0 };
  const dt = (cur.t - prev.t) / 1000;
  if (dt <= 0) return { speed: 0, heading: 0 };
  const R = 6371008.8, rad = Math.PI / 180;
  const dy = (cur.lat - prev.lat) * rad * R;
  const dx = (cur.lon - prev.lon) * rad * R * Math.cos(((cur.lat + prev.lat) / 2) * rad);
  const heading = (Math.atan2(dx, dy) / rad + 360) % 360;
  return { speed: Math.hypot(dx, dy) / dt, heading };
}
