from datetime import date
from decimal import Decimal
from itertools import product

import pytest

from backend.app.risk_math import TAIL_MULTIPLIER, Z, risk, tail_risk
from backend.app.risk_controls import pnl_anomaly, var_limit


@pytest.mark.parametrize("yield_rate,shock,face", tuple(product(
    map(Decimal, ("0.005", "0.02", "0.04", "0.06", "0.08")),
    (-100, -25, 0, 25, 100),
    (Decimal(-1_000_000), Decimal(0), Decimal(250_000), Decimal(2_000_000)),
)))
def test_parallel_rate_scenarios(yield_rate: Decimal, shock: int, face: Decimal) -> None:
    row = {"face_amount_usd": face, "maturity_date": date(2031, 1, 8)}
    dv01, stress = risk(row, date(2026, 1, 8), yield_rate, shock)
    short_dv01, short_stress = risk({**row, "face_amount_usd": -face}, date(2026, 1, 8), yield_rate, shock)
    exposure = face * shock
    if exposure:
        assert stress * exposure < 0
    else:
        assert stress == 0
    assert dv01 + short_dv01 == stress + short_stress == 0
    assert tail_risk(dv01, TAIL_MULTIPLIER) >= tail_risk(dv01, Z) >= 0


def test_nonadditive_risk_is_calculated_on_netted_sensitivity() -> None:
    rates, hedge = Decimal(-100), Decimal(25)
    assert tail_risk(rates + hedge, Z) < tail_risk(rates, Z) + tail_risk(hedge, Z)


def test_controls_use_explicit_baselines(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RISK_PILOT_VAR_LIMIT_USD", "25000")
    assert var_limit(Decimal(30_000), None)["status"] == "breached"
    assert var_limit(Decimal(30_000), 730001)["status"] == "not configured"
    assert pnl_anomaly(Decimal(100), [Decimal(1), Decimal(2)])["status"] == "insufficient history"
    assert pnl_anomaly(Decimal(100), list(map(Decimal, range(10))))["status"] == "flagged"
