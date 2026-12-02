"""Raw data a run keeps for analysis, as CSV in the run folder.

track.csv   every --track-s seconds per collar: true and GPS position, what the collar thinks, power totals
pulses.csv  every discharge, with what the cow was really doing
events.csv  every event the base received, with how late it arrived

gnss_s counts seconds the GPS receiver was on, mah_* are totals since the run started. Model values are guesses
(sim/docs/simulator.md): this data tests the firmware, it doesn't predict real cattle.
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

TRACK = ["t_s", "cow", "x", "y", "gps_x", "gps_y", "gps_valid", "speed", "state", "margin_m", "fence", "gnss_on",
         "gnss_s", "buzzer_hz", "soc", "mah_used", "mah_solar", "audio", "pulses"]
PULSES = ["t_s", "cow", "commanded", "energy_j", "audio_ms", "state", "zone", "event", "x", "y", "speed",
          "truly_standing", "truly_heading_in"]
EVENTS = ["rx_s", "event_s", "cow", "name", "value", "seq"]


class DataLog:
    def __init__(self, out: Path, n: int, every_s: int, append: bool = False):
        self.every, self.gnss_s = every_s, np.zeros(n)
        self.files = {}
        for name, header in (("track", TRACK), ("pulses", PULSES), ("events", EVENTS)):
            path = out / f"{name}.csv"
            fresh = not (append and path.exists())
            f = open(path, "w" if fresh else "a", newline="")
            w = csv.writer(f)
            if fresh:
                w.writerow(header)
            self.files[name] = (f, w)

    def row(self, name: str, values):
        self.files[name][1].writerow(values)

    def track(self, k: int, o, herd, gps_x, gps_y, valid):
        self.gnss_s += o["gnss_on"]
        if not self.every or k % self.every:
            return
        for i in range(len(self.gnss_s)):
            self.row("track", [k, i, f"{herd.x[i]:.1f}", f"{herd.y[i]:.1f}", f"{gps_x[i]:.1f}", f"{gps_y[i]:.1f}",
                               int(valid[i]), f"{herd.speed[i]:.2f}", o["state"][i], f"{o['margin_m'][i]:.1f}",
                               o["fence_version"][i], o["gnss_on"][i], int(self.gnss_s[i]), o["buzzer_hz"][i],
                               f"{o['soc'][i]:.3f}", f"{o['mah_used'][i]:.1f}", f"{o['mah_solar'][i]:.1f}",
                               o["audio_cues"][i], o["pulses"][i]])

    def flush(self):
        for f, _ in self.files.values():
            f.flush()

    def close(self):
        for file, _ in self.files.values():
            file.close()
