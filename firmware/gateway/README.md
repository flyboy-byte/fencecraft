# Gateway base: an off-the-shelf LoRa gateway as the ranch base

**What it is.** `libopbase.so` is the base radio's logic (`op::BaseRadio`: ranch key, collar keys, replay guards,
counters, event ACKs, the collar's 1 s downlink window), built for a Linux host. `base/agent/gateway.py` drives it from
any SX1302/SX1303 LoRa gateway running the Semtech UDP packet forwarder. The base agent sees the same byte stream a
base-radio board would send over USB, so the engine and the agent don't change.

**Why (2026-12-07).** The plan had us build a base-radio board: a second nRF52840 + SX1262 on USB to a Pi. No firmware
for that board exists, and it would need its own enclosure, antenna, power and certification. Commercial gateways are
already FCC-certified and weatherproof, some with LTE, and cost less than our time. Same move as Walk the fence: the
core code was portable, so the hardware we needed was already on the market.

**Run it.** Point the gateway's packet forwarder at the host running the agent (server address, port 1700 up and down),
then:

```sh
cmake -S firmware -B firmware/build -G Ninja && ninja -C firmware/build opbase
OP_RANCH_KEY_FILE=ranch.key OP_NET=4F50 OP_BASE_ID=1 OP_DATR=SF8BW250 OP_FREQ_MHZ=915.0 \
  op-base-agent --radio udp://0.0.0.0:1700 --engine https://ranch.example.com
```

| Piece | State |
|---|---|
| `opbase.cpp` | C API over `BaseRadio`, plus seal/open-as-collar helpers for tests and bench tools |
| `base/agent/gateway.py` | Semtech UDP v2 server; base logic on the gateway's microsecond clock (unwrapped); timed downlinks; bursts spaced by airtime |
| `tests/test_gateway_link.py` | Plays the forwarder: an event goes in, the agent sees it decrypted, the ACK goes back timed `tmst + 1 020 000 µs` and opens with the collar's key |
| On a real gateway | **Not tried.** No gateway owned |

## What a gateway must be set to (checked against our protocol, not on hardware)

- **The collar's channel on the gateway's single "LoRa standard" channel.** SX1302 multi-SF channels are 125 kHz only;
  our SF8/BW250 (or the FCC-clean SF9/BW500, `tools/airtime.py`) is received on the one standard channel, which takes
  125, 250 or 500 kHz. So a gateway gives us one channel, like the board would. Using the 8 multi-SF channels means
  moving the collar to BW125, which brings in the FCC hopping rules (`firmware/docs/lora-network-scope.md`).
- **Sync word:** the collar uses the private LoRa sync word (`firmware/collar/src/board_hal.cpp:212`), so the gateway
  needs `lorawan_public: false`. That setting is gateway-wide: such a gateway stops hearing public LoRaWAN devices.
- **Downlink IQ not inverted** (`ipol: false`, sent here). LoRaWAN inverts downlink IQ; our collar listens normally.
- **Timing:** the gateway stamps the end of reception; we transmit at that stamp + 1020 ms. The downlink is handed over
  250 ms early (`LEAD_MS`). If the agent runs far from the gateway (over LTE to the cloud), raise it toward ~800 ms.

## Where the agent runs (a choice, not decided)

| Option | Ranch hardware | When internet is down | Notes |
|---|---|---|---|
| Pi next to the gateway (today's design) | gateway + Pi | Pi stores everything; collars keep their fences | Two boxes to power and support |
| **On the gateway** (OpenWrt-based ones run Python) | gateway only | gateway stores | Not tried; flash and RAM limits to check |
| In our hosted service, forwarder over LTE | gateway only | collars keep their fences; reports wait on the collar until ACKed | No box of ours on the ranch; depends on LTE latency and the collar's retry queue |

## Costs (searched 2026-12-07; prices move)

| Base | Price | Source |
|---|---|---|
| RAK WisGate Edge Lite 2, US915, LTE (indoor, 8 ch) | $239 | Rokland, store.rokland.com |
| Same, Verizon-certified (RAK7268CV2-V) | $299 | store.rakwireless.com |
| Same without LTE | $175 (older SKU, listed discontinued) | gridconnect.com |
| Our own: Wio Tracker L1 as base radio + Pi 4 + enclosure + antenna | ~$29 + Pi + case; firmware not written | seeedstudio.com |
| Outdoor gateways (RAK7289, Milesight UG65/67, MikroTik wAP LR9) | **not priced yet** | |
