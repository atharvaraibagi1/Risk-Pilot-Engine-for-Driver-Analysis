from typing import Literal

from pydantic import BaseModel

Metric = Literal["pnl", "var", "expected_shortfall", "stress"]


class MetricDefinition(BaseModel):
    label: str
    methodology: str


CATALOG: dict[Metric, MetricDefinition] = {
    "pnl": MetricDefinition(label="Official P&L", methodology=
        "Certified trade-date P&L in USD. Sum positions once. Compare daily totals across closes. "
        "Reprice opening positions first at the unchanged curve and then at the new curve. "
        "Trade execution, fees and any residual bridge to official P&L."),
    "var": MetricDefinition(label="99% Value at Risk", methodology=
        "One-day normal VaR using a single parallel yield factor with an assumed 5 bp daily volatility. "
        "Signed DV01 is the dollar price change for a +1 bp shift. Net signed DV01 before calculating risk. "
        "Book contributions allocate the net portfolio risk by signed sensitivity."),
    "expected_shortfall": MetricDefinition(label="99% Expected Shortfall", methodology=
        "Mean model loss in the worst 1% of outcomes under the same one-day normal, parallel-factor model. "
        "Volatility is a fixed scenario assumption. Net signed DV01 before applying the normal tail multiplier."),
    "stress": MetricDefinition(label="Parallel stress P&L", methodology=
        "Reprice each closing position under the requested parallel yield shock. Sum stressed less base valuations. "
        "A negative result is a loss. Each date uses its own positions and market close."),
}
