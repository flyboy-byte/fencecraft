"""A ranch-year report (ROADMAP Phase 3, first cut): what a year on this ranch would ask of the herd, the collars and
the radio, from four short season samples with the real firmware.

A whole simulated year would take about 18 hours (3 wall minutes a simulated day), so each season runs a few days
starting on its own date (the sun, so the solar charge, follows the date) and its own weather, and the year is those
seasons weighted by their days. That is an estimate from samples, and the report says so; a season with an outage,
a calving or a heat wave it didn't sample isn't in it.

    python tools/ranch_year.py --ranch sim/ranches/nm-dry-cows.toml --days 3 --out runs/ranch-year
    python tools/ranch_year.py ... --seasons winter summer        # some seasons only
    python tools/ranch_year.py ... --set gnss_mode=1 --out runs/ranch-year-gnss1   # the GPS by time to the line
    python tools/ranch_year.py ... --faults            # each season also run with FAULT_PLAN: what a bad week does
    python tools/bases_needed.py --ranch ...           # bases the land needs (printed in the report too)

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
from trial_jobs import job_name, run_jobs  # noqa: E402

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
# A bad week (`--faults`, INF: rates not from any ranch): what each season's faulted run carries, hours from the end of
# the warm-up. (kind, start h, hours (0: to the end), collar index). Collars 0-3 take the collar faults, so the
# battery figure comes from the clean runs only.
FAULT_PLAN = (
    ("gps_off", 2, 4, 0),          # a GPS spell under a cut bank or a bad antenna
    ("muddy_panel", 0, 0, 1),      # a panel caked for the whole sample
    ("failing_battery", 0, 0, 2),  # a cell that leaks a little more each day
    ("pulse_fault", 6, 0, 3),      # the pulse stage fails: the collar goes audio-only
    ("base_off", 12, 6, None),     # power or internet out at the base for a night
)
FAULT_BASE_REBOOT_H = 30           # the base radio restarts (its memory is lost; the Pi restores it)
FAULT_REBOOTS_PER_DAY = 0.05       # random collar resets per collar per day


def season_job(settings: dict) -> dict:
    """One season with the real firmware: opsim.run into its own folder, then the numbers the report needs."""
    out = Path(settings["work"]) / "artifacts" / (settings.get("_job_name") or job_name(settings))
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
    if settings.get("faults"):
        cmd += fault_args(settings.get("warmup_days", 0))
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    if r.returncode not in (0, 2):
        raise RuntimeError(f"{settings['season']}: opsim.run failed: {r.stderr[-1500:]}")
    return season_numbers(settings["season"], json.loads((out / "summary.json").read_text()),
                          settings.get("warmup_days", 0)) | {"faults": bool(settings.get("faults"))}


def fault_args(warmup_days: float) -> list[str]:
    """FAULT_PLAN as opsim.run arguments, timed from the end of the warm-up."""
    w = warmup_days * 24
    args = []
    for kind, start, hours, collar in FAULT_PLAN:
        spec = f"{kind}:{w + start:g}:{hours:g}" + ("" if collar is None else f":{collar}")
        args += ["--fault", spec]
    return args + ["--base-reboot", f"{w + FAULT_BASE_REBOOT_H:g}", "--reboots-per-day", f"{FAULT_REBOOTS_PER_DAY:g}"]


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
        "collars_on_latest_fence": s["result"].get("on_latest"),
        "events_dropped": s["result"].get("events_dropped", 0),
        "stim_faults": s["result"].get("stim_faults", 0),
        "silent_out_min_per_cow_day": s["decision"].get("silent_out_min_per_cow_day"),
    }


def clean_rows(seasons: list[dict]) -> list[dict]:
    """Seasons that ran, without faults: the year is made of these only."""
    return [s for s in seasons if "error" not in s and s.get("season") in SEASONS and not s.get("faults")]


def evidence(seasons: list[dict], requested: list[str], faults: bool = False) -> dict:
    """Record which runs finished and whether their invariant checks passed."""
    wanted = {(season, faulted) for season in requested for faulted in ([False, True] if faults else [False])}
    completed = {(row["season"], bool(row.get("faults"))): row for row in seasons if "error" not in row}
    got = set(completed) & wanted

    def label(key):
        return key[0] + (" (faults)" if key[1] else "")

    failed = sorted({label(((row.get("settings") or {}).get("season", "?"),
                            bool((row.get("settings") or {}).get("faults")))) for row in seasons if "error" in row})
    missing = sorted(label(key) for key in wanted - got)
    state = "complete" if not missing and not failed else "failed" if not got else "incomplete"
    violations = {label(key): completed[key]["safety_violations"] for key in sorted(got)
                  if completed[key].get("safety_violations")}
    unchecked = sorted(label(key) for key in got if completed[key].get("safety_violations") is None)
    verdict = "failed" if violations else "inconclusive" if state != "complete" or unchecked else "passed"
    return {"state": state, "requested": list(requested), "ran": sorted(
            (season for season, faulted in got if not faulted), key=list(SEASONS).index),
            "missing": missing, "failed": failed, "verdict": verdict,
            "violations": violations, "unchecked": unchecked}


def year(seasons: list[dict]) -> dict:
    """The year from the season samples, each weighted by the days it stands for. Pure arithmetic. A battery number
    nobody measured is unknown (None), never "solar keeps up"."""
    have = clean_rows(seasons)
    if not have:
        return {}
    weight = {s["season"]: SEASONS[s["season"]][2] for s in have}
    total = sum(weight.values())
    per_year = lambda key: sum(s[key] * weight[s["season"]] for s in have) * 365 / total  # noqa: E731
    known = all(s.get("worst_net_mah_day") is not None for s in have)
    worst = max(have, key=lambda s: s.get("worst_net_mah_day") or 0)
    deficit = worst.get("worst_net_mah_day") or 0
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
        "battery_known": known,
        "worst_battery_season": worst["season"] if known else None,
        # Days a collar lasts from full in its worst season; None when solar more than keeps up or when unknown.
        "worst_days_on_battery": round(usable / deficit) if known and deficit > 0 else None,
        "solar_keeps_up_all_year": all(s["worst_net_mah_day"] <= 0 for s in have) if known else None,
        "worst_uplink_loss_pct": max(s["uplink_loss_pct"] for s in have),
        "worst_range_loss_pct": max(s["uplink_lost_range_pct"] for s in have),
    }


def fault_rows(seasons: list[dict]) -> list[str]:
    """The faulted runs beside their clean ones: what a bad week costs."""
    clean = {s["season"]: s for s in clean_rows(seasons)}
    bad = [s for s in seasons if s.get("faults") and "error" not in s]
    if not bad:
        return []
    order = {k: i for i, k in enumerate(SEASONS)}
    plan = "; ".join(f"{k} {'base' if c is None else f'collar {c}'} from +{st} h" + (f" for {h} h" if h else "")
                     for k, st, h, c in FAULT_PLAN)
    rows = ["", f"## With faults ({plan}; base restart at +{FAULT_BASE_REBOOT_H} h; {FAULT_REBOOTS_PER_DAY} random "
            "collar resets a collar a day)", "",
            "| Season | Inside (clean) | Escapes (clean) | Safety violations | Silent outside min/cow/day | "
            "In safe mode at end | On the latest fence | Events dropped | Uplinks lost |",
            "|---|---|---|---|---|---|---|---|---|"]
    for s in sorted(bad, key=lambda s: order.get(s["season"], 99)):
        c = clean.get(s["season"], {})
        rows.append(f"| {s['season']} | {s['containment']:.4f} ({c.get('containment', '-')}) | {s['escapes']} "
                    f"({c.get('escapes', '-')}) | {s['safety_violations']} | {s.get('silent_out_min_per_cow_day')} | "
                    f"{s['collars_in_safe_mode_at_end']} | {s.get('collars_on_latest_fence')}/{s['cows']} | "
                    f"{s.get('events_dropped', 0)} | {s['uplink_loss_pct']} % |")
    rows.append("")
    rows.append("Safety violations must stay 0 under faults. A collar in safe mode at the end is expected (the failing "
                "battery); one that reached it any other way is a finding.")
    return rows


def report(seasons: list[dict], y: dict, ranch: list[str], sets: list[str] | None = None,
           bases: str | None = None, ev: dict | None = None) -> str:
    rows = ["| Season | Days | Inside | Cues/cow/day | Pulses/cow/day | Escapes | Net mAh/cow/day (worst collar) | "
            "Uplinks lost (range / collisions) |", "|---|---|---|---|---|---|---|---|"]
    order = {k: i for i, k in enumerate(SEASONS)}
    for s in sorted(clean_rows(seasons), key=lambda s: order.get(s["season"], 99)):
        net = (s["mah_used_per_cow_day"] or 0) - (s["mah_solar_per_cow_day"] or 0)
        rows.append(f"| {s['season']} | {s['days']} | {s['containment']:.4f} | {s['audio_per_cow_day']} | "
                    f"{s['pulses_per_cow_day']} | {s['escapes']} | {net:.1f} ({s['worst_net_mah_day']}) | "
                    f"{s['uplink_loss_pct']} % ({s['uplink_lost_range_pct']} / {s['uplink_lost_collision_pct']}) |")
    skipped = round(max((s["days"] - s.get("days_counted", s["days"]) for s in clean_rows(seasons)), default=0), 2)
    warm = (f"each season's first {skipped:g} day(s) are start-up and not counted" if skipped
            else "no start-up days left out")
    sampled = ", ".join(y.get("seasons", [])) or "no season"
    life = ("unknown: a season's battery wasn't measured" if not y.get("battery_known") else
            f"solar keeps up in the sampled seasons ({sampled})" if y.get("solar_keeps_up_all_year") else
            f"worst collar lasts about {y.get('worst_days_on_battery')} days from full in {y.get('worst_battery_season')}"
            f" (sampled: {sampled}; starting from 85 %)")
    ev = ev or evidence(seasons, list(SEASONS))
    banner = [] if ev["state"] == "complete" else [
        f"> **Evidence: {ev['state'].upper()}.** Ran {len(ev['ran'])} of {len(ev['requested'])} requested seasons"
        + (f"; missing {', '.join(ev['missing'])}" if ev["missing"] else "")
        + (f"; failed {', '.join(ev['failed'])}" if ev["failed"] else "")
        + ". The numbers below cover only the seasons that ran.", ""]
    if ev["violations"]:
        failures = ", ".join(f"{season}: {count}" for season, count in ev["violations"].items())
        banner += [f"> **Safety check failed.** Recorded invariant violations in {failures}.", ""]
    elif ev["unchecked"]:
        banner += [f"> **Safety check inconclusive.** No invariant count for {', '.join(ev['unchecked'])}.", ""]
    if not y:
        return "\n".join([f"# Ranch year ({date.today():%Y-%m-%d}): {', '.join(ranch) or 'default ranch'}", "",
                          *banner, "No season ran, so there is no year to report."]) + "\n"
    return "\n".join([
        f"# Ranch year ({date.today():%Y-%m-%d}): {', '.join(ranch) or 'default ranch'}"
        + (f" with {', '.join(sets)}" if sets else ""), "", *banner,
        f"An estimate from {y.get('days_counted')} counted simulated days ({', '.join(y.get('seasons', []))}; "
        f"{warm}), weighted by the days each season stands for. Currents are "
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
        *([f"- **Bases** (tools/bases_needed.py, flat land): {bases}"] if bases else []),
        *fault_rows(seasons),
    ]).rstrip() + "\n"


def bases_line(ranch: list[str], cows: int | None, settings: list[str] = ()) -> str:
    """Estimate reach and capacity using the simulator's resolved land, herd and radio settings."""
    from bases_needed import DEFAULT_BW_HZ, DEFAULT_SF, Radio, bases_needed
    from opsim.run import parse_args
    from opsim.world import Pasture
    from shapely.geometry import box

    flags = [part for file in ranch for part in ("--ranch", file)]
    flags += [part for value in settings for part in ("--set", value)]
    if cows is not None:
        flags += ["--cows", str(cows)]
    args = parse_args(flags)
    params = {name: float(value) for name, value in (setting.split("=", 1) for setting in args.set)}
    radio_defaults = Radio()
    radio_values = {name: params[name] for name in Radio.__dataclass_fields__ if name != "tx_dbm" and name in params}
    radio = Radio(tx_dbm=min(params.get("tx_dbm_collar", radio_defaults.tx_dbm),
                            params.get("tx_dbm_base", radio_defaults.tx_dbm)), **radio_values)
    land = box(0, 0, args.pasture_kw.get("width", Pasture.width), args.pasture_kw.get("height", Pasture.height))
    r = bases_needed(land, args.cows, report_min=args.report_min, radio=radio,
                     sf=int(params.get("sf", DEFAULT_SF)), bw=int(params.get("bw_hz", DEFAULT_BW_HZ)))
    sites = f"{r['bases_for_reach']} placed for reach ({r['reach_m']} m at 5 % loss)"
    cap = (f"{r['bases_for_collars']} needed for {r['cows']} collars at {r['collars_per_base']} a base "
           f"({r['move_report_min']:g}-min move reports, {100 * r['max_load']:g} % channel; count only, no sites or "
           "channel plan)")
    return (f"**{r['bases']}** for {r['land_ha']} ha and {r['cows']} collars: {sites}; {cap}; limited by "
            f"{r['limited_by']}. Radio SF{r['sf']}, {r['bw'] / 1000:g} kHz, {args.report_min:g}-min regular reports. "
            "The simulator runs one base.")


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
    ap.add_argument("--faults", action="store_true", help="also run each season with FAULT_PLAN")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    jobs = [{"work": str(a.out), "season": s, "days": a.days, "warmup_days": a.warmup_days, "seed": a.seed,
             "year": a.year,
             "ranch": [str(Path(f).resolve()) for f in a.ranch], "cows": a.cows, "set": a.set} for s in a.seasons]
    if a.faults:
        jobs += [j | {"faults": True} for j in jobs]
    seasons = run_jobs(a.out, jobs, season_job, a.jobs, fresh=a.fresh)
    y = year(seasons)
    ev = evidence(seasons, a.seasons, faults=a.faults)
    text = report(seasons, y, a.ranch, a.set, bases_line(a.ranch, a.cows, a.set), ev)
    (a.out / "year.json").write_text(json.dumps({"evidence": ev, "seasons": seasons, "year": y}, indent=1))
    (a.out / "report.md").write_text(text)
    print(text)
    return 0 if ev["verdict"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
