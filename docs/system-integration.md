# System integration: how the pieces work together (2026-11-26)

> **Status: PROPOSED (Claude, 2026-11-26).** Nothing here is an owner decision unless it points to a CHOSEN (owner) row in
> `decisions.md`. The specs cover each piece (firmware, protocol, data model, pulse board). This doc covers the joins
> between them: interfaces, timing, power, data flows and what happens when something fails.
> Tags: **DOC** / **REP** / **INF** as elsewhere.

## 1. The whole system on one page
```
COLLAR (per animal)                                   BASE (per ranch)                 SERVER (self-host or hosted)
┌───────────────────────────────────────────┐        ┌──────────────────────────┐     ┌──────────────────────────────┐
│ Brain board: nRF52840 + SX1262 + GPS      │ LoRa   │ Base radio (same board,  │ USB │ ingest -> Postgres/PostGIS   │
│  - fence engine, cue state machine        │◄──────►│ base mode): keys, ACKs,  │◄───►│  -> API -> app               │
│  - power policy, logging, radio slots     │ 915MHz │ per-collar downlink queue│     │ jobs (heat maps, welfare)    │
│ Pulse board: ARM/FIRE in, VCAP out        │        │ Raspberry Pi 4: logic,   │     │ alerts -> ntfy -> phones     │
│ Buzzer, accelerometer, 18650, solar       │        │ buffer, sync             │     │ fence editor, provisioning   │
└───────────────────────────────────────────┘        └──────────────────────────┘     └──────────────────────────────┘
      ▲ optional solar repeater (same board) between collar and base
```
**The one rule that shapes everything:** the collar is complete on its own. With the base, the server or the internet
gone, every collar still fences, cues, logs and queues its alerts. Everything upstream adds visibility and control,
never safety.

## 2. Inside the collar: the interfaces
| Interface | Signals | Contract |
|---|---|---|
| Brain ↔ pulse board | VBAT, GND, ARM, FIRE, VCAP (5 wires, `hardware/stimulus/pinmap.csv`) | ARM = hardware-timer square wave (~10 kHz). FIRE = one edge. VCAP = analog, read before and after each pulse. Board has no firmware |
| Brain ↔ buzzer | 1 PWM pin | Rising-pitch scale driven by the cue state machine |
| Brain ↔ accelerometer | I²C + 1 interrupt | Motion wake; rest/graze/walk windows |
| Brain ↔ cell + solar | Brain board's own charger | Temperature gates on charging (firmware-spec §7) |
| **Pin budget to check** | ARM (timer PWM), FIRE, VCAP (ADC), buzzer (PWM), I²C ×2, accel INT = 7 pins, **8 with the cell NTC** (firmware/docs/hardware-architecture.md §3-4) | Confirm the chosen board exposes 7 usable pins (Wio Lite: Grove ports + pads, **not checked**) before buying a batch |

**Power sharing.** The pulse board charges straight from VBAT at up to ~1 A for a fraction of a second (INF). A sagging
cell must never brown out the brain mid-sequence. Proposed:
- ARM only when the cell is above the low-battery cutoff (already a SAFE condition).
- A bulk cap and input current limit on the pulse board, so VBAT droop during charging stays under ~0.2 V (bench-measure).
- A brown-out on the brain stops the ARM wave, which disarms the pulse board by design (Rule 2). The failure is safe.

## 3. Collar timing: who gets the CPU, GPS and radio when
Priority, highest first:
1. **Cue state machine + pulse sequence.** Never waits for anything below it.
2. **GPS** at the rate the power policy sets (1 Hz near a fence).
3. **Logging** (flash writes are short and can't block the cue).
4. **Radio**: scheduled uplink slots, the downlink window after each, alerts with backoff.

Rules where they meet (PROPOSED):
- **No radio TX while ARM or FIRE is active.** It keeps RF and HV noise apart, and the cue never waits on the radio.
  An uplink slot that lands in a cue is skipped; alerts queue (EVENT queue, firmware-spec §8b).
- **GPS stays on through a pulse.** The first fix after a FIRE is checked for a jump. If it's implausible, it's ignored
  for heading (HV interference, research §9.3).
- **The fence switch (`active_from`) happens between fixes**, never mid-cue. If a cue is running at switch time,
  it finishes against the old fence and then switches.

## 4. Data flows end to end
### 4.1 Routine status (every ~10 min)
Collar slot → (repeater) → base radio (decrypt, ACK) → Pi → buffer → server ingest → tables → app map.
The Pi buffers everything while the internet is down and syncs in order when it's back (store-and-forward, #18).

### 4.2 Escape alert (the one that matters at 2 am)
```
collar: ESCAPED -> EVENT queued in flash -> sent at once (random backoff, retries) -> kept until ACKed
base:   ACK -> Pi -> alert rule -> ntfy push to phones
target: phone buzzes within ~1 min while the animal is in radio range (INF; measure in T5)
out of range: the event waits on the collar and goes out at the next contact, with its original GPS timestamp
```

### 4.3 Moving a fence
```
app: draw -> server validates (data-model "Fence validation") -> version N, active_from = now + lead time
server -> Pi -> base radio queue per collar -> burst download after each collar's next uplink
collar: chunks -> CRC -> pending slot -> ACK version N -> switches itself at active_from
server: per-collar state (target vs acked); warns if any collar hasn't acked before active_from
```
**Lead time proposal:** at least two report intervals (~20 min at 10 min reporting), so every collar has two chances to
pull the fence. A collar that misses it keeps the old fence: the app shows it as "behind" and the animal is still fenced,
just by the old line.

### 4.4 Provisioning a new collar
USB cable to a laptop or the Pi, using a provisioning tool (`tools/`). It writes collar ID registration, the per-collar
key, the species variant and the base ID, records the board's measured C_STORE (for accurate levels), and registers
the collar in the server. Done once per collar, at the bench.

### 4.5 Logs and firmware
- Full logs: bulk pull when the link is strong (LOG_REQUEST) or over BLE at the barn.
- Firmware: USB now; BLE at the barn later. Never over LoRa (firmware-spec §10).

## 5. Where the server runs (the biggest open architecture question)
| Option | For | Against |
|---|---|---|
| **A. Everything on the Pi 4 at the ranch** (same Docker Compose stack) | Works with the internet down, phone on home Wi-Fi sees the map, no hosting cost, simplest for personal/friends use | Pi SD-card wear (use an SSD); remote access needs a tunnel; the Pi is a single box to back up |
| B. Pi as relay + cloud server | Access from anywhere, closer to the hosted product | Monthly cost; map and alerts depend on the internet; two places to run |
| C. Both: Pi runs the stack, syncs to a hosted copy | Best of both | Sync is the hard part; later work |

**Owner (2026-11-26): "Either pi or server. It don't matter."** So the stack must run unchanged on either: same
Docker Compose, no Pi-only or cloud-only dependencies; engine design and Pi performance targets in server/docs/backend-engine.md (a requirement that follows from the owner's answer). Claude's
default for the first deployment: the Pi 4 on hand (no hosting cost).

**Owner (2026-11-26): on Starlink you can't port-forward, and users need a forward-facing app.** Confirmed: Starlink's
own routers support no port forwarding for IPv4 or IPv6, and Residential/Roam IPv4 sits behind CGNAT. Public IPv4 only
on some Priority plans (**DOC** Starlink support; **REP** guides). LTE backhaul is usually CGNAT too (INF). So:

**Rule (PROPOSED): the base never accepts inbound connections. Every link from the ranch is outbound.**

| Mode | How the app is reached | When |
|---|---|---|
| **Cloud front (default, PROPOSED)** | The engine runs on any small server/VPS. The Pi runs a **base agent**: serial in, batches up over HTTPS, and holds one outbound WebSocket (or long-poll) open to receive downlinks (fence moves, config). Resumable with sequence numbers; buffers while offline | Normal use, and the hosted product |
| Ranch-local + outbound tunnel | The full engine on the Pi, exposed through Cloudflare Tunnel or WireGuard to a VPS (both outbound) | Self-hosters who want no cloud server |
| Ranch-local, LAN only | Phone on the ranch Wi-Fi | Internet down; still works in both modes above if the Pi keeps a local copy (later) |

Because collars fence on their own, losing the internet in cloud-front mode only costs visibility and remote control,
never containment. The engine still has to run fast on a Pi (backend-engine.md) for the self-host mode.

~~**Recommendation: A now, C later.**~~ Superseded 2026-11-26 by the outbound-only rule and the cloud-front default above.
Kept for history: **Recommendation: A now, C later.** The same Compose stack runs on the Pi for personal use. The hosted service
(decision #8) is the same stack on a server, with Pi-to-cloud sync added when there are paying users. Remote access
for A: a tunnel (e.g. Tailscale or Cloudflare Tunnel, INF) instead of opening ports. Alerts still need the internet to
reach a phone that's off the ranch Wi-Fi.

## 6. Failure modes, end to end
| What fails | Collars | Data | Alerts |
|---|---|---|---|
| Internet | Unaffected | Pi buffers, syncs later | On-ranch Wi-Fi phones only (option A) |
| Pi / base down | Unaffected; events queue on collars | Gap, filled from collar queues on reconnect | None until back; the server raises "base offline" if hosted |
| Repeater down | Collars beyond it lose the link; still fence | Queued on collars | Delayed |
| Collar radio dead | Still fences and cues | That collar goes dark | Server raises "collar silent > N intervals" |
| Collar GPS bad | SAFE (no pulse); audio optional | Flags in STATUS | GPS_LOST event |
| Low battery | SAFE below cutoff | LOW_BATT | Alert |
| Pulse board fault (uncommanded discharge, OV, misfire) | Stim latched off, audio still works | FAULT event | Alert; needs service |
| Fence never reached a collar | Old fence stays active | "Behind" in the app | Warning before active_from |

## 7. Open questions for the owner (only the ones that change the build)
1. ~~Where the server runs first~~: owner doesn't mind (2026-11-26). Design for both; first deployment on the Pi.
2. Report interval to design around: 10 min (current default) or something else. It drives battery, airtime and how
   fresh the map is.
