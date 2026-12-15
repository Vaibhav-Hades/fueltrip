from decimal import Decimal

import pytest

from fueltrip_api.services import fuel


def test_base_quantity_is_distance_over_mileage():
    q = fuel.quantities(Decimal("149000"), Decimal("35"), 0)
    assert q.distance_km == Decimal("149.0")
    assert q.base_litres == Decimal("4.26")  # 149 / 35 = 4.2571...
    assert q.reserve_litres == Decimal("0.00")
    assert q.planning_litres == q.base_litres


@pytest.mark.parametrize("pct,reserve,planning", [(10, "0.43", "4.68"), (20, "0.85", "5.11")])
def test_reserve_is_separate_and_mileage_unchanged(pct, reserve, planning):
    q = fuel.quantities(149000, 35, pct)
    assert q.mileage_kmpl == Decimal("35")  # mileage is never modified
    assert q.base_litres == Decimal("4.26")
    assert q.reserve_litres == Decimal(reserve)
    assert q.planning_litres == Decimal(planning)


def test_cost_uses_decimal_and_rounds_half_up():
    q = fuel.quantities(100000, 40, 10)  # 2.50 L + 0.25 L
    c = fuel.cost(q, Decimal("107.41"))
    assert c.base_cost == Decimal("268.53")  # 2.50 * 107.41 = 268.525 -> 268.53
    assert c.reserve_cost == Decimal("26.85")
    assert c.planning_cost == Decimal("295.38")


@pytest.mark.parametrize("pct", [5, 15, 30, -10])
def test_only_allowed_reserve_options(pct):
    with pytest.raises(fuel.CalculationError):
        fuel.quantities(1000, 40, pct)


@pytest.mark.parametrize("dist,mileage", [(0, 40), (1000, 0), (-5, 40)])
def test_rejects_non_positive_inputs(dist, mileage):
    with pytest.raises(fuel.CalculationError):
        fuel.quantities(dist, mileage, 0)


def test_no_float_drift():
    q = fuel.quantities("10000", "0.1", 0)
    assert q.base_litres == Decimal("100.00")
