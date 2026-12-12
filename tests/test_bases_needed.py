"""tools/bases_needed.py: bases a ranch needs, from the simulator's radio model (ROADMAP Phase 3)."""
import math
import re
import sys
from pathlib import Path

import pytest
from shapely.geometry import box

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bases_needed as bn  # noqa: E402


def test_radio_matches_the_simulator():
    """The tool's link model is sim.cpp's: same defaults, so a change there shows here."""
    sim = bn.sim_radio_defaults()
    r = bn.Radio()
    assert sim["tx_dbm_collar"] == r.tx_dbm
    for name in ("gain_collar_dbi", "gain_base_dbi", "pl_1m_db", "pl_exp", "shadow_db", "sens_dbm"):
        assert sim[name] == getattr(r, name), name


def test_reach_and_loss_agree():
    r = bn.Radio()
    for loss in (0.01, 0.05, 0.2):
        assert r.loss_at(r.reach_m(loss)) == pytest.approx(loss, abs=1e-6)
    assert r.loss_at(100) < 1e-6 and r.loss_at(20_000) > 0.99
    # The median frame is lost at the budget's distance (sim.cpp: 107 dB at 2.9 per decade, ~4.9 km).
    assert r.reach_m(0.5) == pytest.approx(10 ** ((r.budget_db - r.pl_1m_db) / 29), rel=1e-9)


def test_a_field_needs_one_base():
    out = bn.bases_needed(box(0, 0, 600, 400), cows=40)
    assert out["bases"] == 1 and out["worst_loss_pct"] < 1


def test_big_land_is_covered_and_near_the_disc_cover_count():
    land = box(0, 0, 8000, 5000)
    out = bn.bases_needed(land, cows=10)
    reach = bn.Radio().reach_m(0.05)
    lower = math.ceil(land.area / (3 * math.sqrt(3) / 2 * reach ** 2))  # hexagons inscribed in the discs
    assert lower <= out["bases_for_reach"] <= lower + 3
    assert out["worst_loss_pct"] <= 5.0
    for x, y in out["sites"]:
        assert land.buffer(1).contains(box(x, y, x, y).centroid)  # bases stand on the land


def test_collars_can_need_more_bases_than_reach():
    out = bn.bases_needed(box(0, 0, 1000, 1000), cows=1000)
    assert out["limited_by"] == "collars"
    assert out["bases"] == math.ceil(1000 / out["collars_per_base"])


def test_collars_per_base_follows_the_move_rate():
    slow = bn.collars_per_base(10, 0.10, 0.15, move_report_min=5)
    fast = bn.collars_per_base(10, 0.10, 0.15, move_report_min=2)
    assert fast < slow
    # The archived SF8/BW250 comparison remains reproducible with explicit settings.
    assert 80 <= bn.collars_per_base(10, 0.10, 0.15, sf=8, bw=250_000, move_report_min=3) < 100
    # The selected default profile must stay within the requested offered-load bound.
    capacity = bn.collars_per_base(10, 0.10, 0.15, move_report_min=3)
    assert bn.workload(capacity, 3, 0, 20, bn.DEFAULT_SF, bn.DEFAULT_BW_HZ)["load"] <= .15
    assert bn.workload(capacity + 1, 3, 0, 20, bn.DEFAULT_SF, bn.DEFAULT_BW_HZ)["load"] > .15


def test_cli_reads_a_ranch_file(capsys):
    assert bn.main(["--ranch", "sim/ranches/nm-dry-cows.toml"]) == 0
    assert "40 collars: **1 base(s)**" in capsys.readouterr().out


def test_default_airtime_matches_both_board_builds_and_simulator():
    root = Path(__file__).resolve().parents[1]
    for board in ("collar", "base_l1"):
        source = (root / "firmware" / board / "Kconfig").read_text()
        for key, expected in (("FC_LORA_SF", bn.DEFAULT_SF), ("FC_LORA_BW_KHZ", bn.DEFAULT_BW_HZ // 1000)):
            block = re.search(rf"(?ms)^config {key}\n(.*?)(?=^config |^source |\Z)", source).group(1)
            assert int(re.search(r"(?m)^\s*default (\d+)", block).group(1)) == expected
    sim = bn.sim_radio_defaults()
    assert (sim["sf"], sim["bw_hz"]) == (bn.DEFAULT_SF, bn.DEFAULT_BW_HZ)
    default = bn.bases_needed(box(0, 0, 600, 400), cows=40)
    assert (default["sf"], default["bw"]) == (bn.DEFAULT_SF, bn.DEFAULT_BW_HZ)
    assert default["collars_per_base"] == bn.collars_per_base(10, .10, .15, sf=9, bw=500_000, move_report_min=3)
    # A comparison run can still explicitly request the previous profile.
    previous = bn.bases_needed(box(0, 0, 600, 400), cows=40, sf=8, bw=250_000)
    assert (previous["sf"], previous["bw"]) == (8, 250_000)


def test_cli_uses_ranch_radio_and_report_settings(tmp_path, capsys):
    ranch = tmp_path / "radio.toml"
    ranch.write_text("[run]\ncows=300\n[collar]\nreport_min=45\n"
                     "[firmware]\nsf=12\nbw_hz=125000\npl_exp=3.5\n")
    assert bn.main(["--ranch", str(ranch)]) == 0
    text = capsys.readouterr().out
    expected = bn.bases_needed(box(0, 0, 600, 400), cows=300, report_min=45,
                               radio=bn.Radio(pl_exp=3.5), sf=12, bw=125000)
    assert f"up to {expected['collars_per_base']} collars" in text
    assert f"reaches {expected['reach_m']} m" in text
    assert "SF12, 125 kHz, 45-minute regular reports" in text
    assert bn.main(["--ranch", str(ranch), "--cows", "40", "--report-min", "10"]) == 0
    override = capsys.readouterr().out
    assert "40 collars" in override and "10-minute regular reports" in override


def test_impossible_move_budget_does_not_recommend_one_collar_per_base():
    # Even one collar's moves exceed this budget; adding bases cannot fix its traffic.
    assert bn.collars_per_base(10, .10, .01, sf=12, bw=125_000, move_report_min=3) == 0
    with pytest.raises(ValueError, match="even one collar"):
        bn.bases_needed(box(0, 0, 600, 400), cows=40, max_load=.01, sf=12, bw=125_000)


def test_cli_reports_impossible_budget_without_a_base_recommendation(capsys):
    with pytest.raises(SystemExit) as exit:
        bn.main(["--land", "600x400", "--max-load", "0.0001"])
    assert exit.value.code == 2
    captured = capsys.readouterr()
    assert "even one collar" in captured.err
    assert not captured.out
