"""Bases a ranch needs (ROADMAP Phase 3): enough for every collar on the land to reach one, and enough slots and airtime
for every collar it serves. Worked out from the simulator's own radio model (firmware/sim/sim.cpp `Params`: log-distance
path loss, per-frame log-normal shadowing, the SX1262's sensitivity), not by running it.

    python tools/bases_needed.py --land 600x400 --cows 40              # one field
    python tools/bases_needed.py --land 8000x5000 --cows 300           # a whole ranch, metres
    python tools/bases_needed.py --ranch sim/ranches/nm-dry-cows.toml  # land, herd, reports and radio from the file

Ranch files resolve through the simulator's parser. Explicit --cows and --report-min override the file. SF/BW
set airtime; receiver sensitivity remains the explicit sens_dbm model input, not an automatic radio characterization.

What it assumes, and what it leaves out:
- Flat open land, as in the simulator; the base on its 5 dBi mast antenna. Hills, draws and trees block LoRa and
  are not in the model, so a real ranch needs a site walk; this is the floor.
- A collar is covered where at most `--loss` of its frames are lost to range (default 5 %). Uplink loss is not a fence
  failure (the fence runs on the collar), it is late news in the app.
- One base serves at most as many collars as its uplink slots allow with `--slot-share` of collars sharing a slot
  (collar.cpp schedule_status: 500 ms slots over two report intervals), and a whole-herd move's offered airtime
  (tools/airtime.py) stays under `--max-load` of the channel at `--move-report-min`. Defaults: 3-minute move reports
  and 15 % offered load, the working values of guided-move.md "Move mode numbers" (PROPOSED; the rate is still open,
  #108). Those two settings decide most of the collar limit, so the report prints them.
- Bases each have their own channel; repeaters (#22 star + 1-2 hops) are not counted, they would replace a base where a
  mast has no power or internet.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from statistics import NormalDist

import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box
from shapely.ops import nearest_points

sys.path.insert(0, str(Path(__file__).resolve().parent))
from airtime import DEFAULT_BW_HZ, DEFAULT_SF, SLOT_S, workload  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Radio:
    """Defaults of firmware/sim/sim.cpp Params (tests/test_bases_needed.py reads them from there)."""
    tx_dbm: float = 20
    gain_collar_dbi: float = -2
    gain_base_dbi: float = 5
    pl_1m_db: float = 40
    pl_exp: float = 2.9
    shadow_db: float = 6
    sens_dbm: float = -124

    @property
    def budget_db(self) -> float:
        """Path loss the median frame can take and still be heard."""
        return self.tx_dbm + self.gain_collar_dbi + self.gain_base_dbi - self.sens_dbm

    def loss_at(self, d_m: float) -> float:
        """Share of frames lost to range at d_m (the shadowing pushes the frame below sensitivity)."""
        pl = self.pl_1m_db + 10 * self.pl_exp * math.log10(max(d_m, 1.0))
        if not self.shadow_db:
            return float(pl > self.budget_db)
        return NormalDist().cdf((pl - self.budget_db) / self.shadow_db)

    def reach_m(self, loss: float) -> float:
        """Distance at which `loss` of frames are lost."""
        margin = NormalDist().inv_cdf(1 - loss) * self.shadow_db
        return 10 ** ((self.budget_db - margin - self.pl_1m_db) / (10 * self.pl_exp))


def radio_from_params(params: dict[str, float]) -> Radio:
    """Resolve the same explicit radio overrides for CLI and ranch-year estimates."""
    default = Radio()
    values = {name: params[name] for name in Radio.__dataclass_fields__ if name != "tx_dbm" and name in params}
    return Radio(tx_dbm=min(params.get("tx_dbm_collar", default.tx_dbm),
                            params.get("tx_dbm_base", default.tx_dbm)), **values)


def sim_radio_defaults(path: Path = ROOT / "firmware/sim/sim.cpp") -> dict[str, float]:
    """The Params defaults as written in sim.cpp, so this tool can't drift from the simulator."""
    text = path.read_text()
    out = {}
    for name, value in re.findall(r"\b(\w+) = (-?\d+(?:\.\d+)?)", text[text.index("struct Params"):]):
        out.setdefault(name, float(value))
    return out


def collars_per_base(report_min: float, slot_share: float, max_load: float, sf: int = DEFAULT_SF, bw: int = DEFAULT_BW_HZ,
                     move_report_min: float = 2.0, verts: int = 20) -> int:
    """The most collars one base serves: slots (the chance a collar shares its slot with another stays under
    slot_share) and a move's airtime (under max_load of the channel), whichever is smaller."""
    if workload(1, move_report_min, 0, verts, sf, bw)["load"] > max_load:
        return 0
    slots = report_min * 60 / SLOT_S
    by_slots = 1 + int(math.log(1 - slot_share) / math.log(1 - 1 / slots))
    n = 1
    while n < by_slots and workload(n + 1, move_report_min, 0, verts, sf, bw)["load"] <= max_load:
        n += 1
    return n


def place_bases(land, reach_m: float, step_m: float | None = None) -> list[tuple[float, float]]:
    """Bases on the land so every ground point (sampled every `step_m`) is within reach of one. Tries a greedy cover
    and square and hex layouts at several offsets, drops any base the others make spare, and keeps the fewest. Not
    proven optimal; on plain shapes it lands on the textbook disc-cover counts. Placed at 97 % of the reach so the
    gaps between sample points stay inside the loss target too."""
    step = step_m or max(reach_m / 8, 10.0)
    r = reach_m * 0.97
    pts = _ground(land, step)
    if not len(pts):
        c = land.representative_point()
        return [(c.x, c.y)]
    tries = [_greedy(land, pts, r, step)]
    for pitch_x, pitch_y, shift in ((r * math.sqrt(2), r * math.sqrt(2), 0.0),          # square
                                    (r * math.sqrt(3), r * 1.5, r * math.sqrt(3) / 2)):  # hex
        for fx in (0.0, 0.25, 0.5, 0.75):
            for fy in (0.0, 0.25, 0.5, 0.75):
                sites = _lattice(land, pts, r, pitch_x, pitch_y, shift, fx, fy)
                if sites is not None:
                    tries.append(sites)
    best = min((_prune(pts, s, r) for s in tries), key=len)
    return [(float(x), float(y)) for x, y in best]


def _ground(land, step: float) -> np.ndarray:
    minx, miny, maxx, maxy = land.bounds
    xs, ys = np.meshgrid(_grid(minx, maxx, step), _grid(miny, maxy, step))
    xs, ys = xs.ravel(), ys.ravel()
    inside = shapely.covers(land, shapely.points(xs, ys))
    return np.column_stack([xs[inside], ys[inside]])


def _cover(pts: np.ndarray, sites: np.ndarray, r: float) -> np.ndarray:
    """cover[i, j]: site i reaches ground point j."""
    d2 = ((sites[:, None, :] - pts[None, :, :]) ** 2).sum(-1)
    return d2 <= r * r


def _prune(pts: np.ndarray, sites: np.ndarray, r: float) -> np.ndarray:
    """Drop bases the others make spare (fewest-covering first)."""
    cov = _cover(pts, sites, r)
    keep = np.ones(len(sites), dtype=bool)
    for i in np.argsort(cov.sum(1)):
        keep[i] = False
        if not keep.any() or not cov[keep].any(0).all():
            keep[i] = True
    return sites[keep]


def _lattice(land, pts, r, pitch_x, pitch_y, shift, fx, fy) -> np.ndarray | None:
    """A regular layout; a site off the land moves to the nearest point on it. None if that leaves a gap."""
    minx, miny, maxx, maxy = land.bounds
    sites, row = [], 0
    y = miny - pitch_y + fy * pitch_y
    while y <= maxy + pitch_y:
        x = minx - pitch_x + fx * pitch_x + (shift if row % 2 else 0.0)
        while x <= maxx + pitch_x:
            p = Point(x, y)
            if land.distance(p) <= r:
                if not land.covers(p):
                    p = nearest_points(land, p)[0]
                sites.append((p.x, p.y))
            x += pitch_x
        y += pitch_y
        row += 1
    if not sites:
        return None
    sites = np.array(sites)
    return sites if _cover(pts, sites, r).any(0).all() else None


def _greedy(land, pts: np.ndarray, r: float, step: float) -> np.ndarray:
    """Each base where it covers the most still-uncovered ground."""
    cands = _ground(land, max(r / 4, step))
    middle = [land.centroid] if land.covers(land.centroid) else [land.representative_point()]
    cands = np.vstack([cands.reshape(-1, 2), [[m.x, m.y] for m in middle]])
    cov = _cover(pts, cands, r)
    left = np.ones(len(pts), dtype=bool)
    chosen = []
    while left.any():
        gain = (cov & left).sum(1)
        i = int(gain.argmax())
        if gain[i] == 0:  # a ground point no candidate reaches: put a base on it
            j = int(np.flatnonzero(left)[0])
            site = pts[j]
            left &= ((pts - site) ** 2).sum(1) > r * r
        else:
            site = cands[i]
            left &= ~cov[i]
        chosen.append(site)
    return np.array(chosen)


def _grid(lo: float, hi: float, step: float) -> list[float]:
    n = max(int(math.ceil((hi - lo) / step)), 0)
    return [lo + min(i * step, hi - lo) for i in range(n + 1)]


def worst_loss(land, bases, radio: Radio, step_m: float) -> float:
    """The worst ground point's range loss to its nearest base."""
    pts = _ground(land, step_m)
    if not len(pts):
        return 0.0
    b = np.asarray(bases, dtype=float)
    d = np.sqrt(((b[:, None, :] - pts[None, :, :]) ** 2).sum(-1)).min(0)
    return radio.loss_at(float(d.max()))


def bases_needed(land, cows: int, report_min: float = 10, loss: float = 0.05, slot_share: float = 0.10,
                 max_load: float = 0.15, move_report_min: float = 3.0, radio: Radio = Radio(), sf: int = DEFAULT_SF,
                 bw: int = DEFAULT_BW_HZ) -> dict:
    """`sf`/`bw` set the airtime for the capacity count; `radio` the link budget for reach. Keep them the same radio."""
    cap = collars_per_base(report_min, slot_share, max_load, sf=sf, bw=bw, move_report_min=move_report_min)
    if cows and not cap:
        raise ValueError("even one collar exceeds the requested move-traffic budget; change the radio profile, "
                         "move report interval or offered-load limit before estimating bases")
    reach = radio.reach_m(loss)
    sites = place_bases(land, reach)
    by_capacity = math.ceil(cows / cap) if cows else 0
    n = max(len(sites), by_capacity, 1)
    return {
        "land_ha": round(land.area / 10_000, 1),
        "cows": cows,
        "reach_m": round(reach),
        "bases_for_reach": len(sites),
        "collars_per_base": cap,
        "bases_for_collars": by_capacity,
        "bases": n,
        "sites": [(round(x), round(y)) for x, y in sites],
        "worst_loss_pct": round(100 * worst_loss(land, sites, radio, max(reach / 10, 10.0)), 2),
        "limited_by": "reach" if len(sites) >= by_capacity else "collars",
        "move_report_min": move_report_min, "report_min": report_min, "max_load": max_load, "loss": loss, "sf": sf, "bw": bw,
    }


def land_from(args) -> Polygon:
    if args.ranch:
        p = tomllib.loads(Path(args.ranch).read_text()).get("pasture", {})
        return box(0, 0, float(p.get("width", 600.0)), float(p.get("height", 400.0)))
    w, h = (float(v) for v in args.land.lower().split("x"))
    return box(0, 0, w, h)


def report(r: dict) -> str:
    lines = [
        f"Land {r['land_ha']} ha, {r['cows']} collars: **{r['bases']} base(s)** "
        f"(reach needs {r['bases_for_reach']}, collars need {r['bases_for_collars']}; limited by {r['limited_by']}).",
        f"- One base reaches {r['reach_m']} m on open flat land at the loss target; worst point on the land loses "
        f"{r['worst_loss_pct']} % of its frames to range.",
        f"- One base serves up to {r['collars_per_base']} collars (slots, and a whole-herd move at "
        f"{r['move_report_min']:g}-minute reports under {100 * r['max_load']:g} % of the channel).",
        f"- Sites (m from the land's corner): {', '.join(f'({x}, {y})' for x, y in r['sites'])}.",
        f"- Radio SF{r['sf']}, {r['bw'] / 1000:g} kHz, {r['report_min']:g}-minute regular reports.",
        "- Flat-land floor: hills, draws and trees need a site walk.",
    ]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--land", help="WIDTHxHEIGHT in metres")
    g.add_argument("--ranch", help="ranch land, herd, regular reports and radio settings")
    ap.add_argument("--cows", type=int, default=None, help="collars (default: the ranch file's, or 40)")
    ap.add_argument("--report-min", type=float, default=None, help="regular reports (default: ranch file, or 10 minutes)")
    ap.add_argument("--loss", type=float, default=0.05, help="range loss allowed at the worst point (share)")
    ap.add_argument("--slot-share", type=float, default=0.10)
    ap.add_argument("--max-load", type=float, default=0.15, help="offered channel share a move may use")
    ap.add_argument("--move-report-min", type=float, default=3.0, help="report interval during a move (#108 open)")
    a = ap.parse_args(argv)
    params = {}
    ranch_cows, ranch_report_min = 40, 10
    if a.ranch:
        from opsim.run import parse_args
        resolved = parse_args(["--ranch", a.ranch])
        ranch_cows, ranch_report_min = resolved.cows, resolved.report_min
        params = {name: float(value) for name, value in (setting.split("=", 1) for setting in resolved.set)}
    cows = a.cows if a.cows is not None else ranch_cows
    report_min = a.report_min if a.report_min is not None else ranch_report_min
    try:
        result = bases_needed(land_from(a), cows, report_min, a.loss, a.slot_share, a.max_load,
                              a.move_report_min, radio=radio_from_params(params),
                              sf=int(params.get("sf", DEFAULT_SF)), bw=int(params.get("bw_hz", DEFAULT_BW_HZ)))
    except ValueError as error:
        ap.error(str(error))
    print(report(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
