"""A ranch-year report (ROADMAP Phase 3, first cut): what a year on this ranch would ask of the herd, the collars and
the radio, from four short season samples with the real firmware.

A whole simulated year would take about 18 hours (3 wall minutes a simulated day), so each season runs a few days
starting on its own date (the sun, so the solar charge, follows the date) and its own weather, and the year is those
seasons weighted by their days. That is an estimate from samples, and the report says so; a season with an outage,
a calving or a heat wave it didn't sample isn't in it.

    python tools/ranch_year.py --ranch sim/ranches/nm-dry-cows.toml --days 3 --out runs/ranch-year
    python tools/ranch_year.py ... --seasons winter summer        # some seasons only
    python tools/ranch_year.py ... --set gnss_mode=1 --out runs/ranch-year-gnss1   # the GPS by time to the line

Each season is saved as it finishes (tools/trial_jobs.py): run it again with the same --out to carry on.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from trial_jobs import run_jobs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
# Season: (start date in the year, weather, days of the year it stands for). Spring and autumn share the "mild" weather.
SEASONS = {
    "winter": ("01-15", "winter", 90),
    "spring": ("04-15", "mild", 92),
    "summer": ("07-15", "summer", 92),
    "autumn": ("10-15", "mild", 91),
}
BATT_MAH = 3000.0   # the simulator's cell (sim.cpp batt_mah) unless the run sets batt_mah
SOC0 = 0.85         # charge at the start of each sample (sim.cpp soc0) unless the run sets soc0
SAFE_SOC = 0.20     # the collar goes into safe mode around here: 80 % of the cell is usable (battery_budget.py)


def season_job(settings: dict) -> dict:
    """One season with the real firmware: opsim.run into its own folder, then the numbers the report needs."""
    out = Path(settings["work"]) / settings["season"]
    start, weather, _ = SEASONS[settings["season"]]
    run_days = settings["days"] + settings.get("warmup_days", 0)
    cmd = [sys.executable, "-m", "opsim.run", "--days", str(run_days), "--seed", str(settings["seed"]),
           "--weather", weather, "--start", f"{settings['year']}-{start}T13:00:00", "--keep-going", "--track-s", "0",
           "--out", str(out)]
    for f in settings["ranch"]:
        cmd += ["--ranch", f]
    if settings.get("cows"):
        cmd += ["--cows", str(settings["cows"])]
    for kv in settings.get("set") or []:  # firmware simulator settings, e.g. gnss_mode=1
        cmd += ["--set", kv]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    if r.returncode not in (0, 2):
        raise RuntimeError(f"{settings['season']}: opsim.run failed: {r.stderr[-1500:]}")
    return season_numbers(settings["season"], json.loads((out / "summary.json").read_text()),
                          settings.get("warmup_days", 0))


def season_numbers(season: str, s: dict, warmup_days: float = 0) -> dict:
    """The season's figures from a run's summary.json. Rates come from the days after `warmup_days` (start-up: a cold
    GPS, the first fence download, the herd meeting the line for the first time). The worst collar's battery is over
    the whole run, start-up included, so it errs high."""
    days = s["result"]["sim_h"] / 24
    cows = s["args"]["cows"]
    daily = [d for d in s["daily"] or [] if d["day"] > warmup_days] or (s["daily"] or [])
    w = [d.get("days_covered", 1) for d in daily]
    mean = lambda key: sum(d[key] * x for d, x in zip(daily, w)) / max(sum(w), 1e-9)  # noqa: E731
    radio = s["radio"]
    sent = max(radio.get("up_tx", 0), 1)
    sets = dict(x.split("=", 1) for x in s["args"].get("set") or [] if "=" in x)
    batt, soc0 = float(sets.get("batt_mah", BATT_MAH)), float(sets.get("soc0", SOC0))
    return {
        "season": season, "days": round(days, 2), "days_counted": round(sum(w), 2), "cows": cows,
        "containment": round(min(d["containment"] for d in daily if d.get("containment") is not None), 5)
        if any(d.get("containment") is not None for d in daily) else s["decision"]["containment"],
        "audio_per_cow_day": round(mean("audio_per_cow_day"), 2) if daily else s["decision"]["audio_per_cow_day"],
        "pulses_per_cow_day": round(mean("pulses_per_cow_day"), 3) if daily else s["decision"]["pulses_per_cow_day"],
        "escapes": sum(d.get("escapes", 0) for d in daily) if daily else s["decision"]["escapes"],
        "safety_violations": s["decision"]["safety_violations"],
        "mah_used_per_cow_day": round(mean("mah_used_per_cow_day"), 1) if daily else None,
        "mah_solar_per_cow_day": round(mean("mah_solar_per_cow_day"), 1) if daily else None,
        # The worst collar: its charge fell from SOC0 to soc_min over the sample.
        "worst_net_mah_day": round((soc0 - s["result"]["soc_min"]) * batt / days, 1) if days else None,
        "batt_mah": batt,
        "soc_min": s["result"]["soc_min"],
        "uplink_loss_pct": round(100 * (1 - radio.get("up_rx_ok", 0) / sent), 2),
        "uplink_lost_range_pct": round(100 * radio.get("up_lost_range", 0) / sent, 2),
        "uplink_lost_collision_pct": round(100 * radio.get("up_lost_collision", 0) / sent, 2),
        "channel_busy": s.get("channel_busy_fraction"),
        "collars_in_safe_mode_at_end": s["result"]["safe"],
    }


def year(seasons: list[dict]) -> dict:
    """The year from the season samples, each weighted by the days it stands for. Pure arithmetic."""
    have = [s for s in seasons if s["season"] in SEASONS]
    if not have:
        return {}
    weight = {s["season"]: SEASONS[s["season"]][2] for s in have}
    total = sum(weight.values())
    per_year = lambda key: sum(s[key] * weight[s["season"]] for s in have) * 365 / total  # noqa: E731
    worst = max(have, key=lambda s: s["worst_net_mah_day"] or 0)
    deficit = worst["worst_net_mah_day"] or 0
    usable = worst.get("batt_mah", BATT_MAH) * (1 - SAFE_SOC)
    return {
        "seasons": [s["season"] for s in have], "days_sampled": round(sum(s["days"] for s in have), 2),
        "days_counted": round(sum(s.get("days_counted", s["days"]) for s in have), 2),
        "covers_whole_year": len(have) == len(SEASONS),
        "audio_cues_per_head_year": round(per_year("audio_per_cow_day")),
        "pulses_per_head_year": round(per_year("pulses_per_cow_day"), 1),
        "worst_containment": min(s["containment"] for s in have),
        "escapes_sampled": sum(s["escapes"] for s in have),
        "safety_violations": sum(s["safety_violations"] for s in have),
        "worst_battery_season": worst["season"],
        # Days a collar lasts from full in its worst season, or None when solar more than keeps up.
        "worst_days_on_battery": round(usable / deficit) if deficit > 0 else None,
        "solar_keeps_up_all_year": all((s["worst_net_mah_day"] or 0) <= 0 for s in have),
        "worst_uplink_loss_pct": max(s["uplink_loss_pct"] for s in have),
        "worst_range_loss_pct": max(s["uplink_lost_range_pct"] for s in have),
    }


def report(seasons: list[dict], y: dict, ranch: list[str], sets: list[str] | None = None) -> str:
    rows = ["| Season | Days | Inside | Cues/cow/day | Pulses/cow/day | Escapes | Net mAh/cow/day (worst collar) | "
            "Uplinks lost (range / collisions) |", "|---|---|---|---|---|---|---|---|"]
    order = {k: i for i, k in enumerate(SEASONS)}
    for s in sorted(seasons, key=lambda s: order.get(s["season"], 99)):
        net = (s["mah_used_per_cow_day"] or 0) - (s["mah_solar_per_cow_day"] or 0)
        rows.append(f"| {s['season']} | {s['days']} | {s['containment']:.4f} | {s['audio_per_cow_day']} | "
                    f"{s['pulses_per_cow_day']} | {s['escapes']} | {net:.1f} ({s['worst_net_mah_day']}) | "
                    f"{s['uplink_loss_pct']} % ({s['uplink_lost_range_pct']} / {s['uplink_lost_collision_pct']}) |")
    life = ("solar keeps up in every sampled season" if y.get("solar_keeps_up_all_year") else
            f"worst collar lasts about {y.get('worst_days_on_battery')} days from full in {y.get('worst_battery_season')}")
    return "\n".join([
        f"# Ranch year ({date.today():%Y-%m-%d}): {', '.join(ranch) or 'default ranch'}"
        + (f" with {', '.join(sets)}" if sets else ""), "",
        f"An estimate from {y.get('days_counted')} counted simulated days ({', '.join(y.get('seasons', []))}; each "
        "season's first day is start-up and not counted), weighted by the days each season stands for. Currents are "
        "datasheet-class (INF) until a board is measured (bench T3). The worst-collar battery includes start-up, so "
        "it errs high.", "",
        *rows, "",
        f"- **A year per head:** about {y.get('audio_cues_per_head_year')} sound cues and "
        f"{y.get('pulses_per_head_year')} pulses.",
        f"- **Fence:** worst season inside {y.get('worst_containment')}; {y.get('escapes_sampled')} escapes and "
        f"{y.get('safety_violations')} safety violations in the samples.",
        f"- **Battery:** {life}.",
        f"- **Radio, one base:** worst uplink loss {y.get('worst_uplink_loss_pct')} %, of it range "
        f"{y.get('worst_range_loss_pct')} %: range loss above a few percent means the land needs another base.",
        "" if y.get("covers_whole_year") else "- **Not the whole year:** some seasons weren't run.",
    ]).rstrip() + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ranch", action="append", default=[], help="ranch file(s), as opsim.run --ranch")
    ap.add_argument("--days", type=float, default=3.0, help="simulated days per season that count")
    ap.add_argument("--warmup-days", type=float, default=1.0, help="run first and not counted (start-up)")
    ap.add_argument("--cows", type=int)
    ap.add_argument("--set", action="append", default=[], metavar="NAME=VALUE",
                    help="firmware simulator setting for every season, e.g. gnss_mode=1 (GPS by time to the line)")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--year", type=int, default=2027)
    ap.add_argument("--seasons", nargs="+", choices=list(SEASONS), default=list(SEASONS))
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", type=Path, default=Path("runs/ranch-year"))
    ap.add_argument("--fresh", action="store_true")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    jobs = [{"work": str(a.out), "season": s, "days": a.days, "warmup_days": a.warmup_days, "seed": a.seed,
             "year": a.year,
             "ranch": [str(Path(f).resolve()) for f in a.ranch], "cows": a.cows, "set": a.set} for s in a.seasons]
    seasons = run_jobs(a.out, jobs, season_job, a.jobs, fresh=a.fresh)
    y = year(seasons)
    text = report(seasons, y, a.ranch, a.set)
    (a.out / "year.json").write_text(json.dumps({"seasons": seasons, "year": y}, indent=1))
    (a.out / "report.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
