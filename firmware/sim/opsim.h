/* C ABI of the herd simulator (sim/docs/simulator.md, tier A). The firmware core runs unchanged against a simulated
 * HAL; this library adds the physics the Python world doesn't own: pulse board, power, radio medium, base radio.
 * Keep these structs in sync with sim/opsim/native.py. */
#ifndef OPSIM_H
#define OPSIM_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
  int32_t lat_e7, lon_e7;  /* GNSS-reported position (with error) */
  float hdop;
  uint8_t sats, valid, moving, reboot; /* moving: IMU sees motion; reboot: reset the collar this step */
  float speed_mps, course_deg;         /* GNSS Doppler (with error) */
  float x_m, y_m;                      /* true position, metres from the base, for the radio model */
  float solar_ma;                      /* charge current from the panel this step */
  float temp_c;
  float leak_ma;                       /* extra drain of a failing cell (E3 fault), mA */
} OpSimInput;

typedef struct {
  uint8_t state, zone, gnss_on, safe;
  uint16_t buzzer_hz, fence_version;
  uint16_t event_id;
  uint8_t evq, heading_out, stationary, pending, stim_fault, pad;
  uint32_t pulses, audio_cues, uplinks, stim_faults, misfires, topups, events_dropped;
  float margin_m, out_x, out_y;
  float soc, mah_used, mah_solar, vcap;
  uint32_t withheld[8];                /* due pulses not given, by first blocking gate (op::Withheld) */
} OpSimOutput;

typedef struct {
  uint32_t collar;      /* index */
  uint32_t pad0;
  uint64_t t_ms;        /* sim clock */
  float v_before, energy_j;
  uint32_t audio_ms;    /* continuous buzzer time before this pulse, since the previous pulse */
  uint8_t commanded;    /* 0 = uncommanded discharge */
  uint8_t state, zone, pulses_in_event;
  uint16_t event_id, pad1;
  uint8_t heading_out, stationary, homing, audio_scale_s; /* homing: a way-home pulse (#112), which a short beep may precede;
                                                         audio_scale_s: the warning length the collar was running (its default until the ranch config arrives) */
} OpSimPulse;

typedef struct {
  uint64_t now_ms;
  uint32_t up_tx, up_rx_ok, up_lost_range, up_lost_collision, up_lost_base_busy;
  uint32_t down_tx, down_rx_ok, down_lost_range, down_lost_closed;
  uint32_t base_rx_bad_auth, base_rx_replay;
  double airtime_ms_up, airtime_ms_down;
  uint32_t down_lost_collision, down_lost_busy;
} OpSimStats;

/* Physical battery state is separate from firmware flash and survives a worker/CPU restart. */
typedef struct { double soc, mah_used, mah_solar, stim_j, soc_origin; } OpSimBattery;
int opsim_battery_export(void* h, uint32_t idx, OpSimBattery* out);
int opsim_battery_import(void* h, uint32_t idx, const OpSimBattery* saved);

void* opsim_create(uint32_t n_collars, uint64_t seed, uint32_t t0_unix, uint16_t net, const uint8_t ranch_key[16]);
void opsim_destroy(void* h);
/* Restart the base radio: all its RAM state is lost. */
void opsim_base_reboot(void* h);
/* Parameter by name (radio, power, pulse board, timing); returns 0 if unknown. */
int opsim_set_param(void* h, const char* name, double value);
/* Collar flash, so a run can be resumed like a real herd that kept its memory: repeated [key u8][len u16][bytes].
 * export returns the bytes written (0 if buf is too small or there is no collar). import takes effect at the next
 * opsim_collar_init of that index. */
uint32_t opsim_nv_export(void* h, uint32_t idx, uint8_t* buf, uint32_t max);
void opsim_nv_import(void* h, uint32_t idx, const uint8_t* buf, uint32_t n);
void opsim_collar_init(void* h, uint32_t idx, uint32_t collar_id, uint8_t species, uint32_t cap_nf);
/* Inject a pulse-board fault: kind 1 = dead SCR, 2 = spontaneous discharge now, 3 = ARM stuck on, 0 = clear. */
/* The collar at idx dies (sandbox drill): it never wakes, sends or cues again; its last outputs stay, sound off.
 * opsim_collar_init on the same index fits a fresh collar (a spare) in its place. */
void opsim_collar_kill(void* h, uint32_t idx);
void opsim_inject(void* h, uint32_t idx, int kind);
void opsim_step(void* h, uint32_t dt_ms, const OpSimInput* in, OpSimOutput* out);
int opsim_pop_pulse(void* h, OpSimPulse* p);
uint32_t opsim_usb_read(void* h, uint8_t* buf, uint32_t max);
void opsim_usb_write(void* h, const uint8_t* buf, uint32_t n);
void opsim_stats(void* h, OpSimStats* s);
/* lora_airtime_ms with the firmware's defaults (coding rate 4/5, preamble 8), for tools/airtime.py's check. */
uint32_t opsim_airtime_ms(uint32_t len, uint32_t sf, uint32_t bw_hz);
uint64_t opsim_now_ms(void* h);

#ifdef __cplusplus
}
#endif
#endif
