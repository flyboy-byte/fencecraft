// JNI bridge: the Kotlin side calls the same wf_* entry points the walk page calls in collar.wasm
// (firmware/web/wasm_collar.cpp). One collar per process; every call comes from the service's one thread.
#include <jni.h>
#include <cstdint>

extern "C" {
void wf_fence_clear();
int wf_fence_add(int32_t lat_e7, int32_t lon_e7);
int wf_fence_commit(uint16_t version, uint16_t zone_width_dm);
void wf_boot(double now_ms, uint8_t species, uint8_t motion_mode);
void wf_fix(double now_ms, uint32_t time_s, int32_t lat_e7, int32_t lon_e7, float hdop, uint8_t sats, float speed_mps,
            float course_deg);
void wf_motion();
double wf_wake(double now_ms);
int wf_state();
int wf_zone();
int wf_buzzer_hz();
int wf_gnss_on();
int wf_safe_reason();
int wf_fence_version();
float wf_margin_m();
int wf_heading_out();
int wf_stationary();
float wf_speed();
int wf_pulses();
int wf_audio_cues();
int wf_event_id();
float wf_last_pulse_j();
float wf_vcap();
int wf_stim_faults();
}

#define FN(ret, name) extern "C" JNIEXPORT ret JNICALL Java_com_flyboybyte_fencecraft_collar_NativeCollar_##name

FN(void, fenceClear)(JNIEnv*, jobject) { wf_fence_clear(); }
FN(jint, fenceAdd)(JNIEnv*, jobject, jint lat, jint lon) { return wf_fence_add(lat, lon); }
FN(jint, fenceCommit)(JNIEnv*, jobject, jint version, jint zone_dm) {
  return wf_fence_commit(uint16_t(version), uint16_t(zone_dm));
}
FN(void, boot)(JNIEnv*, jobject, jdouble now, jint species, jint motion) {
  wf_boot(now, uint8_t(species), uint8_t(motion));
}
FN(void, fix)(JNIEnv*, jobject, jdouble now, jlong time_s, jint lat, jint lon, jfloat hdop, jint sats, jfloat speed,
              jfloat course) {
  wf_fix(now, uint32_t(time_s), lat, lon, hdop, uint8_t(sats), speed, course);
}
FN(void, motion)(JNIEnv*, jobject) { wf_motion(); }
FN(jdouble, wake)(JNIEnv*, jobject, jdouble now) { return wf_wake(now); }

// Everything the screen and the log need in one call, in the order NativeCollar.Reading reads it.
FN(jfloatArray, read)(JNIEnv* env, jobject) {
  const float v[16] = {float(wf_state()),     float(wf_zone()),        float(wf_buzzer_hz()),  float(wf_gnss_on()),
                       float(wf_safe_reason()), float(wf_fence_version()), wf_margin_m(),           float(wf_heading_out()),
                       float(wf_stationary()), wf_speed(),               float(wf_pulses()),      float(wf_audio_cues()),
                       float(wf_event_id()),   wf_last_pulse_j(),        wf_vcap(),               float(wf_stim_faults())};
  jfloatArray out = env->NewFloatArray(16);
  env->SetFloatArrayRegion(out, 0, 16, v);
  return out;
}
