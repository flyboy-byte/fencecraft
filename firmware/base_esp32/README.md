# Fencecraft embedded base on LILYGO T-SIM7670G S3 N16R8

PROPOSED (Codex, PR #157, 2026-12-15): the bench target chosen on December 16 (#144), with the production board still open. The ESP32-S3 runs the portable C++ base agent, and a US915 Heltec T096 runs the existing base radio.
The host stores events before giving the radio permission to ACK them. The existing engine API handles uploads
and downlink polling. HTTPS runs on a separate task from the radio UART and outbox.

## Hardware and build

Target the original H707 T-SIM7670G S3 with **16 MB quad-SPI flash and 8 MB octal PSRAM**. The vendor's V1.0 and
V1.1 schematics show the N16R8 module and both expose IO41/42. The S3 Standard H802 has its own pin map and is a
different target. The H707 listing was $36.02 before shipping. [Vendor listing](https://lilygo.cc/products/t-sim-7670g-s3) · [V1.0 schematic](https://github.com/Xinyuan-LilyGO/LilyGo-Modem-Series/blob/5fa2df4/schematic/esp32s3/T-SIM7670G-S3-V1.0.pdf) · [V1.1 schematic](https://github.com/Xinyuan-LilyGO/LilyGo-Modem-Series/blob/5fa2df4/schematic/esp32s3/T-SIM7670G-S3-V1.1.pdf)

| LILYGO H707 | Connects to |
|---|---|
| GPIO42, UART2 TX | T096 P1.05, RX |
| GPIO41, UART2 RX | T096 P1.03, TX |
| GND | T096 GND |

Use 3.3 V UART signals, 115200 baud, 8N1, and power both boards correctly. There is no 5 V on the signal lines.
The on-board modem uses UART1 TX11/RX10, DTR9, PWRKEY18 and reset17. Use the ESP32 USB-C port for flashing and
the console. The modem Micro-USB is a separate service port. The vendor specifies a 5 V source capable of at
least 2 A peak for this board. Budget the radio separately and measure modem attach at the enclosure input.
[H707 setup and pin map](https://github.com/Xinyuan-LilyGO/LilyGo-Modem-Series/blob/5fa2df4/docs/en/esp32s3/sim7670g-s3/README.MD) · [T096 UART overlay](../base_l1/boards/agent_uart_heltec_mesh_node_t096.overlay)

From the repository root with PlatformIO installed:

```sh
FC_BOARD=heltec_mesh_node_t096 FC_AGENT_UART=y tools/build_collar.sh base
pio run -d firmware/base_esp32
```

ESP-IDF 5.4 and esp_modem 1.4.1 are pinned. The build has two 4 MiB app slots, a 2 MiB raw outbox partition,
128 collar entries and 24/32 KiB HTTP buffers. The development and signed images built at 1,069,072 and 1,089,536
bytes respectively, with PlatformIO reporting about 199 kB of static RAM. The signed image passed RSA verification
and a modified copy was rejected. Test runtime heap headroom and supply stability with PPP, TLS, OTA and
UART traffic running together. Periodic status includes the internal heap low-water mark and largest free block.
The first serial boot must use this partition table. Preserve NVS and the outbox
on ordinary app updates. The current layout allocates 1 MiB for routine records and 256 KiB for the priority ring.
For routine 48-byte record bodies and 10-minute reports from 100 collars, the routine ring holds roughly one day
before dropping the oldest records. Event and ACK traffic use the separate priority ring.

Send one JSON line over the physical USB console. Disable the terminal's local echo when entering the token.
The settings are stored in NVS and replace the prior settings as one unit. APN and network mode can be changed
through the same console without recompiling.

```json
{"engine":"https://engine.example.com","token":"replace-with-a-per-ranch-token","mode":"auto","apn":"provider-apn","ssid":"barn","wifi_password":"replace"}
```

`wifi` or `cellular` selects a single uplink. `auto` starts Wi-Fi and brings up PPP after Wi-Fi fails to get or
keep an IP address. After PPP starts it can remain attached as standby. The route priorities favor Wi-Fi when it
returns. With both uplinks configured, three Wi-Fi transport failures or a minute with Wi-Fi IP but no clock
puts Wi-Fi on a five-minute hold-down and lets LTE take over. Cellular reuses the ESP modem SIM7600-style serial PPP
profile. Its `AT+CGDCONT` and `ATD*99#` are documented in the SIM767XX manual. Physical attach and recovery on the
incoming modem revision remain to be verified. [SIM767XX AT command manual](https://github.com/Xinyuan-LilyGO/LilyGo-Modem-Series/blob/5fa2df4/datasheet/SIM767X/SIM767XX%20Series_AT_Command_Manual_V1.06.pdf) SIMs that need
a PIN or APN authentication are outside this port's initial configuration.

TLS uses the ESP-IDF public CA bundle and host verification, starts after SNTP provides time, and disables
HTTP redirects. The serial status reports completed transport attempts and HTTP body bytes by route at request
start. TX counts offered body bytes, including retries. RX includes partial responses. TCP/IP, TLS, modem
signaling, OTA and carrier billing require separate measurement. Lab provisioning leaves credentials in ordinary
NVS. Physical-access protection and field credential handling need a production provisioning decision.

## Recovery without a visit

Built, never run on a board. Each restart keeps the outbox, the settings and the radio's counters in flash.
- **Main loop hangs:** the task watchdog restarts the board after 60 s.
- **An HTTPS request never returns:** restart after 5 minutes.
- **Outbox, radio UART or HTTPS task won't start:** retry by restarting every 30 s.
- **Modem driver won't start:** retry every 30 s. A modem that stops answering is reset through its reset pin.

- **LTE says connected but nothing answers:** hard-reset the modem after 30 minutes, and every 30 minutes after that.
- **No answer from the engine on any link for 6 hours:** restart the board, and every 6 hours after that. An error reply
  counts as an answer. Both times are PROPOSED (Claude, 2026-12-16), in `base_agent/include/base/contact.hpp`.
- **Radio goes quiet:** the host pings it after 20 s of silence. With no answer for 90 s the engine is told, and the app
  alerts about 3 minutes later. When it answers again it gets its counters and waiting fences back. The host can't reset the
  radio: that needs a wire to its reset pin. Both boards need firmware from 2026-12-16 or later.

Still open: a supply that dips during modem attach. The engine already alerts
when a base stops reporting. [Base options](../../base/docs/base-options.md)

## Signed remote update

The default build is for USB development. To enable remote updates, provide the operator's RSA-3072 signing key
as `release-signing.pem` in this directory, outside version control. Install the signing tool dependencies in the
same Python environment as PlatformIO and build:

```sh
python -m pip install "esptool==4.5.1"
pio run -d firmware/base_esp32 -e lilygo_sim7670g_s3_n16r8_signed
```

The signed build verifies app signatures without writing secure-boot eFuses. Boot the signed image via USB first.
Set `ota_url` to an HTTPS URL serving the signed app image with the same project name and a new `version.txt`.
The base checks every 15 minutes. Updates use Wi-Fi by default. An explicit `"ota_cellular":true` permits LTE.
The host retains the outbox across slot changes and confirms a new boot after both an authenticated ingest and a usable downlink poll
succeed within the last 30 seconds, with valid radio traffic observed and the radio still up.
A 304 counts only after applying a state with an ETag. A rejected state leaves the old fences
in place and blocks confirmation. The minute log distinguishes uploads and downlinks. HTTP 0
means no HTTP status was available. For 401 check the token, for 403 check station assignments,
and for HTTP 200 with rising rejections check the downlink size and format. If those checks fail within 15 minutes, it requests rollback. A recorded failed
offer needs a new version to be offered again. App signing protects the update path. Hardware secure boot,
encrypted provisioning and key rotation are separate production work.

## Direct SX1262 and US service

The vendor's H707 SIMShield maps SX1262 SCK16, MOSI15, MISO7, CS39, BUSY38, DIO1/IRQ6 and RESET40. Those
signals leave the modem UART and power controls alone. This is the candidate for a direct SPI variant using
the existing `BaseRadio` C++ core. It needs an ESP-IDF radio HAL, a loopback adapter for the agent byte stream,
independent radio key provisioning and half-duplex timing measurements during TLS/flash/OTA load. The UART
target keeps that timing on the T096 for the first build. [Vendor SIMShield pinout](https://github.com/Xinyuan-LilyGO/LilyGo-Modem-Series/blob/5fa2df4/docs/en/SimshieldUsageGuide/README.md)

The SIM7670G vendor list includes US LTE B2/B4/B5/B12/B13/B25/B26/B66. B14 and B71 are absent, so a band-71-only
T-Mobile site is out for this modem. Band fit and IMEI acceptance are separate. Record the exact modem revision and
IMEI privately, confirm the carrier/MVNO accepts it, and test the intended SIM/APN and serving band at the mast.
[Vendor band list](https://github.com/Xinyuan-LilyGO/LilyGo-Modem-Series/blob/5fa2df4/docs/en/esp32s3/sim7670g-s3/README.MD#modem-differences) · [T-Mobile device check](https://www.t-mobile.com/resources/bring-your-own-phone) · [AT&T](https://www.att.com/buy/byod/) · [Verizon](https://www.verizon.com/bring-your-own-device/)

Bench before any field install: verify both boot orders on the UART, durable event ACKs and a full fence download,
WPA2 Wi-Fi and cellular registration, link loss and queue recovery, signed OTA with a deliberately interrupted
download, rollback on a failed health check, and peak current during modem attach. No board has been flashed or
run for this port.
