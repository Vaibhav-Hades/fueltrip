"""Fuel calculation engine (pure functions, Decimal arithmetic).

Fuel required      = driving distance (km) / mileage (km/l)
Reserve quantity   = fuel required x reserve %          (shown separately; never changes mileage)
Planning quantity  = fuel required + reserve quantity
Fuel cost          = litres x price per litre            (only when a usable price exists)
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

LITRES_Q = Decimal("0.01")
MONEY_Q = Decimal("0.01")
ALLOWED_RESERVE = (0, 10, 20)


class CalculationError(ValueError):
    pass


@dataclass(frozen=True)
class FuelQuantities:
    distance_km: Decimal
    mileage_kmpl: Decimal
    base_litres: Decimal
    reserve_pct: int
    reserve_litres: Decimal
    planning_litres: Decimal


@dataclass(frozen=True)
class FuelCost:
    price_per_litre: Decimal
    base_cost: Decimal
    reserve_cost: Decimal
    planning_cost: Decimal


def to_decimal(value: float | int | str | Decimal) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def quantities(distance_m: float | Decimal, mileage_kmpl: float | Decimal, reserve_pct: int) -> FuelQuantities:
    if reserve_pct not in ALLOWED_RESERVE:
        raise CalculationError("reserve_pct must be 0, 10 or 20")
    dist_km = to_decimal(distance_m) / Decimal(1000)
    mileage = to_decimal(mileage_kmpl)
    if dist_km <= 0:
        raise CalculationError("distance must be positive")
    if mileage <= 0:
        raise CalculationError("mileage must be positive")
    base_exact = dist_km / mileage
    reserve_exact = base_exact * Decimal(reserve_pct) / Decimal(100)
    base = base_exact.quantize(LITRES_Q, ROUND_HALF_UP)
    reserve = reserve_exact.quantize(LITRES_Q, ROUND_HALF_UP)
    planning = (base_exact + reserve_exact).quantize(LITRES_Q, ROUND_HALF_UP)
    return FuelQuantities(dist_km.quantize(Decimal("0.1"), ROUND_HALF_UP), mileage, base, reserve_pct, reserve,
                          planning)


def cost(q: FuelQuantities, price_per_litre: float | Decimal) -> FuelCost:
    price = to_decimal(price_per_litre)
    if price <= 0:
        raise CalculationError("price must be positive")
    base_cost = (q.base_litres * price).quantize(MONEY_Q, ROUND_HALF_UP)
    reserve_cost = (q.reserve_litres * price).quantize(MONEY_Q, ROUND_HALF_UP)
    planning_cost = (q.planning_litres * price).quantize(MONEY_Q, ROUND_HALF_UP)
    return FuelCost(price.quantize(MONEY_Q, ROUND_HALF_UP), base_cost, reserve_cost, planning_cost)
