# Firmware update path: scope of what is unknown (2026-11-27)

Status: **PROPOSED** (Claude). Scoping only: it marks the area, the gaps and where to get the missing information. It designs
nothing and changes no rule. Numbers marked *(est.)* use assumed sizes and are for sizing, not a spec.

**Why this item:** the only firmware update line in the plan is "USB first; over-the-air later (BLE at the barn, not over LoRa)"
(`firmware-spec.md` section 10). Yet the hard limits are compile-time constants, so a firmware update is the *only* way to change
them. The update path is therefore a safety control, not just maintenance, and it decides what a deployed herd costs to keep current.

## 1. What the repo has now
- USB provisioning and flashing behind a gasketed screw cap (`hardware-architecture.md`); BLE "later" to retire it.
- A `firmware_version` column on the collar table (`data-model.md`), but the STATUS fields in `protocol-spec.md` do not list a firmware
  version, so nothing visibly reports it to the server.
- "Base supports current and previous protocol version so collars can be updated gradually" (`protocol-spec.md` section 10).
- Board framework still open (#51): Zephyr proposed vs PlatformIO + Arduino. This matters here (section 3).
- No bootloader, signing, rollback, or update test exists; no board code exists yet.

## 2. Gaps
1. **Who can change safety limits.** AGENTS.md: pulse caps, minimum interval and species ceilings are compile-time and never OTA-settable. A new image can still change them.
   So the update must be signed by a key only the owner holds, and old images must not reinstall.
2. **Field cost.** With USB-only updates every collar has to come off the animal (squeeze chute) to be patched. Per the Arizona comparison, all four US vendors push software remotely,
   and Nofence collars check for and download updates themselves over cellular. This is a business-level gap, not just a technical one.
3. **LoRa is slow for images.** See the sizing in section 4; at the current reporting cadence it is days per collar, not minutes.
4. **No version reporting.** The server cannot tell which collars run which build; fence and config messages carry versions, firmware does not.
5. **Safe behaviour during an update.** Not written: no pulses while updating, what happens on a failed boot, power loss mid-update, low battery at the start.
6. **Other nodes.** The base radio board and repeaters run the same firmware. Base radio flashes over USB from the Pi (easy); a pole-mounted repeater is not.
7. **Provisioning keys vs update keys.** Decision #38 covers per-collar radio keys; there is no separate signing-key plan.

## 3. What exists to build on (facts from Nordic and LoRa Alliance sources)
- Nordic's bootloaders verify signed images; MCUboot supports RSA-2048/3072, ECDSA-P256 and ED25519. **MCUboot's default keys are public**, so projects must use their own.
- **Downgrade protection** exists in both MCUboot and the Nordic immutable bootloader, in software (semantic versions) or with a hardware monotonic counter.
- The immutable bootloader does not do the Bluetooth update transfer itself; MCUboot as a second stage is needed for that. This is Zephyr / nRF Connect territory, which ties to open decision #51.
- The older nRF5 bootloaders can recover a bricked application through DFU mode.
- **LoRaWAN FUOTA** splits an image into fragments, multicasts them, and has a missing-fragment repair step; the fragmented-transport spec targets blocks of a few hundred kB.
  The papers note LoRaWAN itself has no bulk-transfer support, which is what these specs add. We use our own protocol, so these are reference designs, not drop-in.

## 4. Sizing: images over LoRa *(est.)*
Assumptions: update chunks of about 40 bytes of payload, 82 ms per frame (protocol-spec), a collar receive window of 500 ms after each uplink, one uplink every 10 minutes.
- About 6 chunks per window → 1 window per 10 minutes → 36 chunks per hour.
- 100 KB image: about 2,500 chunks → about 70 hours (about 3 days).
- 300 KB image: about 7,500 chunks → about 210 hours (about 9 days).
- Multicast would send each chunk once for all collars, but collars sleep except in their windows, so it needs a scheduled shared listening time, which they do not have today.
- Image size is unknown: it depends on the framework (#51), the crypto and the bootloader slots.

## 5. Info still missing, and where to get it
| Unknown | Why it matters | Where to get it |
|---|---|---|
| Real image size of collar firmware | Sets the OTA time (section 4) and the two-slot flash need on a 1 MB nRF52840 | Build it for the chosen board; or measure a Zephyr + MCUboot sample |
| Framework decision #51 | Decides which bootloader and signing tooling exist | Owner decision; Nordic docs above |
| Whether BLE at the barn is workable on animals | The plan assumes collars are brought to the barn | Field handling test; collar BLE range on the chosen board |
| Who holds the signing key and where | Safety control; losing it or leaking it is a real risk | Owner decision; key-handling plan |
| What updates are legally or commercially allowed after sale (safety changes, customer consent) | Business | Parked with regulations; flag only |
| Cost of a repeater visit vs a remote update path | Section 2, gap 6 | Ranch layout and T5 results |

## 6. Suggested order (PROPOSED, none started)
1. Decide #51 (framework) because it fixes the bootloader and signing options.
2. Add a firmware version to STATUS and the server view; cheap, and useful before any update path exists.
3. Write the safe-state rules for updating (gap 5) and the signing-key plan (gap 7) as text.
4. Measure image size on the first real board, then pick: USB only, BLE at the barn, or chunked LoRa.

## Out of scope here
Choosing the bootloader or transport, any change to the pulse or fence rules, and any collar-to-collar relay.

## Sources
Nordic secure boot and updates: https://docs.nordicsemi.com/r/w8MdRT4v1wPWKrtHv5fKkQ/0S1pM~yvdgwXiuyZqRMCQA · https://nrfconnectdocs.nordicsemi.com/ncs/latest/nrf/app_dev/bootloaders_dfu/mcuboot_nsib/bootloader_downgrade_protection.html ·
https://developer.nordicsemi.com/nRF_Connect_SDK/doc/2.2.0/nrf/ug_fw_update.html · https://developer.nordicsemi.com/nRF_Connect_SDK/doc-legacy/2.4.4/nrf/samples/bootloader/README.html ·
LoRaWAN FUOTA: https://lora-developers.semtech.com/library/tech-papers-and-guides/firmware-updates-over-the-air/ · https://arxiv.org/pdf/2002.08735 · https://www.scribd.com/document/635503481/lorawan-fuota-faq ·
Nofence update behaviour: https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/oppdatering-av-programvare ·
Arizona vendor comparison: https://extension.arizona.edu/publication/foundations-virtual-fencing-specifics-collar-deployment-company ·
In the repo: `firmware/docs/firmware-spec.md`, `firmware/docs/protocol-spec.md`, `server/docs/data-model.md`, `firmware/docs/hardware-architecture.md`, `firmware/common/include/op/limits.hpp`.

## Research pass 2 (2026-11-27): numbers from outside sources
Tags: **DOC** = vendor/paper, **REP** = forum or second-hand, **INF** = Claude's arithmetic. Papers were read as abstracts or excerpts unless stated.

- **Bootloader and flash on an nRF52840 (REP, Nordic forum).** MCUboot's default partition is about 48 KB; one build with serial or USB DFU on an nRF5340 used 62.9 KB of a 64 KB region; the Nordic reply says a serial-only update can run with a **single image slot**, because the UART transport is small, while Bluetooth or Thread transports need two. A Matter sample on the nRF52840 needs an **external** flash of at least 1 MB for the update slot.
- **App sizes seen (REP).** One nRF52840 app with Bluetooth, nanopb and filesystem was 486 KB (366 KB without an external 130 KB component); another nRF5340 app was 314 KB. Our collar has no Matter or filesystem, but includes LoRa, AES-CCM, geofence and GNSS. So a **150 to 400 KB image is a reasonable planning range** (INF), which brackets the 100 and 300 KB cases above. Two slots of about 460 KB plus a 32 to 48 KB bootloader fit in 1 MB, but not with much to spare if the image grows.
- **LoRa image transfer, measured or modelled (DOC).**
  - The FUOTASim paper (EU868, 100 to 500 simulated devices): fragments of 51, 115 or 222 bytes depending on data rate; a 50 kB image at DR2 needs about 1,004 downlink packets, and about **17 hours for one device** at the 1% duty cycle. Class B took about 17% longer than Class C but used up to 550 times less energy. The conclusion and results disagree on one 30x figure, and US915 is not covered.
  - A 2026 arXiv paper says a 10 kB update to an edge device took **42 hours** with the plain method and 45 minutes with its proposed one. A 2024 *Sensors* paper says mixing unicast and broadcast can cut update time by two orders of magnitude when there are many nodes (abstract only).
  - A TU Delft thesis found devices that were not being updated still lost packets during a Class B update, because update traffic blocked their slots (abstract). So an update can degrade normal uplinks.
- **Delta updates change the arithmetic (DOC).** A 2025 Politecnico di Torino paper (bpatch) reports 9 to 18 times smaller payloads for typical minor revisions and up to 39,000 times for near-identical images. Applied to the 100 KB case: about 5.6 to 11 KB, or 140 to 280 chunks at 40 bytes, so **about 4 to 8 hours instead of 70** at the repo's 36 chunks per hour (INF). It needs the old image on the collar to match exactly, which makes version reporting (gap 4) a prerequisite. Whether a bootloader supports it was not checked.
- **The slow part is our window, not the rule (INF).** US915 has no duty-cycle limit like EU868's 1%. The 36 chunks per hour comes from the collar listening 500 ms once per 10 minutes. A collar that stays awake while charging, or at the barn, could take an update far faster; none is designed.
- **No vendor detail on how Nofence, Halter, Gallagher or Vence deliver firmware beyond "remotely over cellular"** was found in this pass (Arizona and Nofence manual only).

Additional unknowns: whether a diff tool works with MCUboot or Nordic's bootloader for this board; image size on the real board; whether a charging-time update is practical on animals.

Pass 2 sources: https://devzone.nordicsemi.com/f/nordic-q-a/89237/nrf52840-dfu-with-external-flash · https://devzone.nordicsemi.com/f/nordic-q-a/116704/size-of-build-image-for-mcuboot-with-serial-or-usb-dfu-enabled/526424 · https://devzone.nordicsemi.com/f/nordic-q-a/87683/matter-on-the-nrf52840-is-1mb-a-safe-bet/367158 · https://developer.nordicsemi.com/nRF_Connect_SDK/doc/2.6.0/nrf/protocols/matter/getting_started/hw_requirements.html · https://devzone.nordicsemi.com/f/nordic-q-a/117697/tips-for-reducing-rom-size-ncs-2-7-nrf52840/518708 · https://devzone.nordicsemi.com/f/nordic-q-a/120077/mcuboot-on-nrf5340-only-upgrade-firmware-on-application-core/528599 · https://arxiv.org/pdf/2002.08735 · https://arxiv.org/pdf/2601.18134 · https://pubmed.ncbi.nlm.nih.gov/38610314/ · https://repository.tudelft.nl/file/File_2967359a-7b16-44f9-88fe-d2e50cc3e0e2 · https://iris.polito.it/retrieve/handle/11583/3003934/939252 · https://taoni0718.github.io/assets/paper/tosn24_floraplus.pdf
