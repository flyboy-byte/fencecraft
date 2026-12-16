# Two miles from the ranch internet connection

PROPOSED (Codex, PR #152, 2026-12-15). Research, nothing chosen; prices were read that day. Overview: [base-options.md](base-options.md)

**Proposed first install.** Put the Pi and LoRa radio wherever two-way collar coverage is best. If the existing internet
and that site are two miles apart, price a commercial 5 GHz Ethernet bridge first when the remote site has power and a
clear path. The bridge carries IP between buildings and leaves LoRa timing and acknowledgments at the remote base.

```text
House internet ─ Ethernet ─ 5 GHz bridge  ~  two miles  ~  5 GHz bridge ─ Ethernet ─ Pi + USB LoRa radio  ))) collars
```

## Buy standard equipment first

| Option | Budget basis, USD | Use it when |
|---|---|---|
| Direct LoRa from the house | Pi 4 2 GB listed at $67.50. Budget $300 for a powered base including radio, antenna, feeder, storage, supply and enclosure. | The house or barn reaches working pasture in both directions with the full installed antenna path. |
| Powered directional bridge | Two NanoStation 5AC Loco at $49 each listed, or $54 each with the displayed surcharge. The product page offers a $19 adapter. Allow about $275 incremental materials for the pair, mounting, cable and entry protection in a straightforward install. | The house and remote radio site can see each other above ground clutter and both have reliable power. |
| Powered cellular base | A MikroTik wAP LTE kit US lists $139 suggested. Budget $275 above the direct base for router/antenna/cabling in the planning model. Confirm carrier bands, SIM and actual coverage at the mast before specifying a SKU. | The best collar site has usable cellular and no economical bridge path. One SIM serves the base. |
| Fixed solar LoRa relay | Quote only after measuring watts, delivery and installation access. Existing solar radio products are hardware candidates. | A verified LoRa coverage gap survives base siting and commercial backhaul options, and the installed relay firmware has passed the full transfer test. |

Retail snapshots and allowances are for selection, before shipping, tax and site labor. [PiShop Pi 4](https://www.pishop.us/product/raspberry-pi-4-model-b-2gb/) · [Ubiquiti Loco5AC store and specs](https://store.ui.com/us/en/products/loco5ac) · [MikroTik wAP LTE kit US](https://mikrotik.com/product/wap_lte_kit_us)

Use the matching **24 V passive PoE** hardware for the Loco5AC at both ends. Start with a pair during a survey. A higher
gain matched pair can help a clear path with inadequate signal margin. Trees or a ridge in the Fresnel zone may require
moving or raising an endpoint. The $275 is incremental material, with mast construction, trenching and added time
priced from the site. Check existing conduit for fiber before creating a new mast route.

Use the ordered T096 as the candidate USB base radio and the Wio at collar height. Both builds exist, and the T096
port still needs a real board test. Verify USB provisioning and recovery. A Pi plus a carrier-supported LTE router uses
the existing outbound agent. The embedded modem host still needs secure transport, provisioning and watchdog work,
with board selection gated by measured whole-box operating cost. [Base agent](../README.md) · [Portable modem host](../../firmware/base_host/README.md) · [Board state](../../PLAN.md)

## Screen the route, then survey it

At two miles and 5.8 GHz, free-space path loss is **117.9 dB** and the middle of the path needs about **3.9 m (12.7 ft)**
of clearance below the direct line for 60% of the first Fresnel zone. That clearance is additional to terrain, trees and
buildings. Plan using terrain and building heights, then check leaf-on trees and temporary mount heights from the ground.
The tool accepts a profile CSV with `distance_m,elevation_m,obstruction_m`. Use the same elevation datum and include
terrain ridges, vegetation and structures as separate profile samples. The result covers sampled points. [UISP Design Center](https://link.ui.com/)

```sh
python tools/bridge_path.py --distance-mi 2
python tools/bridge_path.py --profile terrain.csv --near-height-m 8 --far-height-m 12
```

1. Temporarily set the actual pair at the proposed elevations. Use its US country configuration and measure signal, noise,
   and loss in both directions. Run continuous traffic and an engine sync while exercising base uplinks and commands.
2. Separately walk the collar route with the actual 915 MHz antenna and feeder. Include low ground, water and far corners.
   Complete a fence download and return confirmation, and break the bridge to verify local event retention and reconnect.
3. Power-cycle the remote end and measure the time to report again. Record accessible mounts, battery/UPS behavior, cable
   entry and a replacement route before quoting permanent work. [Mast study](mast-installation-tradeoff.md)

For a remote site without mains, measure complete DC draw including conversion and recovery. The Loco5AC is specified at
7 W maximum per radio. As an example, **12 W measured average** at the remote end requires 288 Wh/day. With 2.5 winter
peak-sun hours and 65% yield that is about 177 W of panel; with three days of reserve at 80% usable battery capacity it
is about 1.08 kWh nominal storage. Both are sizing examples before low-temperature and site allowances. A powered
endpoint a little farther away or a lower-power measured cellular system can change the install economics materially.
[Site power study](remote-base-solar-recovery.md) · [Cellular comparison](shared-cellular-backhaul.md)

## When a relay or local-only base makes sense

PR #150's modeled short ACK can succeed through two relays while a full fence transfer misses the window. Fixed solar
repeaters need bidirectional forwarding, deadline and replay verification before becoming a product line. A commercial
bridge takes the two-mile IP path out of that development work. [Relay timing model](https://github.com/flyboy-byte/fencecraft/pull/150)

If the ranch has zero usable WAN, a managed local-only base is the separate offering to prove. Run the engine and data
locally, then commission phone access on local Wi-Fi without WAN, fence commands and confirmations, and restart recovery.
The shipped Pi Compose currently runs the outbound agent. Intermittent WAN buffering gives event recovery while the
base is powered. On-site fence management during an outage needs a reachable local engine and UI. [Current deployment](../../deploy/compose.pi.yml)
