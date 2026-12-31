import os
from decimal import Decimal, InvalidOperation
from statistics import mean, stdev

from backend.app.repository import InvestigationError


def pnl_anomaly(observed: Decimal, history: list[Decimal]) -> dict:
    if len(history) < 10:
        return {"status": "insufficient history", "observations": len(history), "minimum": 10}
    volatility = stdev(history)
    if not volatility:
        return {"status": "insufficient variation", "observations": len(history)}
    score = (observed - mean(history)) / volatility
    return {"status": "flagged" if abs(score) >= 3 else "within threshold", "observations": len(history),
            "z_score": str(round(score, 2))}


def var_limit(current: Decimal, book_id: int | None) -> dict:
    configured = os.getenv("RISK_PILOT_VAR_LIMIT_USD")
    if not configured or book_id is not None:
        return {"status": "not configured"}
    try:
        limit = Decimal(configured)
    except InvalidOperation as error:
        raise InvestigationError("The configured firm VaR limit must be a positive USD amount.") from error
    if not limit.is_finite() or limit <= 0:
        raise InvestigationError("The configured firm VaR limit must be a positive USD amount.")
    return {"status": "breached" if current > limit else "within limit", "limit_usd": str(limit),
            "utilization_pct": str(round(current / limit * 100, 2))}
