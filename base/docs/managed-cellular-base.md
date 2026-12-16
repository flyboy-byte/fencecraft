# Managed cellular base at a powered ranch site

PROPOSED (Codex, PR #153, 2026-12-15). Research, nothing chosen; prices were read that day. Overview: [base-options.md](base-options.md)

**Proposed first installation, December 2026.** Use an existing powered well, barn or other accessible site. Keep the
Pi and the 915 MHz Heltec T096 together on USB and give the Pi Ethernet to a separate LTE router. The base agent already
connects outward over HTTPS and WebSocket, so carrier NAT is normal. The powered reference install isolates radio
problems from modem problems and gives an installer replaceable equipment. The T096 base build still needs its first
real-board check. [Base agent](../README.md) · [Board state](../../PLAN.md)

## What to bring

| Hardware | Public price or allowance | Where it fits |
|---|---:|---|
| Raspberry Pi 4 2 GB and T096 US915 | Pi $67.50 listed. Budget $30–50 for the T096 until the actual delivered price is entered. | Common base host and USB radio. Add boot storage, supply, enclosure, 915 MHz antenna and short feeder. |
| MikroTik wAP LTE kit US | $139 suggested | Inexpensive outdoor Ethernet router benchmark **if** the working band is 2, 4, 5 or 12. The US SKU is narrow-band by modern LTE-router standards. Confirm carrier approval and the serving band before choosing it. |
| Teltonika RUT241, North American SKU | $150–230 allowance, get a distributor quote | LTE Cat-4, SIM, Ethernet, industrial DC input and optional fleet administration. Confirm exact modem bands and carrier certification by order code. Use an example unit with an external antenna in the site survey. |
| Waveshare SIM7670G HAT | $44.99 listed | Low-price LTE Cat-1-family USB modem for the same Pi. Vendor lists B12, B13 and B66 among its bands, with B71 absent. Verify module certification, carrier acceptance, Linux interface, attach recovery, USB power and how to reset the modem independently before standardizing. |
| RAK Link.ONE US915 | $56 board, $94 enclosure, $107 enclosure with battery listed | nRF52840 + SX1262 + Quectel BG77 LTE-M/NB-IoT. Candidate for a combined embedded unit. Its stock LoRaWAN firmware is a different protocol. It needs a Zephyr board/modem port and a combined radio/base build and RAM check. |
| Walter or Walter Cat 1 bis | Get a quote for the exact variant and carrier board | ESP32-S3 with LTE-M/NB-IoT on Walter or Cat 1 bis on its sibling. Use external 915 MHz radio via UART. A supported SDK and vendor certifications help evaluation. The published 9.8 µA deep-sleep figure applies to the LTE-M module with the modem in PSM. A continuously listening, reachable base draws more. |
| RAK5010-BG95 + existing radio | Get a quote for the BG95 SKU, harness and enclosure | The nearest embedded starting point in this repo. Existing Zephyr build for 128 collars, real UART pinout and board attach pending. The radio remains a separate Wio or T096. |

Price sources and model specifications. [PiShop](https://www.pishop.us/product/raspberry-pi-4-model-b-2gb/) · [MikroTik](https://mikrotik.com/product/wap_lte_kit_us) · [Teltonika](https://www.teltonika-networks.com/products/routers/rut241) · [Waveshare](https://www.waveshare.com/sim7670g-lte-cat-1-gnss-hat.htm) · [RAK Link.ONE](https://store.rakwireless.com/products/link-one) · [Walter](https://www.quickspot.io/) · [RAK5010-BG95](https://docs.rakwireless.com/product-categories/wistrio/rak5010/overview/)

**Complete powered-site equipment allowance:** Pi ($67.50), T096 ($30–50), DC supply and storage ($35–65),
915 MHz antenna/feeder/mount ($55–120), and enclosure/entry protection ($45–90) put the common base at about **$235–395**.
An Ethernet LTE router adds **$139–230** before an additional cellular antenna where needed. An external cellular
antenna, cable and mount add a **$50–140** allowance. Thus a router-based station including that optional antenna is
roughly **$425–765** in equipment. A HAT-based build starts around **$280–440** with its supplied antennas, before
upgraded antennas or a beefier supply. These are planning allowances before tax, installation, any mast work and UPS.
Use a local queue and a replaceable storage image. On sites with frequent outages, add a DC UPS sized from the whole-box
average and measured start-up peaks. At an assumed 6 W, a full day's reserve needs 144 Wh usable, or 180 Wh nominal at
80% usable, before charger and temperature losses. [Remote power and recovery](remote-base-solar-recovery.md)

For comparison, Teltonika measured the RUT241 at 12 V at **1.31 W idle on mobile data**, **1.48 W with one
LAN client**, and **3.28 W** in its loaded LTE/Wi-Fi test. Those figures exclude the Pi, USB radio, converter and
backup supply. A mains site can tolerate several extra watts more easily than an extra trip to revive a modem.
Log idle, data bursts and weak-signal attach on the finished install, especially if it runs from a well circuit that
regularly switches off. [Teltonika power measurements](https://wiki.teltonika-networks.com/view/RUT241_Power_Consumption)

## SIM and useful data

Choose on **the band and operator that work at the mast**, then compare tariffs. Ordinary LTE Cat-4/Cat-1-class is a good
first test on mains. A low-cost router with no local serving band can lose to a more expensive modem after one site visit.
Check B13 and B71 availability on the exact hardware if the serving cell uses them. NB-IoT-only service should be
evaluated against command latency, roaming and reconnect requirements before deployment. An IoT SIM's public operator
list depends on SKU, radio category and certification. Test the actual SIM and modem at the site. [Hologram coverage and certification](https://www.hologram.io/coverage/)

| Connectivity | What it means for a managed station |
|---|---|
| Hologram self-serve | Published $1/SIM/month plus $0.03/MB and $3 SIM. 100 / 500 / 1,500 MB cost **$4 / $16 / $46 per month** before tax or add-ons. Useful for pilot metering and fleet controls. |
| 1NCE lifetime | Public US page lists **$14 for 500 MB total over ten years**. At 250 MB/month that initial allowance lasts about two months. Check top-up cost and network support for the intended SKU. |
| Carrier or pooled business data | Get one written cap/overage quote on the operator with good service at the site. Compare with usage billing. At 500 MB/month, a compatible flat plan under $16/month beats the Hologram example before ancillary fees. |

[Hologram pricing](https://www.hologram.io/pricing/) · [1NCE US offer](https://www.1nce.com/en-us/1nce-connect)

**Measure three sources:** the modem/router or dedicated WAN interface, the SIM portal's billed bytes, and app traffic
where available. Take deltas over a normal seven-day pilot, a deliberately disconnected interval plus catch-up, and a
separate maintenance window. Log active collars, signal and serving band, WAN uptime, and OTA traffic. Carry an initial
allowance with room for updates. For scale, 100 collars reporting every ten minutes produce about 87 MB/month of
routine JSON items alone. The Pi agent adds HTTP exchange overhead and a downlink WebSocket. The embedded host currently
opens a fresh connection for both poll and heartbeat, each every 15 s at idle. That is roughly 345,600 idle exchanges
per 30 days before triggered uploads. As a sensitivity, 4 kB per exchange would make 1.38 GB, even before report items.
Connection reuse or session resumption could move the result. Capture actual bytes before changing the schedule.
[Existing workload estimates](shared-cellular-backhaul.md)

The embedded host and POSIX harness can now log HTTP bytes sent and received since boot, including headers and partially
completed requests. These are application-socket byte counts. IP/TLS overhead, retries below the socket, carrier billing,
and unrelated device traffic require other measurements. This gives a way to compare transport changes with the same
ranch workload before moving to a lower power board. [Embedded host](../../firmware/base_host/README.md)

## Commission a first site

1. Test the actual modem, SIM and antennas at each powered candidate site. Record operator, band, RSRP, RSRQ and SINR
   near the final antenna position. Prove reconnect and outbound HTTPS with the intended router. A phone's data success
   is screening evidence because its bands and carrier arrangement may differ.
2. Keep one outbound administration channel with named operators, access revocation and a fallback local login. Use
   the engine for base last-seen and queue status, the router or SIM portal for signal and usage, and an outbound
   management VPN or router fleet service for support. Compare VPN/fleet fees separately and leave inbound WAN admin
   closed. SIM portal access alone cannot fix a crashed Pi received behind the router.
3. Pull WAN while the base and radio stay powered. Verify the base retains events and drains cleanly afterward. Pull
   mains and verify router, Pi and USB radio rejoin after restoration. Confirm one real downlink plus the return
   acknowledgement from the pasture. Keep a labelled spare modem and documented SIM/APN for a service visit.
4. If the site has mains but neither operator works, test an Ethernet bridge to a second location with internet or
   usable cellular. If the whole ranch has no usable WAN, remote management and off-site alerts need a satellite
   backhaul or are unavailable. Local ranch operation during WAN failure needs the local engine and UI.

Keep **LoRa coverage independent of internet**. Select the powered base by two-way coverage where possible, then put
the cheapest proven backhaul at that site. When a draw or distant paddock still has weak LoRa, test an elevated
antenna first and compare a remote base on an IP bridge with a fixed relay. A solar repeater can be self-powered,
but an off-the-shelf Meshtastic node is only a hardware candidate. It needs Fencecraft forwarding and a proved
downlink window. Use the full fence transfer and return confirmation for every route, including outage and recovery,
rather than judging reach by RSSI or an event ACK. [Mast survey](mast-installation-tradeoff.md) · [Two-mile bridge PR](https://github.com/flyboy-byte/fencecraft/pull/152) · [Relay timing PR](https://github.com/flyboy-byte/fencecraft/pull/150)
