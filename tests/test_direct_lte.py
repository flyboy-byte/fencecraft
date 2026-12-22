import pytest

from tools.direct_lte import compare


def test_avoidable_cost_and_parity():
    # Equal over ten months for ten collars. More collars share the same base.
    costs = dict(months=10, site=300, site_month=10, collar_delta=20, line_month=2)
    assert compare(10, **costs)["direct_minus_shared_usd"] == 0
    assert compare(20, **costs)["parity_line_usd_month"] == 0
    assert compare(20, **(costs | dict(site=0)))["parity_line_usd_month"] < 0
    assert "max_session_mwh" not in compare(10, **costs)


def test_energy_budget_keeps_gps_and_charges_retries():
    costs = (10, 10, 300, 10, 20, 2)
    energy = dict(daily=500, harvest=550, radio=10, idle=20, session=2, sessions=20)
    r = compare(*costs, **energy)
    assert r["lora_margin_mwh_day"] == 50
    assert r["direct_margin_mwh_day"] == 0
    assert r["max_session_mwh"] == 2
    assert compare(*costs, **(energy | dict(sessions=30)))["direct_margin_mwh_day"] == -20
    assert compare(*costs, **(energy | dict(harvest=400)))["max_session_mwh"] < 0
    for invalid in (dict(idle=1), energy | dict(sessions=0), energy | dict(radio=501)):
        with pytest.raises(ValueError):
            compare(*costs, **invalid)
