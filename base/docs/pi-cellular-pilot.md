# Pi cellular pilot and fleet data costs

PROPOSED (Codex, PR #156, 2026-12-15). Research, nothing chosen; prices were read that day. Overview: [base-options.md](base-options.md)

**Proposal.** Use the existing Pi base agent and US915 Heltec as a reference for this pilot. The equipment choice can
follow the site and fleet results. Start at a powered well or barn with working LoRa reach. Test a conventional Ethernet
router as the recoverable reference and compare a USB modem with the same SIM and antenna position. [Powered base comparison](https://github.com/flyboy-byte/fencecraft/pull/153)

## Test this shortlist

| Radio for the Pi | Listed US price | Field decision |
|---|---:|---|
| Waveshare SIM7670G LTE/GNSS HAT | $44.99 | First USB cost test. Vendor lists LTE bands including B12, B13 and B66. B71 is absent. Check actual IMEI approval, Linux network mode, power and modem reset. |
| Waveshare SIM7600A-H HAT | $69.99 | Second USB option. Regional Cat-4 module and a useful comparison if the first model fails registration. Confirm the bands and carrier acceptance of the exact revision. |
| Waveshare SIM7600G-H enclosed dongle | $101.99 | Easier to swap than an internal HAT. The price advantage over the $139 router is only $37 before any additional power and mounting parts. |
| MikroTik wAP LTE kit US | $139 suggested | Ethernet reference where LTE B2/B4/B5/B12 and the carrier match. Use a broader-band North American router such as the RUT241 if the serving band or antenna hookup calls for it. |

Compare USB with the vendor network mode enabled and a stable interface name. Unplug and restore WAN, then power the
enclosure off and on. Repeat under weak signal and with the full USB radio/storage load. Confirm that a USB modem
reset leaves the Heltec attached. ModemManager or NetworkManager is a Linux integration candidate, subject to the exact
modem's tested QMI/MBIM or ECM mode. The router alternative keeps the Pi on ordinary Ethernet and supports independent
modem reboot. Select by the measured service call risk as well as upfront cost. [SIM7670G](https://www.waveshare.com/sim7670g-lte-cat-1-gnss-hat.htm) · [SIM7600A-H](https://www.waveshare.com/sim7600a-h-4g-hat.htm) · [SIM7600G-H dongle](https://www.waveshare.com/sim7600g-h-4g-dongle.htm) · [wAP LTE kit US](https://mikrotik.com/product/wap_lte_kit_us)

## SIM shortlist and fleet arithmetic

Use **500 decimal MB per station per 30 days** for this pricing example. It is a planning scenario separate from the
sim measurement. Include normal updates, VPN traffic and outage catch-up in the first field metering. At each site check
the exact modem's supported and approved bands, IMEI, operator, APN and serving band. A rural T-Mobile site relying on
B71 can rule out otherwise inexpensive hardware. For roaming IoT plans, verify the network with that SIM SKU, including
whether its alternate operators can actually be selected. Verify coverage on the mounted antenna. [T-Mobile device checker](https://www.t-mobile.com/resources/bring-your-own-phone) · [Simbase coverage](https://simbase.com/global-iot-coverage) · [Hologram coverage](https://www.hologram.io/coverage/)

| Monthly connectivity, USD | 1 base | 10 bases | 50 bases | 100 bases |
|---|---:|---:|---:|---:|
| Simbase Global IoT USA, cheaper of standard or wholesale | $5.30 | $53 | $190 | $330 |
| US Mobile shared, 2 GB pool plus top-ups | $10 | $88 | $448 | $898 |
| T-Mobile Prepaid data, 2 GB per line | $10 | $100 | $500 | $1,000 |
| Hologram self-serve | $16 | $160 | $800 | $1,600 |

- Simbase lists $0.01/day active plus $0.01/MB in the USA, and $50/account/month for $0.005/MB on the USA wholesale
  tier. At 500 MB/base, wholesale saves money above 20 bases. At 100 MB/base it takes more than 100 bases. Portal,
  carrier availability, and any other country/profile charges need confirmation. [Simbase pricing](https://www.simbase.com/pricing)
- US Mobile advertises support for modems, a $10 plan with 2 GB and the first line included, $8 per additional line,
  and $2/GB top-ups. The example rounds top-ups up to whole GB. Get the invoice for the appropriate larger pool before
  treating this as the cheapest shared-plan quote. Keep auto top-ups bounded. [US Mobile business shareable plans](https://www.usmobile.com/shared-data-plans)
- T-Mobile Prepaid advertises $10 plus taxes and fees, 2 GB high speed and then 128 kbps. Confirm activation on the
  exact modem, and check whether the account workflow meets managed-fleet needs. Use this as a fixed-rate comparison.
  [T-Mobile Prepaid data](https://prepaid.t-mobile.com/prepaid-internet)
- Hologram lists $1 per active SIM-month, $0.03/MB and $3 per SIM. Use it as the alternate network or quote pooled
  service if its carrier coverage makes it worthwhile. Example totals exclude SIM purchase, taxes, VPN or commercial
  terms negotiated with the provider. [Hologram pricing](https://www.hologram.io/pricing/)

**Pilot order of comparison:** Simbase Global IoT USA and T-Mobile $10 if both certify the chosen hardware and attach at
the site. Where the local LTE signal favors a different network, compare a US Mobile business pool or Hologram before
changing antennas and base location. At 50+ bases, validate Simbase wholesale rates with a written fleet quote and keep
the other provider for coverage exceptions. At 500 MB/base, Hologram costs more than a $10 fixed line; at 100 MB it is
$4 and can still be the economical fit. The most useful pilot output is a billed statement and repeatable recovery,
plus minutes of operator effort.

**Administration:** use an outbound management tunnel restricted to named operators and the ranch Pi. Keep the customer
app separate. A Tailscale Standard example uses two $8/month operators and one tagged station per site. With the published
50 tagged resources included and $1 for each extra, that is $16/month at 1, 10 and 50 bases and $66 at 100, assuming one
tailnet and those limits apply. Keep switch-off and stale-base alerts in the engine, SIM usage alarms in the carrier
portal, and a local service path for a site where LTE has failed. Schedule updates with a data budget and use Ethernet
during bench provisioning or recovery. [Tailscale pricing](https://tailscale.com/pricing)

## Meter the Pi agent over TLS

Run the simulator through its TCP radio bridge, the Python base agent, and a throwaway engine and PostGIS. Point the
agent through the loopback counter with `python tools/base_wan_meter.py --listen-port 8901 --upstream-port 8900`.
Port 8900 should terminate TLS with a certificate trusted by the agent. Leave the operator and simulator API calls
on the direct engine port. The meter prints cumulative TCP stream bytes in both directions, including TLS records,
and connection counts. It excludes IP/TCP framing, retransmits, DNS, management and network-operator billing.

HTTPX's default idle expiry is five seconds. Let the uploader keep its idle connection for up to 60 seconds between
15-second heartbeats. The proxy or TLS server also has to keep client connections alive across that gap.
The 15-second heartbeat, 200 ms report batching, WebSocket downlink, ACK handling and network retry behavior are unchanged.

### Measured result

December 15, 2026, local x86 host. Both legs ran the Python base agent, the real PostGIS-backed engine and a TLS
listener configured for a 75-second HTTP idle timeout. Each started with 37 seconds of no radio traffic, then ran
the native Fencecraft simulator with 30 collars, seed 42, static plan, training mode, real-time pacing and a one-minute
report interval. The active measurement window was 93 seconds including startup. One-minute reports exercise the
path quickly. Treat the numbers as short lab samples.

| Phase | Original HTTPX defaults | 60 s keep-alive |
|---|---:|---:|
| Boot and idle, TX + RX bytes | 8,209 + 14,169 = 22,378 | 5,023 + 8,265 = 13,288 |
| Boot and idle, new TCP connections including downlink WebSocket | 4 | 2 |
| Active, TX + RX bytes | 51,093 + 46,687 = 97,780 | 50,737 + 43,790 = 94,527 |
| Active, additional TCP connections | 2 | 0 |
| First report after simulator launch | 3.347 s | 3.349 s |
| Reports in engine, with applied fence version | 31 total, 8 with fence | 27 total, 8 with fence |

Reuse cut combined boot/idle bytes by **41%** in this sample. Active report totals varied, so the active byte totals
are descriptive. The connection counter shows two additional TLS streams in the original run and zero in the changed
run. First-report times include simulator startup and radio connection. Both runs exercised fence delivery. The existing
lost-reply and restart integration test also passed. Before estimating a bill, run the same meter against the deployment
proxy and compare seven days of base usage with the SIM provider's counters, including reconnects and updates.
