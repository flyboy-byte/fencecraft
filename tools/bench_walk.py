#!/usr/bin/env python3
"""Radio and GPS walk with two blank boards (firmware/collar/README.md).

  tools/bench_walk.py PORT start [seconds]   ping on, then save every line live (TRANSMITS: LoRa antenna on first)
  tools/bench_walk.py PORT watch [seconds]   save live lines without starting it again
  tools/bench_walk.py PORT pull              save the board's own ping log and gps log

Saves to runs/bench/walks/ (git-ignored): these are real positions. Prints counts and signal, never positions.
"""
import pathlib
import sys
import time

import serial

PING = "wall_time,kind,t_ms,seq,fix,lat_e7,lon_e7,sats,rssi_dbm,snr_db,other_heard,other_rssi_dbm"
GPS = "t_ms,fix,lat_e7,lon_e7,sats,hdop_x100"


def main():
    port, what = sys.argv[1:3]
    seconds = float(sys.argv[3]) if len(sys.argv) > 3 else 1e9
    out = pathlib.Path(__file__).resolve().parent.parent / "runs/bench/walks"
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"{time.strftime('%Y%m%d-%H%M%S')}-{port.rsplit('_', 1)[-1].split('-')[0]}"
    s = serial.Serial(port, 115200, timeout=0.3)
    s.write(b"\r")
    time.sleep(0.3)
    s.reset_input_buffer()

    def lines(until, end=None):
        while time.time() < until:
            line = s.readline().decode("utf8", "replace").strip()
            if line:
                yield line
            if end and end in line:
                return

    if what == "pull":
        for cmd, commas, head in (("ping log", 10, PING), ("gps log", 5, GPS)):
            s.write(cmd.encode() + b"\r")
            got, last = [], ""
            for last in lines(time.time() + 90, f"{cmd} end"):
                # a board still pinging prints live tx/rx lines in between
                if last.count(",") == commas and (commas == 5 or last.startswith("log,")):
                    got.append(last if commas == 5 else "," + last)
            path = pathlib.Path(f"{stem}-{cmd.replace(' ', '-')}.csv")
            path.write_text("\n".join([head, *got]) + "\n")
            print(f"{len(got)} rows saved to {path}; the board says: {last}")
        return
    path = pathlib.Path(f"{stem}-live.csv")
    if what == "start":
        s.write(b"ping on\r")
    n = {"tx": 0, "rx": 0, "txfail": 0}
    with path.open("w") as f:
        print(PING, file=f)
        for line in lines(time.time() + seconds):
            kind = line.split(",")[0]
            if kind not in n or line.count(",") != 10:
                continue
            n[kind] += 1
            print(f"{time.time():.1f},{line}", file=f, flush=True)
            x = line.split(",")
            print(f"{time.strftime('%T')} {kind} fix {x[3]} sats {x[6]}"
                  + (f" rssi {x[7]} snr {x[8]}" if kind == "rx" else "") + f" other heard {x[9]} at {x[10]}", flush=True)
    print(f"{n} saved to {path}")


if __name__ == "__main__":
    main()
