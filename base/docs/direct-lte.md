# Could this ranch run without a base?

PROPOSED by Codex, 2026-12-21. Logan wants LoRa for now and direct LTE kept viable.
Decision 136 still governs. Keep the Wio and T096 pairing and range work. Decision 144 concerns
cellular backhaul at the base. That still needs a LoRa receiver on the ranch.

A direct collar would contact the hosted engine itself. No on-ranch receiver, mast, gateway power
or base subscription. Each collar needs its own modem, antenna, power supply suited to its peaks,
network service and device identity. Plan for a different board. A software setting alone cannot
convert the existing LoRa hardware. Evaluate LTE-M and NB-IoT separately where service is available.

## Preserve one product

Keep the same animal records, fence geometry, move logic and local collar decisions. An outage
can delay an alert or a new fence. Keep the last valid local fence and existing safety behavior.
Never require a server round trip to make a local decision.

| Responsibility today | Direct path to prototype |
|---|---|
| `firmware/common/src/collar.cpp` sends to a base and requests a 500 ms window after 1 s | Split payload scheduling from link timing. Keep this exchange in the LoRa adapter. A cellular worker owns attach, bounded retries, upload and reply without blocking the collar loop. |
| `base/agent/core.py` and the base radio store events before acknowledging them | Keep unconfirmed events across reset. Give each upload a stable identity. Acknowledge only after the server commits it. Retrying after a lost reply must produce one stored event. |
| `server/engine/ingest.py` tracks a station and its ordered store, and applies status, event and delivery reports | Add a separate authenticated per-device inbox. Reuse the application logic after validating device and ranch. Do not issue a station credential to a collar or pretend cellular signal is LoRa SNR. |
| `server/engine/fences.py` computes desired downlinks and tracks delivery | Return only this device's pending work on check-in. Keep received, staged, activated and observed inside separate. An HTTP success alone proves none of them. |
| The phone shows base health and individual freshness | Show link type and last contact per device. Hide base alarms on direct-only ranches. A mixed herd still needs confirmation from every relevant collar. |

Start with one active route per collar. Switch at provisioning, with the same ranch and animal history.
Record the last active fence and pending work. Drain or reconcile pending events, retire the old
delivery route, then verify the new route reports the same identity and full fence version. Reject
late work from the old route. Roll back under supervision if confirmation fails. Leave automatic
dual-radio failover for a separate decision.

## First proof before a board redesign

1. Replay an identical fence change, status sequence and event through today's simulator and a host-only
   cellular client. Use a disposable ranch. Lose the reply after commit, reboot during download, change
   the pending version while offline, then reconnect. Compare the stored event count, active fence,
   outstanding work and move status. Reject access to another collar. No duplicate or stale activation.
2. Test an inert modem logger beside the LoRa collar at collar height along the same routes and times.
   Include draws, troughs, tree cover and known dead spots. Log attempts, successful uploads, longest
   gap, request-to-confirmation time, retries, battery-side energy and minimum supply voltage.
   Include a deliberate coverage loss and recovery. A phone signal check only screens sites.
3. Repeat at the normal reporting cadence and during guided moves. A ten-minute polling interval gives
   144 scheduled contacts a day. A one-minute interval gives 1,440. Urgent events and retries add more.
   Compare the slowest collar in each herd move as well as typical latency. Verify local operation
   during outages and reconcile delayed reports. Keep field results separate from simulated ones.

## Compare a specific deployment

Run from the repository root. These are invented arithmetic examples, not quotes.

```sh
python tools/direct_lte.py --head 10 50 --months 36 --site 600 --site-month 10 --collar-delta 15 --line-month 1
```

The example avoids $960 in shared costs. Direct service and hardware cost $510 for ten collars
and $2,550 for fifty. `parity_line_usd_month` is the maximum monthly per-collar price at equal cost.
A negative value means even free service would not close the hardware gap. Count every site and
repeater actually avoided. Exclude sunk costs. For a mixed ranch retaining the base, credit only
sites really removed. Rerun separately for each tariff tier, replacement schedule and service area.
Simple totals omit financing and resale.

For measured power add all six flags. Use battery-side mWh over the same day, with comparable GPS
and activity. `--daily` includes all existing collar loads. `--radio` subtracts only the LoRa load that
disappears. `--harvest` is usable solar energy. Add LTE `--idle` for the day and `--session` above idle
times `--sessions`, counting failed attempts and recovery. Avoid counting standby twice.
`max_session_mwh` is the break-even average per attempt. Negative means a deficit before any attempt.
A positive daily balance still needs separate peak-current and consecutive dark-day tests.

Revisit decision 136 when the same routes have comparable results. Prefer direct LTE where it
meets the ranch's outage and move requirements, survives the winter energy test and costs less
than the infrastructure actually avoided. Where neither link works reliably, record the gap.
