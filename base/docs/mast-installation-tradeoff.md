# Picking the first ranch mast installation

PROPOSED (Codex), 2026-12-11, reviewed at `4dd7e19`. Component data and paper calculations. No ranch surveyed and no hardware tested.

Keep the maintainable equipment within reach. Try an accessible powered radio with a measured low-loss feedline first when that layout covers the required ground. Move the RF head closer to the antenna when measured link margin warrants it. Prove both directions with the actual cable, enclosure and antenna before a permanent install.

## Mast height and cable are one decision

The current [link budget](../../firmware/docs/electrical-architecture.md#61-lora-link-budget-collar--base) allows 1 dB for short coax and an arrester, then credits a taller mast with 6 dB from the ideal two-ray height term. That 6 dB assumes doubling 10 m to 20 m. If the radio stays on the ground, the longer feeder consumes part of the gain in **both directions**. The Times Microwave selection guide gives the following values at 900 MHz and 25 °C, used here as a proxy for 915 MHz. Connector, arrester and installation losses are additional. [Times Microwave LMR guide, pp. 6–7](https://timesmicrowave.com/wp-content/uploads/2024/04/lmr-complete-guide.pdf)

| Feedline example | Cable loss at 10 m | At 20 m | Ideal net gain from raising the antenna from 10 m to 20 m with the radio at the same height |
|---|---:|---:|---:|
| LMR-400 | 1.28 dB | 2.56 dB | +4.74 dB |
| LMR-240 | 2.49 dB | 4.99 dB | +3.53 dB |
| RG-58 comparison | 5.41 dB | 10.83 dB | +0.61 dB |

Arithmetic: 900 MHz attenuation per 100 ft is 3.9, 7.6, and 16.5 dB respectively. Multiply by installed length in metres divided by 30.48. The last column subtracts the extra 10 m of loss from `20 × log10(20/10)`. Use the actual cable's datasheet at the chosen band. This comparison isolates feeder loss from the height term. A higher site can clear a terrain obstruction, and tree cover and reflections can also dominate. These numbers establish no actual coverage radius.

## Pick the installation layout from measured margin

| Layout | Reason to use it | What commissioning must prove |
|---|---|---|
| Radio and host in an accessible cabinet, coax to the antenna | Replacement and inspection stay at ground level | Bidirectional margin with the full feeder, including the pigtail and protection. Support heavy coax at the cabinet bulkhead, leaving the board connector free of pull. |
| RF head above, host at service height | Short coax keeps more link margin while the host and storage stay reachable | The tested radio-to-host interface reaches across the real cable route. The current Wio base exposes USB serial. Splitting it from the host implies an appropriate tested USB extension or a different radio head with native network connectivity. A PoE splitter powers equipment. It does not turn the Wio USB serial link into Ethernet. |
| Whole base near the antenna, network and power down the mast | Fewest RF interconnects and shortest feeder | Cold-start and thermal performance of the installed enclosure. Define how someone can replace the radio, host or power supply without depending on access to the top of a permanent mast. |

An Ethernet packet-forwarder gateway is a possible RF head with local host processing. The current 500 kHz configuration still needs a real gateway interoperability trial. The bigger box can improve packaging and cabling even if it gives only one receive channel for the current PHY. [Wio base interface](../../firmware/base_l1/README.md) · [Gateway configuration](../../firmware/gateway/README.md)

## Before making the installation permanent

1. Pick two serviceable candidate sites and test the actual antenna at temporary height under the ranch's installation procedures. Mark the water point, low draw, far working corner, and any barn or handling area where the rancher expects tracker service.
2. Try the full feeder and record cable type and length, adapters, antenna orientation and mounting height. Log both uplink reception and confirmed downlinks from the same tracker at collar height. Repeat in different orientations. A stronger average RSSI does not recover a livestock handling area with no downlink.
3. Quote the installed site, including mount, feeder or weather-rated network run, entry protection, bonding, power and replacement labour. Have the installer design electrical protection, structural support, and the entry into buildings. Protect outdoor connectors from weather and cable load. Keep a way to replace accessible parts independently.
4. Photograph the completed cable path, label both ends and record the radio, host and power connector types. Cut power at the accessible disconnect and restore it. Verify the rancher can tell when the base is back and what to check before anyone climbs the mast.

The existing [site and backhaul comparison](shared-cellular-backhaul.md) determines how that site gets internet. The radio feeder and whether the electronics are accessible are separate site costs.
