"""tools/ranch_year.py: the year from season samples (Phase 3, first cut)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import ranch_year as ry  # noqa: E402


def summary(days=2.0, soc_min=0.80, audio=4.0, pulses=0.1, used=40.0, solar=30.0, sets=None):
    return {"args": {"cows": 10, "set": sets or []},
            "result": {"sim_h": days * 24, "soc_min": soc_min, "safe": 0},
            "daily": [{"day": d + 1, "days_covered": 1, "mah_used_per_cow_day": used, "mah_solar_per_cow_day": solar,
                       "audio_per_cow_day": audio * (10 if d == 0 else 1), "pulses_per_cow_day": pulses,
                       "containment": 0.999, "escapes": 0} for d in range(int(days))],
            "decision": {"containment": 0.999, "audio_per_cow_day": audio, "pulses_per_cow_day": pulses,
                         "escapes": 0, "safety_violations": 0},
            "radio": {"up_tx": 1000, "up_rx_ok": 950, "up_lost_range": 10, "up_lost_collision": 40},
            "channel_busy_fraction": 0.01}


def test_a_season_reads_its_summary():
    s = ry.season_numbers("winter", summary())
    assert s["worst_net_mah_day"] == round((0.85 - 0.80) * 3000 / 2, 1)  # 75 mAh a day from the worst collar
    assert s["uplink_loss_pct"] == 5.0 and s["uplink_lost_range_pct"] == 1.0 and s["uplink_lost_collision_pct"] == 4.0
    assert ry.season_numbers("winter", summary(sets=["batt_mah=6000"]))["worst_net_mah_day"] == 150.0


def test_the_start_up_day_is_not_counted():
    assert ry.season_numbers("winter", summary(audio=4.0), warmup_days=1)["audio_per_cow_day"] == 4.0
    assert ry.season_numbers("winter", summary(audio=4.0))["audio_per_cow_day"] == 22.0  # day 1 at 40, day 2 at 4


def test_the_year_weights_seasons_by_their_days():
    seasons = [ry.season_numbers(k, summary(audio=a, soc_min=m), warmup_days=1) for k, a, m in
               (("winter", 2.0, 0.70), ("spring", 4.0, 0.84), ("summer", 6.0, 0.85), ("autumn", 4.0, 0.86))]
    y = ry.year(seasons)
    want = (2.0 * 90 + 4.0 * 92 + 6.0 * 92 + 4.0 * 91) * 365 / 365
    assert y["audio_cues_per_head_year"] == round(want) and y["covers_whole_year"]
    assert y["worst_battery_season"] == "winter"
    assert y["worst_days_on_battery"] == round(3000 * 0.8 / 225.0)  # winter: 0.15 of 3000 mAh over 2 days
    assert not y["solar_keeps_up_all_year"]
    assert "Ranch year" in ry.report(seasons, y, ["x.toml"])


def test_solar_that_keeps_up_has_no_days_on_battery():
    y = ry.year([ry.season_numbers("summer", summary(soc_min=0.85))])
    assert y["worst_days_on_battery"] is None and y["solar_keeps_up_all_year"] and not y["covers_whole_year"]


def test_faulted_runs_stay_out_of_the_year_and_get_their_own_table():
    clean = ry.season_numbers("winter", summary(soc_min=0.80), warmup_days=1) | {"faults": False}
    bad = ry.season_numbers("winter", summary(soc_min=0.30), warmup_days=1) | {"faults": True}
    y = ry.year([clean, bad])
    assert y["worst_days_on_battery"] == round(3000 * 0.8 / 75.0)  # the clean run's battery, not the leaking cell's
    text = ry.report([clean, bad], y, ["x.toml"], bases="1 for 24 ha")
    assert "## With faults" in text and "**Bases**" in text
    assert text.count("| winter |") == 2  # once in each table


def test_fault_plan_becomes_run_arguments_after_the_warm_up():
    args = ry.fault_args(1)
    assert "base_off:36:6" in args and "failing_battery:24:0:2" in args
    assert args[args.index("--base-reboot") + 1] == "54"
    kinds = {k for k, *_ in ry.FAULT_PLAN}
    import opsim.faults
    assert kinds <= set(opsim.faults.KINDS)


def test_the_report_names_the_bases_the_land_needs():
    line = ry.bases_line(["sim/ranches/nm-dry-cows.toml"], None)
    assert line.startswith("1 for 24.0 ha and 40 collars")
