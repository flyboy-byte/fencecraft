"""tools/ranch_year.py: the year from season samples (Phase 3, first cut)."""
import json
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
    assert line.startswith("**1** for 24.0 ha and 40 collars")


def test_missing_and_failed_seasons_make_the_evidence_incomplete():
    """Codex #68 P1: a failed season left "lasts about None days" and exit 0."""
    win = ry.season_numbers("winter", summary(soc_min=0.80), warmup_days=1)
    failed = {"job": "x", "settings": {"season": "summer"}, "error": "RuntimeError: boom"}
    ev = ry.evidence([win, failed], ["winter", "summer"])
    assert ev["state"] == "incomplete" and ev["failed"] == ["summer"] and ev["missing"] == ["summer"]
    text = ry.report([win, failed], ry.year([win, failed]), ["x.toml"], ev=ev)
    assert "Evidence: INCOMPLETE" in text and "None days" not in text
    assert ry.evidence([failed], ["summer"])["state"] == "failed"
    assert "No season ran" in ry.report([failed], ry.year([failed]), [], ev=ry.evidence([failed], ["summer"]))
    assert ry.evidence([win], ["winter"])["state"] == "complete"


def test_an_unmeasured_battery_is_unknown_not_solar_keeps_up():
    s = ry.season_numbers("summer", summary(soc_min=0.85)) | {"worst_net_mah_day": None}
    y = ry.year([s])
    assert y["solar_keeps_up_all_year"] is None and not y["battery_known"]
    assert "unknown" in ry.report([s], y, [])


def test_the_bases_line_uses_the_last_ranch_file_and_cows(tmp_path):
    base, more = tmp_path / "a.toml", tmp_path / "b.toml"
    base.write_text("[run]\ncows = 40\n[pasture]\nwidth = 600\nheight = 400\n")
    more.write_text("[run]\ncows = 300\n")
    line = ry.bases_line([str(base), str(more)], None)
    assert "300 collars" in line and "count only" in line and "limited by collars" in line
    assert "40 collars" in ry.bases_line([str(base), str(more)], 40)


def test_ranch_year_exits_nonzero_when_a_requested_fault_run_has_violations(tmp_path, monkeypatch):
    clean = ry.season_numbers("winter", summary())
    faulted = clean | {"faults": True, "safety_violations": 9}
    monkeypatch.setattr(ry, "run_jobs", lambda *_args, **_kwargs: [clean, faulted])
    assert ry.main(["--seasons", "winter", "--faults", "--out", str(tmp_path)]) == 1
    evidence = json.loads((tmp_path / "year.json").read_text())["evidence"]
    assert evidence["state"] == "complete" and evidence["verdict"] == "failed"
    assert evidence["violations"] == {"winter (faults)": 9}
    assert "Safety check failed" in (tmp_path / "report.md").read_text()


def test_the_bases_line_uses_radio_settings_and_command_line_overrides(tmp_path):
    ranch = tmp_path / "radio.toml"
    ranch.write_text("[run]\ncows = 300\n[collar]\nreport_min = 45\n[firmware]\nsf = 12\nbw_hz = 125000\n")
    line = ry.bases_line([str(ranch)], None)
    assert "SF12, 125 kHz, 45-min regular reports" in line and "96 a base" not in line
    assert "SF9, 125 kHz" in ry.bases_line([str(ranch)], None, ["sf=9"])


def test_requested_fault_samples_cannot_be_silently_missing():
    clean = ry.season_numbers("winter", summary())
    ev = ry.evidence([clean], ["winter"], faults=True)
    assert ev["state"] == "incomplete" and ev["verdict"] == "inconclusive"
    assert ev["missing"] == ["winter (faults)"]
