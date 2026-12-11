# Bench drive for pulse board A (ESP32 sketch)

**RETIRED 2026-12-11 (owner):** bring-up runs on a Wio Tracker L1 with the collar firmware instead (`bringup-v1.md`), so
it tests the code the cows get. Kept as history.

Bench only, not for animals. Written 2026-12-09 for round 3's R3-2 (no bench drive existed). **Compiled** with
arduino-cli for `esp32:esp32:esp32` (core 3.3.11); **never run on a board.** PROPOSED (Claude): an ESP32 dev board
because its Arduino core is already on this laptop; any 3.3 V microcontroller with a hardware PWM and an ADC works.

## What it does
- **ARM: 40 kHz, 1.71 µs high** (LEDC, 10 bits, duty 70/1024). Checked against `sim/charger.py` `f_sched`
  (2026-12-09): the slowest core reset is at 0 V store, 22.5 µs at a 3.0 V cell, under the 25 µs period; the time to
  the 0.8 A cut is 1.10-1.55 µs over a 4.2-3.0 V cell, under 1.71 µs, so the cut ends every cycle down to a 2.73 V cell.
- **Stops ARM at VCAP 1.05 V** (140 V nominal, ≤ 150 V with the ADC up to 5 % low, Codex BP4; R27 82.5 kΩ since 2026-12-09), for stage 1; stops ARM too if VCAP hasn't risen 0.10 V in 2 s or isn't at the stop in 20 s (a shorted or loose VCAP lead, BP3). `p` is refused while FIRE is high (BP1). After `p` it prints VCAP 30 ms after the edge, after `t` VCAP 80 ms after ARM stops (BP2). A convenience, not a safety device: the board's OV cut (333 V)
  is the limit. The ESP32 ADC reads within about 3-5 % with this ~100 kΩ source (INF; round 4 R4-3 corrected an
  optimistic 2-3 %), so about 143-157 V; read VCAP with the meter too. At 11 dB it saturates near 3.1 V; the OV cut now reads 2.36-2.63 V,
  so the sketch can follow stage 2 to the cut, but **stage 2 values still come from the meter** (the ADC's 3-5 %). It also stops everything if VCAP passes 1.15 V (~154 V) outside `FULL`.
- **Before first use, check ARM with the meter** (Hz and duty modes on J2 "3 ARM"), battery off J3, command `a`: 40 kHz, about 7 %. Never run on a board yet. (Until 2026-12-11 the plan said to use `t` here, which the sketch refuses without a battery: PM-2.)
- **FULL (stage 2) follows the firmware's ARM schedule** (`sim/charger.py` `f_sched`, LEDC re-set in 5 kHz steps from VCAP and VBAT). At the fixed 40 kHz the store settles near ~265 V against the board's own dividers and lamp (1.88 MΩ, ~50 mW near 300 V), short of the OV cut (sim, `audit/FINDINGS-B-premortem-claude-2026-12-11.md` PM-1).
- **Drops ARM and FIRE when the battery goes** (VBAT on J2 under 2.5 V), as the collar's MCU would: it runs from
  the same cell. That is what T8 needs (round 3 R3-1: with the drive still running, the ARM pump keeps the dump held
  off and a good board fails). It sees the pull only once the charger loads the rail (C1-C3 hold it otherwise), so
  in T8 also type `x` as the battery comes off (round 4 R4-1).

## Wiring (J2 terminal numbers and labels on the silkscreen)
| J2 terminal | ESP32 dev board |
| --- | --- |
| 2 GND | GND |
| 3 ARM | GPIO25 |
| 4 FIRE | GPIO26 |
| 5 VCAP | GPIO35 (direct: 0-3.30 V at the 442 V fault ceiling) |
| 1 VBAT | 1 MΩ to GPIO34; from GPIO34 to GND another 1 MΩ and 10 nF (reads VBAT / 2; adds 1.9 µA to T2's reading) |

Power the ESP32 from a laptop's USB, **the laptop on its own battery, charger unplugged**: board GND then goes to
the laptop and nowhere else (INF: this keeps the store from being tied to mains earth through the laptop charger).
Leave J2 "6 HIT" unconnected; nothing is on S2/E2 in these tests.

## Commands (serial monitor, 115200 baud, each one then Enter)
| Command | Does | For test |
| --- | --- | --- |
| `H` / `L` / `O` | ARM held high / low / open (input) | T3 |
| `t` | Charge to VCAP 1.05 V and stop; prints the time and VCAP 80 ms after the stop | T4, T6, T7 |
| `p` | As `t`, then 50 ms later one FIRE edge (1 ms high); prints VCAP 30 ms after the edge. Refused while FIRE is high | T5 |
| `F` | FIRE level toggle (high stays high) | T6 (`F`, then `t`); T9 (`t`, then `F` mid-charge) |
| `h` | Hold about 0.82 V (110 V): ARM runs below 0.84 V and never rests more than 50 ms | T8 |
| `FULL` | ARM 60 s with no stop, at the collar firmware's schedule (~45 kHz at 0 V rising to ~500 kHz near 300 V; the fixed 40 kHz stalls near ~265 V, PM-1) | T4★ (stage 2, after coating) |
| `a` | ARM at 40 kHz for 10 s with the battery **off** J3 (refused with a battery on) | the meter check before the first charge |
| `x` | ARM and FIRE low | any time |

It prints VCAP (and the store volts, ×133.8), VBAT, ARM and FIRE every 100 ms.

## The sketch
```cpp
// Bench drive for Fencecraft pulse board A (bench only, not for animals). ESP32 dev board, Arduino core 3.x.
// Source of truth: hardware/stimulus/docs/bench-drive-a.md (this sketch is copied from there).
// Wiring (J2 on the board, terminal numbers on the silkscreen):
//   J2 "2 GND"  -> ESP32 GND
//   J2 "3 ARM"  -> GPIO25          J2 "4 FIRE" -> GPIO26
//   J2 "5 VCAP" -> GPIO35 (direct: 0-3.30 V at the 442 V fault ceiling)
//   J2 "1 VBAT" -> 1M -> GPIO34, and 1M + 10nF from GPIO34 to GND (reads VBAT/2)
// Serial 115200, each command then Enter: t charge to 1.05 V and stop | p charge, stop, 50 ms, one FIRE edge | F FIRE level toggle
//   H / L / O  ARM held high / low / open | h hold about 0.82 V (for T8) | x stop all | FULL then Enter: 60 s, no stop
// ARM is 40 kHz, 1.7 us high (../archive/rev-a/bringup-a.md "Drive"). The 1.05 V stop is a convenience, not a safety device:
// the board's own OV cut (333 V) is the limit. ADC error about 2-3 %: check VCAP with the meter.

const int PIN_ARM = 25, PIN_FIRE = 26, PIN_VCAP = 35, PIN_VBAT = 34;
const uint32_t ARM_HZ = 40000;
const uint8_t ARM_BITS = 10;                         // 40 kHz x 1024 = 41 MHz, inside the 80 MHz LEDC clock
const uint32_t ARM_DUTY = 70;                        // 70 / 1024 x 25 us = 1.71 us high
// Stage 1 stop 1.05 V = 140 V nominal: <= 150 V with the ADC up to 5 % low and the meter on J2 (Codex BP4, 2026-12-11; was
// 1.12 V, which a 5 % low ADC puts at ~158 V). CEIL_V is the second stop. R27 82.5k: store = 133.8 x VCAP.
const float STOP_V = 1.05, HOLD_LO = 0.81, HOLD_HI = 0.84, CEIL_V = 1.15, VBAT_LOST = 2.5;
// Stage 1 charge watchdog (Codex BP3): a VCAP lead shorted or off reads ~0 while the charger runs. At 40 kHz the store
// passes ~100 V (VCAP ~0.75 V) in 2 s and reaches 140 V in ~3-5 s (INF: ~74 mW gross from sim/charger.py, bleed ~10 mW),
// so: risen less than 0.10 V in 2 s, or not at the stop in 20 s, stops ARM. FULL has its own 60 s limit.
const float RISE_V = 0.10; const uint32_t RISE_MS = 2000, CHARGE_MAX_MS = 20000;
float vStart = 0; bool rose = false;

// FULL (stage 2) follows the collar firmware's schedule (sim/charger.py f_sched: boundary mode, 30 % margin): at a fixed
// 40 kHz the store settles near ~265 V against the board's own 1.88 Mohm of dividers and lamp, short of the 322-345 V OV cut
// (audit/FINDINGS-B-premortem-claude-2026-12-11.md PM-1). Stage 1 (t, p, h) keeps the checked 40 kHz.
const float LP = 5.8e-6, NT = 10.2, ILIM = 0.8, STORE_PER_V = 133.8;
uint32_t fullHz = 0;

enum Mode { IDLE, CHARGE, CHARGE_FIRE, HOLD, FULL, HELD, ARMTEST };
Mode mode = IDLE;
bool armOn = false, fireHigh = false;
uint32_t t0 = 0, lastPrint = 0, offSince = 0;
String line;

float vcap() { uint32_t s = 0; for (int i = 0; i < 8; i++) s += analogReadMilliVolts(PIN_VCAP); return s / 8000.0; }
float vbat() { return 2.0 * analogReadMilliVolts(PIN_VBAT) / 1000.0; }

void armStart() { if (!armOn) { ledcAttach(PIN_ARM, ARM_HZ, ARM_BITS); ledcWrite(PIN_ARM, ARM_DUTY); armOn = true; fullHz = 0; } }
// FULL only: frequency and high time for this store voltage and cell, as f_sched. Re-set only when the step changes.
void fullSchedule(float vstore, float vb) {
  if (vb < 2.7) vb = 2.7;
  float ton = LP * ILIM / vb;                                   // time to the 0.8 A cut
  float toff = LP * NT * ILIM / max(vstore + 0.8f, 3.0f);       // core reset into the store
  float width = 1.25 * ton + 0.1e-6;
  float period = max(width + 0.3e-6f, 1.3f * (ton + toff));
  uint32_t hz = (uint32_t)(1.0 / period) / 5000 * 5000;         // 5 kHz steps
  if (hz == fullHz || hz < 20000) return;
  uint8_t bits = hz > 78000 ? 7 : 10;                           // hz x 2^bits under the 80 MHz LEDC clock
  uint32_t duty = (uint32_t)(width * hz * (1 << bits) + 0.5);
  ledcChangeFrequency(PIN_ARM, hz, bits); ledcWrite(PIN_ARM, duty); fullHz = hz;
}
void armLevel(int level) {                           // -1 open, 0 low, 1 high
  if (armOn) { ledcDetach(PIN_ARM); armOn = false; }
  if (level < 0) pinMode(PIN_ARM, INPUT); else { pinMode(PIN_ARM, OUTPUT); digitalWrite(PIN_ARM, level); }
}
void armStop() { armLevel(0); offSince = millis(); }
void fireEdge() { digitalWrite(PIN_FIRE, HIGH); delay(1); digitalWrite(PIN_FIRE, LOW); fireHigh = false; }
void stopAll(const char *why) { armStop(); digitalWrite(PIN_FIRE, LOW); fireHigh = false; mode = IDLE; Serial.printf("STOP: %s\n", why); }

void setup() {
  pinMode(PIN_FIRE, OUTPUT); digitalWrite(PIN_FIRE, LOW);
  armLevel(0);
  analogSetPinAttenuation(PIN_VCAP, ADC_11db); analogSetPinAttenuation(PIN_VBAT, ADC_11db);
  Serial.begin(115200);
  Serial.println("bench drive A: t p F H L O h x FULL");
}

void command(const String &c) {
  if (c == "x") { stopAll("asked"); return; }
  if (c == "a") {                                    // ARM check for the meter, battery OFF only: nothing on the board can switch
    if (vbat() > 1.0) { Serial.println("a: take the battery off J3 first"); return; }
    mode = ARMTEST; t0 = millis(); armStart(); Serial.println("> a: ARM 40 kHz for 10 s, battery off; read Hz and duty on J2 3 ARM"); return;
  }
  if (vbat() < VBAT_LOST) { Serial.println("no battery on J3: refused"); return; }
  // p with FIRE already high (left by F) would print "FIRE edge sent" with no rising edge (Codex BP1)
  if (c == "p" && fireHigh) { Serial.println("p: FIRE is high (from F): type F to take it low first"); return; }
  if (c == "t" || c == "p") { mode = c == "t" ? CHARGE : CHARGE_FIRE; t0 = millis(); vStart = vcap(); rose = false; armStart(); }
  else if (c == "h") { mode = HOLD; t0 = millis(); vStart = vcap(); rose = false; armStart(); }
  else if (c == "H" || c == "L" || c == "O") { mode = HELD; armLevel(c == "H" ? 1 : c == "L" ? 0 : -1); }
  else if (c == "F") { fireHigh = !fireHigh; digitalWrite(PIN_FIRE, fireHigh); }
  else if (c == "FULL") { Serial.println("STAGE 2 ONLY (after coating): ARM 60 s with no stop"); mode = FULL; t0 = millis(); armStart(); }
  else { Serial.println("?"); return; }
  Serial.printf("> %s\n", c.c_str());
}

void loop() {
  // T8: the collar MCU dies with its battery, so the drive must too. Checked every pass of the loop.
  while (Serial.available()) {                       // commands first, so x always works
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { if (line.length()) command(line); line = ""; }
    else if (line.length() < 8) line += ch;
  }
  if (mode == ARMTEST) {                             // no battery by design: skip the battery-lost stop
    if (vbat() > 1.0) stopAll("battery appeared during a: stopped");
    else if (millis() - t0 > 10000) { armStop(); mode = IDLE; Serial.println("a: done"); }
    return;
  }
  if (mode != IDLE && vbat() < VBAT_LOST) stopAll("battery lost (VBAT < 2.5 V): ARM and FIRE low");
  float v = vcap();
  if (mode == FULL && armOn) fullSchedule(v * STORE_PER_V, vbat());
  if ((mode == CHARGE || mode == CHARGE_FIRE || mode == HOLD) && !rose) {
    if (v >= vStart + RISE_V) rose = true;
    else if (millis() - t0 > RISE_MS) { stopAll("VCAP not rising 2 s after ARM: check the VCAP lead and T1 (T4)"); return; }
  }
  if ((mode == CHARGE || mode == CHARGE_FIRE) && millis() - t0 > CHARGE_MAX_MS) { stopAll("not at the stop in 20 s"); return; }
  if (mode == CHARGE || mode == CHARGE_FIRE) {
    if (v >= STOP_V) {
      armStop();
      Serial.printf("reached %.3f V (~%.0f V store) in %.1f s\n", v, v * 133.8, (millis() - t0) / 1000.0);
      // The SCR's evidence is how fast the store falls, before the dump (starts ~0.14-0.25 s after ARM stops) could
      // explain it (Codex BP2): the 30 ms reading after FIRE, against t's 80 ms reading with no FIRE.
      if (mode == CHARGE_FIRE) {
        delay(50); fireEdge(); delay(30);
        float v30 = vcap();
        Serial.printf("FIRE edge sent 50 ms after ARM stopped; VCAP 30 ms later %.3f V: %s\n", v30,
                      v30 < 0.50 ? "fell fast, the SCR fired" : "did NOT fall fast: no pulse (the dump will empty it later)");
      } else {
        delay(80);
        Serial.printf("no FIRE: VCAP 80 ms after ARM stopped %.3f V (expect near %.2f V: nothing fired)\n", vcap(), STOP_V);
      }
      mode = IDLE;
    }
  } else if (mode == HOLD) {                         // below 0.84 V run ARM; above it rest, but never more than 50 ms
    if (armOn && v >= HOLD_HI) armStop();            // (the dump would start after ~0.2 s without ARM)
    else if (!armOn && (v < HOLD_LO || millis() - offSince > 50)) armStart();
  } else if (mode == FULL && millis() - t0 > 60000) { armStop(); mode = IDLE; Serial.println("FULL: 60 s done, ARM stopped"); }
  if (mode != FULL && armOn && v > CEIL_V) stopAll("VCAP above 1.15 V outside FULL");
  if (millis() - lastPrint >= 100) { lastPrint = millis(); Serial.printf("VCAP %.3f V (~%.0f V)  VBAT %.2f V  ARM %s  FIRE %d\n",
                                     v, v * 133.8, vbat(), armOn ? "run" : "stop", fireHigh); }
}
```
