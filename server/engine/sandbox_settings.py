"""Catalogue and validation for browser-controlled simulator scenarios."""
from datetime import datetime
from functools import lru_cache
import math
import re

import numpy as np

from opcodec import Config
from opsim import ranchfile
from opsim.cattle import classes
from opsim.run import build_parser

# The browser can inspect every setting. Operational limits reflect the shared runner.
FIXED = {
    ("run", "species"): "Hosted scenarios use the cattle model.",
    ("run", "track_s"): "The hosted app keeps collar report history; raw truth tracks are available with the local runner.",
}
# A visitor shouldn't reach the end of their ranch (owner, 2026-12-04; it was 60 days). A year still bounds the
# history one ranch can pile up.
RUN_DAYS = 365
_LEGACY_RUN_DAYS = 60


def scenario_end(origin: int, saved: int | None, days: float, overrides: dict) -> int:
    """Extend the old default on wake while keeping explicitly chosen durations."""
    current = origin + int(days * 86400)
    if saved is None or (saved == origin + _LEGACY_RUN_DAYS * 86400
                         and "days" not in overrides.get("run", {})):
        return current
    return saved

RANGES = {
    ("run", "cows"): (1, 50), ("run", "days"): (1 / 24, 365), ("run", "speed"): (1, 240),
    ("run", "seed"): (0, 2**32 - 1), ("pasture", "grass_seed"): (0, 2**32 - 1),
    ("pasture", "width"): (100, 10000), ("pasture", "height"): (100, 10000),
    ("pasture", "margin"): (0, 10000), ("pasture", "cell"): (1, 500), ("pasture", "cell_kg"): (0.01, 1000),
    ("firmware", "sf"): (5, 12), ("firmware", "bw_hz"): (7800, 500000),
    ("firmware", "batt_mah"): (100, 20000), ("firmware", "soc0"): (0, 1),
    ("firmware", "vbat"): (1, 10), ("firmware", "pl_exp"): (1, 8),
    ("firmware", "charger_eff"): (0.01, 1), ("firmware", "load_fraction"): (0, 1),
    ("firmware", "motion_mode"): (0, 1), ("firmware", "base_down"): (0, 1),
    ("firmware", "track_window_s"): (1, 180), ("firmware", "track_dist_m"): (0.1, 100),
    ("firmware", "ttff_hot_ms"): (0, 600000), ("firmware", "ttff_cold_ms"): (0, 600000),
    ("collar", "audio_scale"): (5, 20), ("collar", "level"): (1, 3), ("collar", "report_min"): (1, 60),
    ("fence", "zone_w"): (5, 50), ("fence", "size"): (0.2, 4), ("fence", "move_days"): (0.05, 60),
    ("fence", "edits_per_week"): (0, 100), ("fence", "shift_m"): (0, 2000),
    # The model divides by these, so zero is not allowed.
    ("cows", "forage_pull"): (0.01, 40), ("cows", "memory_half_life_d"): (0.01, 20),
    ("gps", "tau_s"): (1, 1200), ("gps", "bad_every_h"): (0.01, 1e6), ("gps", "drop_every_h"): (0.01, 1e6),
}


# The settings file's own notes speak of the command line; these say what the setting does in the app.
APP_HELP = {
    ("run", "days"): "Simulated days until the run ends and you start over",
    ("run", "start"): "The ranch's first date and time (UTC)",
    ("run", "speed"): "Times real time",
}


@lru_cache(maxsize=1)
def catalogue() -> dict:
    actions = {action.dest: action for action in build_parser()._actions}
    result = {}
    for section, values in ranchfile.all_knobs().items():
        result[section] = {}
        for name, (default, description) in values.items():
            key = (section, name)
            action = actions.get(ranchfile.ARGS.get(section, {}).get(name))
            kind = {bool: "boolean", int: "integer", float: "number", str: "text", list: "array"}.get(type(default))
            if kind is None:
                kind = ("array" if key in (("herd", "start_box"), ("weather", "custom"))
                        else "number" if key == ("run", "days") else "integer" if key == ("run", "speed") else "text")
            result[section][name] = {
                "default": default, "help": APP_HELP.get(key, description), "type": kind, "fixed": FIXED.get(key),
                "choices": list(action.choices) if action and action.choices else [],
                "range": RANGES.get(key),
            }
    return result


def numeric(value, lo=-1e7, hi=1e7):
    return type(value) in (int, float) and lo <= value <= hi and math.isfinite(value)


FAULT_RE = re.compile(r"^(base_off|gps_off|pulse_fault|muddy_panel|failing_battery):\d{1,4}(\.\d+)?"
                      r"(:\d{1,4}(\.\d+)?(:\d{1,3})?)?$")


def validate_array(section, name, value):
    if not isinstance(value, list):
        return False
    key = (section, name)
    if key == ("faults", "outage"):
        return len(value) <= 24 and all(
            isinstance(pair, list) and len(pair) == 2 and all(numeric(n, 0, 1440) for n in pair)
            and pair[1] > 0 for pair in value
        )
    if key == ("faults", "fault"):  # E3: "KIND:START_H[:HOURS[:COLLAR]]" (sim/opsim/faults.py)
        return len(value) <= 24 and all(isinstance(f, str) and FAULT_RE.match(f) for f in value)
    if key == ("faults", "base_reboot"):
        return len(value) <= 24 and all(numeric(n, 0, 1440) for n in value)
    if name in ("more_water", "shade"):
        return len(value) <= 32 and all(
            isinstance(pair, list) and len(pair) == 2 and all(numeric(n, -10000, 10000) for n in pair) for pair in value
        )
    count = {"start_box": 4, "custom": 7}.get(name, 2)
    if len(value) != count or not all(numeric(n, -20000, 20000) for n in value):
        return False
    if name == "origin":
        return -85 <= value[0] <= 85 and -180 <= value[1] <= 180
    if name == "custom":
        return (-70 <= value[0] <= value[1] <= 70 and 0 <= value[2] <= 100 and 0 <= value[3] <= 1
                and all(0 <= n <= 100 for n in value[4:]))
    return True


def validate(overrides: dict):
    known = catalogue()
    for section, values in overrides.items():
        if section not in known or not isinstance(values, dict):
            raise ValueError(f"Unknown settings section: {section}")
        for name, value in values.items():
            k = known[section].get(name)
            label = f"{section}.{name}"
            if k is None:
                raise ValueError(f"Unknown setting: {label}")
            if k["fixed"]:
                raise ValueError(f"{label}: {k['fixed']}")
            kind = k["type"]
            if kind in ("number", "integer"):
                if section == "firmware":
                    default = k["default"]
                    lower = 0.00001 if name.startswith("tau_") else 0 if default >= 0 else -200
                    upper = max(1, default * 10) if name.startswith("tau_") else max(100, default * 10)
                    bounds = k["range"] or (lower, upper)
                else:
                    bounds = k["range"] or ((0, max(10, k["default"] * 10))
                                             if section in ("cows", "gps") else (-1e7, 1e7))
                ok = numeric(value, *bounds) and (kind != "integer" or type(value) is int)
            elif kind == "array":
                ok = validate_array(section, name, value)
            elif kind == "boolean":
                ok = type(value) is bool
            else:
                ok = isinstance(value, str) and len(value) <= 80
            if not ok or (k["choices"] and value not in k["choices"]):
                raise ValueError(f"Invalid value for {label}")
            if label == "run.start":
                if not 2020 <= datetime.fromisoformat(value).year <= 2070:
                    raise ValueError("Start year must be 2020–2070")


def validate_run(data):
    """Check dependencies and resource limits using the merged preset and overrides."""
    pasture = data.get("pasture", {})
    width, height, cell = (pasture.get(name, default) for name, default in
                           (("width", 600), ("height", 400), ("cell", 10)))
    margin = pasture.get("margin", 0)
    edge = int(round(margin / cell))
    cells = (int(width / cell) + 2 * edge) * (int(height / cell) + 2 * edge)
    if min(width, height) < cell or cells > 250_000:
        raise ValueError("Pasture needs at least one cell per side and can have at most 250,000 cells")
    box = data.get("herd", {}).get("start_box")
    if box and not (0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height
                    and box[2] - box[0] >= 20 and box[3] - box[1] >= 20):
        raise ValueError("Herd starting area must be inside the pasture and at least 20 m per side")
    classes.parse(data.get("herd", {}).get("cattle", "dry"), data.get("run", {}).get("cows", 10),
                  np.random.default_rng(0))
    cows = data.get("run", {}).get("cows", 10)
    for f in data.get("faults", {}).get("fault", []) or []:  # a fault for a collar the ranch hasn't got stops it starting
        parts = str(f).split(":")
        if len(parts) == 4 and int(parts[3]) >= cows:
            raise ValueError(f"Fault {f}: there is no collar {parts[3]} in a herd of {cows} (collars count from 0)")
    collar = data.get("collar", {})
    if errs := Config(1, collar.get("audio_scale", 10), collar.get("level", 1),
                      int(collar.get("training", False)), collar.get("report_min", 10), 5).validate():
        raise ValueError("; ".join(errs))


def hosted_preset(presets, name):
    if name == "empty":
        return {}
    data = ranchfile.load(presets / f"{name}.toml")
    run = data.setdefault("run", {})
    run.setdefault("days", RUN_DAYS)
    run["track_s"] = 0
    run["cows"] = min(run.get("cows", 10), 50)
    data.setdefault("fence", {})["plan"] = "static"
    return data


def scenario_data(presets, name, overrides):
    data = hosted_preset(presets, name)
    herd = data.get("herd", {})
    if ("cows" in overrides.get("run", {}) and "cattle" not in overrides.get("herd", {})
            and "=" in herd.get("cattle", "")):
        # Changing size alone keeps the herd mixed rather than retaining the original fixed counts.
        if overrides["run"]["cows"] != data["run"]["cows"]:
            herd["cattle"] = "mixed"
    return ranchfile.merge([data, overrides])
