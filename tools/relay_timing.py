#!/usr/bin/env python3
"""Estimate an isolated Fencecraft radio exchange with zero, one or two fixed relays."""
from __future__ import annotations

import argparse
from dataclasses import dataclass

from airtime import (
    ACK_LEN,
    DEFAULT_BW_HZ,
    DEFAULT_SF,
    HDR,
    STATUS_LEN,
    TAG,
    fence_frames,
    lora_airtime_ms,
)

EVENT_LEN = HDR + 16 + TAG
RX_OPEN_MS = 1000
RX_CLOSE_MS = RX_OPEN_MS + 500
RX_MORE_MS = 400
BASE_DELAY_MS = 1020


@dataclass
class Exchange:
    airtime_ms: int = 0
    largest_frame_bytes: int = 0
    uplink_at_ms: int | None = None
    first_downlink_ms: int | None = None
    downlinks_delivered: int = 0
    complete: bool = False
    outcome: str = ""


def exchange(
    relays: int,
    downlink_sizes: list[int],
    *,
    uplink_size: int = STATUS_LEN,
    envelope_bytes: int = 16,
    turnaround_ms: int = 20,
    ready_ms: int = 0,
    align_window: bool = True,
    uplink_outage: int | None = None,
    downlink_outage: int | None = None,
    busy_spans: tuple[tuple[int, int], ...] = (),
    reserve_downlink: bool = False,
    sf: int = DEFAULT_SF,
    bw_hz: int = DEFAULT_BW_HZ,
) -> Exchange:
    """Times are relative to the collar's original uplink end.

    Relayed frames use a hypothetical outer envelope of constant size on every link.
    The chain serializes one complete frame before launching the next.
    The last hop must complete in the receive window as a conservative hardware bound.
    """
    if relays not in (0, 1, 2):
        raise ValueError("relay count must be 0, 1 or 2")
    if min(envelope_bytes, turnaround_ms, ready_ms) < 0:
        raise ValueError("timing and envelope inputs must be nonnegative")

    if any(start >= end for start, end in busy_spans):
        raise ValueError("busy intervals must have positive length")
    busy = sorted(busy_spans)
    links = relays + 1
    result = Exchange()

    def air_bytes(inner_size: int) -> int:
        return inner_size + (envelope_bytes if relays else 0)

    def transmit(size: int) -> int:
        on_air = air_bytes(size)
        duration = lora_airtime_ms(on_air, sf, bw_hz)
        result.airtime_ms += duration
        result.largest_frame_bytes = max(result.largest_frame_bytes, on_air)
        return duration

    def conflict(start: int, end: int) -> bool:
        return any(start < busy_end and busy_start < end for busy_start, busy_end in busy)

    up_end = -lora_airtime_ms(air_bytes(uplink_size), sf, bw_hz)
    for link in range(1, links + 1):
        start = up_end + (turnaround_ms if link > 1 else 0)
        up_end = start + transmit(uplink_size)
        if uplink_outage == link or conflict(start, up_end):
            cause = "outage" if uplink_outage == link else "channel conflict"
            result.outcome = f"uplink lost at link {link} ({cause})"
            return result
    result.uplink_at_ms = up_end

    # The base's staged data or durable-store confirmation becomes ready after uplink arrival.
    # For a fixed path the base can instead offset the first send by the last hop's transit time.
    down_ready = up_end + max(ready_ms, turnaround_ms)
    open_until = RX_CLOSE_MS
    for index, size in enumerate(downlink_sizes):
        duration = lora_airtime_ms(air_bytes(size), sf, bw_hz)
        to_last_hop = relays * (duration + turnaround_ms)
        if index == 0:
            earliest = BASE_DELAY_MS - to_last_hop if align_window else up_end + BASE_DELAY_MS
            down_ready = max(down_ready, earliest)
        if reserve_downlink:
            # An optimistic slot planner knows these occupied spans before scheduling a whole frame.
            # The model treats every listed span as audible on every hop.
            transit = to_last_hop + duration
            for busy_start, busy_end in busy:
                if down_ready + transit <= busy_start:
                    break
                if down_ready < busy_end:
                    down_ready = busy_end
        end = down_ready
        for link in range(links, 0, -1):
            start = end
            end = start + transmit(size)
            if downlink_outage == link or conflict(start, end):
                cause = "outage" if downlink_outage == link else "channel conflict"
                result.outcome = f"downlink lost at link {link} ({cause})"
                return result
            if link > 1:
                end += turnaround_ms
        if index == 0:
            result.first_downlink_ms = start
        if start < RX_OPEN_MS or end > open_until:
            result.outcome = f"frame {index + 1} missed receive window"
            return result
        result.downlinks_delivered += 1
        if index + 1 < len(downlink_sizes):
            open_until = max(open_until, end + RX_MORE_MS)
        down_ready = end + turnaround_ms
    result.complete = True
    result.outcome = "delivered"
    return result


def busy_span(arg: str) -> tuple[int, int]:
    try:
        start, end = map(int, arg.split(":"))
        if start < end:
            return start, end
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("use START:END in milliseconds with START < END")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downlink", choices=("ack", "fence"), default="fence")
    parser.add_argument("--corners", type=int, choices=range(3, 65), default=64, metavar="3..64")
    parser.add_argument("--envelope-bytes", type=int, default=16, help="assumed per-frame overhead on a relay route")
    parser.add_argument("--turnaround-ms", type=int, default=20)
    parser.add_argument("--ready-ms", type=int, default=0, help="time from base RX to queued downlink or durable event ACK")
    parser.add_argument("--outage-link", type=int, choices=(1, 2, 3), help="failed link, numbered outward from the collar")
    parser.add_argument("--outage-direction", choices=("both", "up", "down"), default="both")
    parser.add_argument("--busy", type=busy_span, action="append", default=[], metavar="START:END",
                        help="occupied interval in milliseconds after the original uplink end; repeat as needed")
    parser.add_argument("--reserve-downlink", action="store_true",
                        help="schedule around known busy intervals before starting each full hop chain")
    parser.add_argument("--sf", type=int, choices=(8, 9), default=DEFAULT_SF)
    args = parser.parse_args()
    if min(args.envelope_bytes, args.turnaround_ms, args.ready_ms) < 0:
        parser.error("envelope bytes, turnaround and readiness delay must be nonnegative")
    fence = args.downlink == "fence"
    print("Relays  Schedule      Base RX   Collar RX  Frames   TX ms  Max B  Result")
    for relays in range(3):
        if args.outage_link and args.outage_link > relays + 1:
            continue
        for align in ((False, True) if relays else (False,)):
            r = exchange(
                relays,
                fence_frames(args.corners) if fence else [ACK_LEN],
                uplink_size=STATUS_LEN if fence else EVENT_LEN,
                envelope_bytes=args.envelope_bytes,
                turnaround_ms=args.turnaround_ms,
                ready_ms=args.ready_ms,
                align_window=align,
                uplink_outage=args.outage_link if args.outage_direction in ("both", "up") else None,
                downlink_outage=args.outage_link if args.outage_direction in ("both", "down") else None,
                busy_spans=tuple(args.busy),
                reserve_downlink=args.reserve_downlink,
                sf=args.sf,
            )
            base_rx = "-" if r.uplink_at_ms is None else str(r.uplink_at_ms)
            collar_rx = "-" if r.first_downlink_ms is None else str(r.first_downlink_ms)
            print(f"{relays:6}  {'aligned' if align else 'base wait':11} {base_rx:>8}  {collar_rx:>9} "
                  f"{r.downlinks_delivered:7} {r.airtime_ms:7} {r.largest_frame_bytes:6}  {r.outcome}")


if __name__ == "__main__":
    main()
