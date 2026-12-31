"""Deterministic pricing and one-factor risk for the synthetic Treasury books."""

from decimal import Decimal
from statistics import NormalDist

from data_engineering.synthetic.usd_bonds import market_value, price_per_100

BP = Decimal("0.0001")
DAILY_YIELD_VOL_BPS = Decimal(5)
NORMAL = NormalDist()
CONFIDENCE = 0.99
Z = Decimal(str(NORMAL.inv_cdf(CONFIDENCE)))
TAIL_MULTIPLIER = Decimal(str(NORMAL.pdf(float(Z)) / (1 - CONFIDENCE)))


def value(row: dict, day, rate: Decimal, face: Decimal | None = None) -> Decimal:
    amount = row["face_amount_usd"] if face is None else face
    return market_value(amount, price_per_100(day, row["maturity_date"], rate))


def risk(row: dict, day, rate: Decimal, shock_bps: int) -> tuple[Decimal, Decimal]:
    base = value(row, day, rate)
    return value(row, day, rate + BP) - base, value(row, day, rate + shock_bps * BP) - base


def tail_risk(signed_dv01: Decimal, multiplier: Decimal) -> Decimal:
    return abs(signed_dv01) * DAILY_YIELD_VOL_BPS * multiplier
