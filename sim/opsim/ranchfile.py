"""Ranch files: one TOML file that describes a whole simulated ranch, so any setup we end up with (a real ranch, a
board, a radio, a herd) can be described without code changes.

    opsim --ranch sim/ranches/demo.toml                 # everything from the file
    opsim --ranch sim/ranches/demo.toml --cows 60       # a flag on the command line beats the file
    python -m opsim.ranchfile knobs                     # every knob, its default and what it means
    python -m opsim.ranchfile template > my-ranch.toml  # a file with every knob, ready to edit
    python -m opsim.ranchfile check my-ranch.toml       # typos and bad values, without running

Order: built-in defaults, then the file, then command-line flags. Sections:

    [run]      length, seed, start time, how often the track is written
    [pasture]  size, where it is, troughs, trees, base station, grass
    [herd]     how many, which kinds, where they start, how they respond
    [cows]     the cow model (sim/opsim/cattle/params.py)
    [weather]  a named season, or your own numbers
    [gps]      how good the collar's fixes are
    [firmware] radio, power, GNSS, battery, solar and pulse board (firmware/sim/sim.cpp Params)
    [collar]   the settings the ranch app sends (cue speed, level, report interval) and the movement strategy
    [fence]    how the fake owner moves the fence
    [faults]   base radio outages and reboots, collar resets
"""
from __future__ import annotations

import argparse
import dataclasses
import inspect
import os
import re
import sys
import tomllib
from pathlib import Path

# The repo; OPSIM_ROOT when installed as a package (the VPS installs to /opt, not editable).
ROOT = Path(os.environ.get("OPSIM_ROOT") or Path(__file__).resolve().parents[2])
FIRMWARE_SRC = ROOT / "firmware" / "sim" / "sim.cpp"

# Keys in these sections become command-line options of opsim.run (the dest name), so the file and the flags are
# one set of knobs. Value: (dest, help).
ARGS = {
    "run": {"cows": "cows", "days": "days", "seed": "seed", "species": "species", "start": "start",
            "track_s": "track_s", "speed": "speed"},
    "herd": {"cattle": "cattle", "response": "cow_response"},
    "weather": {"season": "weather"},
    "collar": {"audio_scale": "audio_scale", "level": "level", "training": "training", "report_min": "report_min",
               "motion": "motion"},
    "fence": {"plan": "plan", "size": "size", "zone_w": "zone_w", "shift_m": "shift_m", "move_days": "move_days",
              "edits_per_week": "edits_per_week"},
    "faults": {"outage": "outage", "base_reboot": "base_reboot", "reboots_per_day": "reboots_per_day", "fault": "fault"},
}
EXTRA = {  # keys handled here rather than by a flag
    "pasture": None, "gps": None, "cows": None, "firmware": None,
    "herd": {"start_box": "corner x0, y0, x1, y1 (m) where the herd starts; default the west third of the pasture"},
    "weather": {"custom": "your own season: [tmin C, tmax C, humidity %, cloud 0-1, wind m/s, showers/day, "
                          "shower hours]; beats season"},
}
PASTURE_EXTRA = {"origin": "[lat, lon] of the pasture's south-west corner"}


# ---------------------------------------------------------------- what exists, with defaults and comments
def _comments(path: Path, pattern: str) -> dict[str, str]:
    """name -> the comment on its line, from source code."""
    out = {}
    for line in path.read_text().splitlines():
        m = re.match(pattern, line)
        if m:
            out[m.group(1)] = (m.group(2) or "").strip()
    return out


def cow_knobs() -> dict:
    from .cattle.params import Params
    notes = _comments(Path(inspect.getfile(Params)), r"\s+(\w+): \w+ = [^#]*(?:#\s*(.*))?$")
    return {f.name: (f.default, notes.get(f.name, "")) for f in dataclasses.fields(Params)}


def pasture_knobs() -> dict:
    from .world import Pasture
    notes = _comments(Path(inspect.getfile(Pasture)), r"\s+(\w+): [\w\[\], .]+ = [^#]*(?:#\s*(.*))?$")
    out = {}
    for f in dataclasses.fields(Pasture):
        if not f.init or f.name in ("origin_lat", "origin_lon"):
            continue
        d = f.default
        out[f.name] = ([list(v) for v in d] if isinstance(d, tuple) and d and isinstance(d[0], tuple)
                       else list(d) if isinstance(d, tuple) else d, notes.get(f.name, ""))
    p = Pasture.__dataclass_fields__
    out["origin"] = ([p["origin_lat"].default, p["origin_lon"].default], PASTURE_EXTRA["origin"])
    return out


def gps_knobs() -> dict:
    from .world import GpsModel
    sig = inspect.signature(GpsModel.__init__)
    notes = {"sigma_m": "slow-wandering error, m (1 sd)", "tau_s": "how long that error takes to wander, s",
             "white_m": "fix-to-fix noise, m", "doppler_sigma": "speed noise, m/s",
             "bad_every_h": "a bad-geometry spell starts about this often, h",
             "bad_factor": "error times this during a bad spell",
             "drop_every_h": "a dropout (no fix) starts about this often under open sky, h"}
    return {k: (v.default, notes.get(k, "")) for k, v in sig.parameters.items() if k not in ("self", "n", "rng")}


def firmware_knobs() -> dict:
    """The firmware simulator's settings (radio, power, GNSS, battery, pulse board), parsed from sim.cpp."""
    src = FIRMWARE_SRC.read_text()
    block = src[src.index("struct Params {"):]
    block = block[:block.index("\n};")]
    settable = set(re.findall(r'\{"(\w+)", &Params::', src))
    out, section = {}, ""
    for line in block.splitlines()[1:]:
        line = line.strip()
        if line.startswith("//"):
            section = line[2:].strip()
            continue
        code, _, note = line.partition("//")
        for name, value in re.findall(r"(\w+) = ([-\d.e* ]+?)(?=,|;)", code):
            if name in settable:
                out[name] = (float(eval(value, {"__builtins__": {}})), note.strip() or section)  # "4 * 3600"
    return out


def arg_knobs() -> dict:
    """section -> key -> (default, help) for the keys that are also flags."""
    from . import run
    ap = run.build_parser()
    acts = {a.dest: a for a in ap._actions}
    out = {}
    for sec, keys in ARGS.items():
        out[sec] = {}
        for key, dest in keys.items():
            a = acts[dest]
            d = a.default
            if isinstance(d, list):
                d = list(d)
            out[sec][key] = (d, (a.help or "").replace("%(default)s", str(d)))
    return out


def all_knobs() -> dict:
    k = arg_knobs()
    k.setdefault("herd", {})["start_box"] = (None, EXTRA["herd"]["start_box"])
    k.setdefault("weather", {})["custom"] = (None, EXTRA["weather"]["custom"])
    k["pasture"] = pasture_knobs()
    k["cows"] = cow_knobs()
    k["gps"] = gps_knobs()
    k["firmware"] = firmware_knobs()
    order = ["run", "pasture", "herd", "cows", "weather", "gps", "firmware", "collar", "fence", "faults"]
    return {s: k[s] for s in order}


# ---------------------------------------------------------------- reading a file
class RanchFileError(ValueError):
    pass


def load(path: str | Path) -> dict:
    try:
        data = tomllib.loads(Path(path).read_text())
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise RanchFileError(f"{path}: {e}") from e
    knobs = all_knobs()
    errors = []
    for sec, values in data.items():
        if sec not in knobs:
            errors.append(f"[{sec}] is not a section (sections: {', '.join(knobs)})")
            continue
        if not isinstance(values, dict):
            errors.append(f"{sec} must be a [section]")
            continue
        for key, value in values.items():
            if key not in knobs[sec]:
                close = [k for k in knobs[sec] if k.startswith(key[:4])][:5]
                errors.append(f"[{sec}] {key} is not a knob" + (f" (did you mean {', '.join(close)}?)" if close else ""))
            elif isinstance(knobs[sec][key][0], (int, float)) and not isinstance(knobs[sec][key][0], bool) \
                    and not isinstance(value, (int, float)):
                errors.append(f"[{sec}] {key} should be a number, got {value!r}")
    if errors:
        raise RanchFileError(f"{path}:\n  " + "\n  ".join(errors))
    return data


def merge(files: list[dict]) -> dict:
    """Stack ranch files: a later file's keys win, section by section."""
    out: dict = {}
    for data in files:
        for sec, values in data.items():
            out.setdefault(sec, {}).update(values)
    return out


def apply(ap: argparse.ArgumentParser, data: dict):
    """Make the file's values the parser's defaults, so flags given on the command line still win."""
    defaults = {}
    for sec, keys in ARGS.items():
        for key, dest in keys.items():
            if key in data.get(sec, {}):
                v = data[sec][key]
                if dest == "outage":
                    v = [x if isinstance(x, str) else f"{x[0]}:{x[1]}" for x in v]
                defaults[dest] = v
    defaults["cow"] = [f"{k}={v}" for k, v in data.get("cows", {}).items()]
    defaults["set"] = [f"{k}={v}" for k, v in data.get("firmware", {}).items()]
    p = dict(data.get("pasture", {}))
    origin = p.pop("origin", None)
    if origin is not None and "origin" not in defaults:
        defaults["origin"] = f"{origin[0]},{origin[1]}"
    for key in ("water", "base"):
        if key in p:
            p[key] = tuple(p[key])
    for key in ("shade", "more_water"):
        if key in p:
            p[key] = tuple(tuple(v) for v in p[key])
    defaults["pasture_kw"] = p
    defaults["gps_kw"] = dict(data.get("gps", {}))
    defaults["start_box"] = data.get("herd", {}).get("start_box")
    if "custom" in data.get("weather", {}):
        defaults["weather_custom"] = data["weather"]["custom"]
    ap.set_defaults(**defaults)


# ---------------------------------------------------------------- printing
def _toml(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return f'"{v}"'
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return f"{v:.1f}"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml(x) for x in v) + "]"
    return str(v)


def template() -> str:
    lines = [f"# Every knob of the simulated ranch, at its default (python -m opsim.ranchfile template). Delete what you don't",
             "# change; a key you leave out keeps its default.", ""]
    for sec, keys in all_knobs().items():
        lines.append(f"[{sec}]")
        for key, (default, note) in keys.items():
            v = _toml(default)
            text = f"{key} = {v}" if v else f"# {key} ="
            lines.append(f"{text:<40} # {note}" if note else text)
        lines.append("")
    return "\n".join(lines)


def knobs_table() -> str:
    out = []
    for sec, keys in all_knobs().items():
        out.append(f"[{sec}]  ({len(keys)})")
        for key, (default, note) in keys.items():
            out.append(f"  {key:<22} {_toml(default) or '-':<22} {note}")
        out.append("")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="ranch files for the simulator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("knobs", help="list every knob")
    sub.add_parser("template", help="print a ranch file with every knob at its default")
    c = sub.add_parser("check", help="check ranch files")
    c.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "knobs":
        print(knobs_table())
    elif a.cmd == "template":
        print(template())
    else:
        bad = 0
        for f in a.files:
            try:
                load(f)
                print(f"{f}: ok")
            except RanchFileError as e:
                print(e)
                bad += 1
        sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
