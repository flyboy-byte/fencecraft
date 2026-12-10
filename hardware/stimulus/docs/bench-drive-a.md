# Bench drive for pulse board A (ESP32 sketch)

Bench only, not for animals. Written 2026-12-09 for round 3's R3-2 (no bench drive existed). **Compiled** with
arduino-cli for `esp32:esp32:esp32` (core 3.3.11); **never run on a board.** PROPOSED (Claude): an ESP32 dev board
because its Arduino core is already on this laptop; any 3.3 V microcontroller with a hardware PWM and an ADC works.

## What it does
- **ARM: 40 kHz, 1.71 µs high** (LEDC, 10 bits, duty 70/1024). Checked against `sim/charger.py` `f_sched`
  (2026-12-09): the slowest core reset is at 0 V store, 22.5 µs at a 3.0 V cell, under the 25 µs period; the time to
  the 0.8 A cut is 1.10-1.55 µs over a 4.2-3.0 V cell, under 1.71 µs, so the cut ends every cycle down to a 2.73 V cell.
- **Stops ARM at VCAP 1.12 V** (150 V; R27 82.5 kΩ since 2026-12-09), for stage 1. A convenience, not a safety device: the board's OV cut (333 V)
  is the limit. The ESP32 ADC reads within about 3-5 % with this ~100 kΩ source (INF; round 4 R4-3 corrected an
  optimistic 2-3 %), so about 143-157 V; read VCAP with the meter too. At 11 dB it saturates near 3.1 V; the OV cut now reads 2.36-2.63 V,
  so the sketch can follow stage 2 to the cut, but **stage 2 values still come from the meter** (the ADC's 3-5 %). It also stops everything if VCAP passes 1.24 V (~166 V) outside `FULL`.
- **Before first use, check ARM with the meter** (Hz and duty modes on J2 "3 ARM"): 40 kHz, about 7 %. Never run on a board yet.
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
| `t` | Charge to VCAP 1.12 V and stop; prints the time | T4, T7 |
| `p` | As `t`, then 50 ms later one FIRE edge (1 ms high) | T5 |
| `F` | FIRE level toggle (high stays high) | T6 (`F`, then `t`); T9 (`t`, then `F` mid-charge) |
| `h` | Hold about 0.82 V (110 V): ARM runs below 0.84 V and never rests more than 50 ms | T8 |
| `FULL` | ARM 60 s with no stop | T4★ (stage 2, after coating) |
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
// Serial 115200, each command then Enter: t charge to 1.12 V and stop | p charge, stop, 50 ms, one FIRE edge | F FIRE level toggle
//   H / L / O  ARM held high / low / open | h hold about 0.82 V (for T8) | x stop all | FULL then Enter: 60 s, no stop
// ARM is 40 kHz, 1.7 us high (../archive/rev-a/bringup-a.md "Drive"). The 1.12 V stop is a convenience, not a safety device:
// the board's own OV cut (333 V) is the limit. ADC error about 2-3 %: check VCAP with the meter.

const int PIN_ARM = 25, PIN_FIRE = 26, PIN_VCAP = 35, PIN_VBAT = 34;
const uint32_t ARM_HZ = 40000;
const uint8_t ARM_BITS = 10;                         // 40 kHz x 1024 = 41 MHz, inside the 80 MHz LEDC clock
const uint32_t ARM_DUTY = 70;                        // 70 / 1024 x 25 us = 1.71 us high
const float STOP_V = 1.12, HOLD_LO = 0.81, HOLD_HI = 0.84, CEIL_V = 1.24, VBAT_LOST = 2.5;   // R27 82.5k: store = 133.8 x VCAP

enum Mode { IDLE, CHARGE, CHARGE_FIRE, HOLD, FULL, HELD };
Mode mode = IDLE;
bool armOn = false, fireHigh = false;
uint32_t t0 = 0, lastPrint = 0, offSince = 0;
String line;

float vcap() { uint32_t s = 0; for (int i = 0; i < 8; i++) s += analogReadMilliVolts(PIN_VCAP); return s / 8000.0; }
float vbat() { return 2.0 * analogReadMilliVolts(PIN_VBAT) / 1000.0; }

void armStart() { if (!armOn) { ledcAttach(PIN_ARM, ARM_HZ, ARM_BITS); ledcWrite(PIN_ARM, ARM_DUTY); armOn = true; } }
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
  if (vbat() < VBAT_LOST) { Serial.println("no battery on J3: refused"); return; }
  if (c == "t" || c == "p") { mode = c == "t" ? CHARGE : CHARGE_FIRE; t0 = millis(); armStart(); }
  else if (c == "h") { mode = HOLD; t0 = millis(); armStart(); }
  else if (c == "H" || c == "L" || c == "O") { mode = HELD; armLevel(c == "H" ? 1 : c == "L" ? 0 : -1); }
  else if (c == "F") { fireHigh = !fireHigh; digitalWrite(PIN_FIRE, fireHigh); }
  else if (c == "FULL") { Serial.println("STAGE 2 ONLY (after coating): ARM 60 s with no stop"); mode = FULL; t0 = millis(); armStart(); }
  else { Serial.println("?"); return; }
  Serial.printf("> %s\n", c.c_str());
}

void loop() {
  // T8: the collar MCU dies with its battery, so the drive must too. Checked every pass of the loop.
  if (mode != IDLE && vbat() < VBAT_LOST) stopAll("battery lost (VBAT < 2.5 V): ARM and FIRE low");
  float v = vcap();
  if (mode == CHARGE || mode == CHARGE_FIRE) {
    if (v >= STOP_V) {
      armStop();
      Serial.printf("reached %.3f V (~%.0f V store) in %.1f s\n", v, v * 133.8, (millis() - t0) / 1000.0);
      if (mode == CHARGE_FIRE) { delay(50); fireEdge(); Serial.println("FIRE edge sent 50 ms after ARM stopped"); }
      mode = IDLE;
    }
  } else if (mode == HOLD) {                         // below 0.84 V run ARM; above it rest, but never more than 50 ms
    if (armOn && v >= HOLD_HI) armStop();            // (the dump would start after ~0.2 s without ARM)
    else if (!armOn && (v < HOLD_LO || millis() - offSince > 50)) armStart();
  } else if (mode == FULL && millis() - t0 > 60000) { armStop(); mode = IDLE; Serial.println("FULL: 60 s done, ARM stopped"); }
  if (mode != FULL && armOn && v > CEIL_V) stopAll("VCAP above 1.24 V outside FULL");
  if (millis() - lastPrint >= 100) { lastPrint = millis(); Serial.printf("VCAP %.3f V (~%.0f V)  VBAT %.2f V  ARM %s  FIRE %d\n",
                                     v, v * 133.8, vbat(), armOn ? "run" : "stop", fireHigh); }
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { if (line.length()) command(line); line = ""; }
    else if (line.length() < 8) line += ch;
  }
}
```
