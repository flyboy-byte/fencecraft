// Hard limits: compile-time constants, never settable over the air (AGENTS.md core rules; firmware-spec §5).
// Values are PROPOSED (Claude, gap audit) and change only with the owner and a dated why in docs/decisions.md.
#pragma once
#include <cstdint>

namespace op::limits {

constexpr uint8_t PULSE_MAX_PER_EVENT = 2;     // zones 1 and 2 only (#31)
constexpr uint8_t PULSE_MAX_PER_DAY = 20;      // rolling 24 h, persisted (#35)
constexpr uint32_t PULSE_WINDOW_S = 86400;
constexpr uint16_t PULSE_MIN_INTERVAL_S = 5;
constexpr uint8_t ZONES_MAX = 3;               // zone 3 ends in ESCAPED, not a pulse
constexpr uint8_t AUDIO_MIN_S = 5;             // floors for OTA values (#30)
constexpr uint8_t AUDIO_MAX_S = 20;
constexpr uint16_t ZONE_MIN_DM = 50;           // 5 m
constexpr uint16_t ZONE_MAX_DM = 500;          // 50 m
constexpr uint8_t LEVEL_MAX = 3;               // level 0 = no pulse; levels map to energy below the hardware cap
constexpr uint8_t REPORT_MIN_MIN = 1, REPORT_MAX_MIN = 60;
constexpr uint8_t FIX_MIN_MIN = 1, FIX_MAX_MIN = 30;

// Fix quality needed before any pulse (firmware-spec §6).
constexpr float PULSE_HDOP_MAX = 2.0f;
constexpr uint8_t PULSE_SATS_MIN = 6;
constexpr uint32_t PULSE_FIX_AGE_MAX_MS = 5000;

// Heading filter (#32).
constexpr float MOVING_SPEED_MPS = 0.3f;
constexpr float OUTWARD_FRACTION = 0.5f;
constexpr uint32_t STATIONARY_MS = 10000;
constexpr uint8_t HEADING_CONFIRM_FIXES = 2;
// Track strategy (#54, under test): defaults; the sim sweeps window and distance.
constexpr uint32_t TRACK_WINDOW_MS = 45000;
constexpr float TRACK_DIST_M = 3.0f;
constexpr uint32_t TRACK_SHORT_MS = 10000;
constexpr float TRACK_BACK_M = 0.5f;
// The window's mean Doppler velocity outward must be at least this share of the track's outward speed (O64, 2026-12-07,
// PROPOSED, Claude). 0.5 lets a cow creeping out at 0.07 m/s through 0.07 m/s Doppler noise pass easily (45 fixes average
// the noise to ~0.01 m/s) while drift with no real movement averages to ~0.
constexpr float TRACK_DOPPLER_FRACTION = 0.5f;
// Mean Doppler velocity outward over the last TRACK_SHORT_MS must be at least this: still going out now, not 30 s ago
// (PROPOSED, Claude, 2026-12-07). 10 fixes average 0.07 m/s noise to ~0.02, so a standing cow passes ~1 % of the time
// and a cow creeping out at 0.1 m/s nearly always.
constexpr float TRACK_NOW_MPS = 0.05f;
constexpr uint8_t DROP_STILL_MIN = 30;  // proposed simulator alert, independent of the cue loop
constexpr uint32_t MOTION_QUIET_MS = 3000;  // accelerometer still this long = stopped

// Escape and return.
constexpr uint8_t ESCAPE_ZONES = 3;            // more than 3 x zone width outside -> ESCAPED
constexpr float RETURN_MARGIN_M = 5.0f;        // back inside by this much to clear ESCAPED / OUTSIDE_ON_ACTIVATION
constexpr uint32_t EVENT_RESET_MS = 60000;     // calm this long (or back out of the zone) ends a cue event
// Guiding an escaped animal home (#112, owner 2026-12-07): while she is out and heading further away, sound and then a
// pulse, silent as soon as she turns back; at most PULSE_MAX_PER_EVENT pulses for the whole escape, under the daily cap.
// For this long after the escape, with the GPS on every second (PROPOSED, Claude).
constexpr uint32_t RETURN_GUIDE_MAX_MS = 30u * 60u * 1000u;
// The warnings are remembered across her turns (owner's description, 2026-12-07): after RETURN_SOUND_TURNS turns away
// that were sound only, the next one is a RETURN_TURN_MS beep and then the pulse. A turn counts once it has lasted
// RETURN_TURN_MS, so GPS jitter is not a turn. Walking straight off pulses at the end of the full rising tone.
constexpr uint8_t RETURN_SOUND_TURNS = 2;
constexpr uint32_t RETURN_TURN_MS = 3000;

// Stimulus energy ceilings per species variant, millijoules (hardware sets the real cap; firmware only goes lower).
constexpr uint16_t ENERGY_CEILING_MJ_SHEEP = 340;
constexpr uint16_t ENERGY_CEILING_MJ_CATTLE = 1000;  // owner 2026-12-08: 1 J stored (was 2000, 450); the cap value sets the rest
constexpr uint16_t LEVEL_ENERGY_MJ[LEVEL_MAX + 1] = {0, 250, 500, 1000};  // owner 2026-12-08 (was 100/200/300)

// Pulse sequencing (stimulus-scope §8, hardware/stimulus/archive/DESIGN-2026-12-08.md §4).
constexpr uint32_t GPS_STALE_CONT_MS = 30000;        // no good fix this long while the fence needs 1 Hz
constexpr uint32_t STILL_FIX_MS = 120000;  // gnss_mode 2: fix interval while she is still
constexpr float STILL_ACTIVITY = 0.10f;    // and still means movement in under this share of recent seconds
constexpr uint8_t STILL_WAKE_S = 6;         // this many moving seconds in a row end it at once
constexpr uint32_t GPS_IDLE_INTERVAL_MS = 15u * 60000u;  // fix interval when still or low on battery
constexpr uint32_t GPS_STALE_MARGIN_MS = 120000;     // grace past the longest scheduled gap
constexpr uint32_t ARM_LEAD_MS = 2000;         // ARM starts this long before the audio scale ends
constexpr uint32_t CHARGE_TIMEOUT_MS = 3000;
// Charge-rise rule (2026-12-08, hardware/stimulus/CANDIDATE.md): a shorted output SCR or store holds V_CAP near 0 V
// while the charger runs (sim/system.py T8: 0 V for candidate A; DC-coupled options leak DC through the animal until
// this fires). A normal charge of the candidate's 16.8 uF passed ~150 V by 300 ms (sim; the store is 15 uF since #121 and charges faster), so 50 V leaves margin for a
// cold, low cell. Judged only on a charge that started below the threshold.
constexpr uint32_t CHARGE_RISE_MS = 300;
constexpr uint32_t CHARGE_RISE_MIN_MV = 50000;
constexpr uint32_t ARM_OFF_SETTLE_MS = 80;     // wait after ARM stops before FIRE (CHG node decays, interlock opens)
constexpr uint32_t OVERSHOOT_DRAIN_MS = 600;   // longest wait for an overshoot to drain into band before FAULT
constexpr uint32_t FIRE_GRACE_MS = 1500;       // scale ended but still charging: wait this long, then skip the pulse
constexpr float UNCOMMANDED_FRACTION = 0.3f;   // V_CAP fell below this fraction of the last reading with no FIRE
constexpr uint32_t FIRE_CHECK_MS = 50;
// HIT rise that counts as current through the electrodes (an observation, not a safety limit). PROPOSED (Claude,
// 2026-12-11): v1's 0.1 ohm shunt gives ~0.44 V peak at HIT after the BAT54 (Codex CP2, 2026-12-11, sim;
// hardware/stimulus STATE P15); 150 mV sits well under that and over ADC noise. Set from bring-up readings once a board exists.
constexpr uint32_t HIT_SEEN_MIN_MV = 150;
constexpr uint16_t VCAP_BAND_MV = 15000;       // V_CAP must be within this of target at FIRE (15 V)
constexpr uint16_t VCAP_DROP_MV = 50000;       // V_CAP must fall at least this much after FIRE
constexpr uint32_t VCAP_IDLE_MAX_MV = 30000;   // above this while idle for VCAP_IDLE_HIGH_MS -> FAULT
constexpr uint32_t VCAP_IDLE_HIGH_MS = 2000;

// Power (firmware-spec §7).
constexpr uint8_t BATT_LOW_PCT = 20, BATT_CRIT_PCT = 10, BATT_PULSE_MIN_PCT = 15;
constexpr uint8_t BATT_CRIT_CLEAR_PCT = 13;  // leave low-battery SAFE only from here, so it can't flap
constexpr int8_t BATT_SAFE_TEMP_C = 60;

}  // namespace op::limits
