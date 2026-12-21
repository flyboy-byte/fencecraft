import pytest

from tools.five_unit import evaluate, template


def test_missing_inputs_do_not_create_a_fictitious_cost():
    result = evaluate(template())
    assert result["paid_orders"] == pytest.approx(259.47)
    assert result["paid_allocation_by_accepted_count"]["4"] == pytest.approx(259.47 / 4)
    assert result["reference_unpriced_room_per_attempt"] == pytest.approx(1.05)
    assert result["pilot_per_pass"] is None
    assert "repeat_per_pass" not in result and "t2_each" in result["repeat_missing"]


def test_pilot_counts_rework_and_scrap_once():
    data = template()
    data.update(inventory_left_at_cost=9.47, other_landed_consumed=250, batch_setup_hours=1, one_time_tooling=70)
    for u in data["units"]:
        u.update(outcome="scrap", assembly_min=30, test_min=6, rework_min=0)
    assert evaluate(data)["pilot_per_pass"] is None
    for u in data["units"][:4]:
        u["outcome"] = "pass"
    data["units"][1]["rework_min"] = 20
    result = evaluate(data)
    assert result["passed_without_rework"] == 3
    assert result["pilot_per_pass"] == pytest.approx((500 + 130) / 4)
    assert result["pilot_including_tooling"] == pytest.approx(700)


@pytest.mark.parametrize("head", [5, 30, 100])
def test_repeat_cost_break_even_and_cash(head):
    data = template()
    data["repeat"].update(dict(quantity=10, head=head, body_parts=60, pulse_landed_batch=120, t2_each=15,
                               contacts_and_integration_each=10, other_each=3, minutes_each=20, setup_usd=100,
                               cash_limit=1000), **{"yield": .8})
    result = evaluate(data)
    assert result["batch_with_labour"] == 1200
    assert result["cash_room_before_receipts"] == -200
    assert result["repeat_per_pass"] == 150
    assert result["expected_stock_balance"] == 8 - head - result["included_spares"]
    data["repeat"]["sale_price"] = result["collar_price_floor"]
    floor = evaluate(data)
    assert floor["hardware_break_even_cost"] == pytest.approx(150)
    assert floor["hardware_contribution"] == pytest.approx(0)


@pytest.mark.parametrize("field, value", [("yield", 0), ("yield", 1.1), ("quantity", 1.5),
                                          ("minutes_each", -1), ("t2_each", float("nan"))])
def test_bad_inputs(field, value):
    data = template()
    data["repeat"][field] = value
    with pytest.raises(ValueError):
        evaluate(data)
