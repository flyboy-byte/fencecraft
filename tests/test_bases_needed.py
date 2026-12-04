"""tools/bases_needed.py: bases a ranch needs, from the simulator's radio model (ROADMAP Phase 3)."""
import math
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
    # guided-move.md: 100 collars at 3-minute move reports offer about 16 % of the channel
    assert 80 <= bn.collars_per_base(10, 0.10, 0.15, move_report_min=3) < 100


def test_cli_reads_a_ranch_file(capsys):
    assert bn.main(["--ranch", "sim/ranches/nm-dry-cows.toml"]) == 0
    assert "40 collars: **1 base(s)**" in capsys.readouterr().out
