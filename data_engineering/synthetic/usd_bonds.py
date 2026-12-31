"""Reproducible trade and market inputs for the first USD bond investigation."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal, localcontext
from uuid import NAMESPACE_URL, uuid5

START = date(2026, 1, 8)
REFERENCE = date(2026, 1, 9)
SHOCK_DATE = date(2026, 1, 12)
BASE_YIELD = Decimal("0.0400")
SHOCK = Decimal("0.0025")
SOURCE = "synthetic_usd_bond_shock_v1"
CURVE_ID = 730000


@dataclass(frozen=True)
class Book:
    id: int
    name: str
    instrument_id: int
    opening_face: int
    shock_trade_face: int = 0


MATURITIES = {730101: date(2031, 1, 8), 730102: date(2028, 1, 8)}
BOOKS = (
    Book(730001, "USD Duration", 730101, 2_000_000, 250_000),
    Book(730002, "USD Treasury Hedge", 730101, -500_000),
    Book(730003, "USD Short Maturity", 730102, 1_000_000),
)


def price_per_100(as_of: date, maturity: date, annual_yield: Decimal) -> Decimal:
    with localcontext(prec=36):
        years = Decimal((maturity - as_of).days) / 365
        price = 100 / (1 + annual_yield) ** years
        return price.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)


def market_value(face_amount: int, price: Decimal) -> Decimal:
    return (face_amount * price / 100).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def generate_dataset() -> tuple[dict[str, list[dict]], dict]:
    rows: dict[str, list[dict]] = {
        "dim_date": [], "dim_book": [], "dim_yield_curve": [{"curve_id": CURVE_ID}],
        "dim_curve_tenor": [], "dim_instrument": [], "dim_position": [],
        "fact_trades": [], "fact_positions": [], "fact_market_data": [], "fact_pnl": [],
    }
    trading_dates = (START, REFERENCE, SHOCK_DATE, SHOCK_DATE + timedelta(days=1))
    tenors = (24, 60, 120)
    rows["dim_date"] = [
        {"business_date": day, "is_business_day": day in trading_dates}
        for day in (START + timedelta(days=offset) for offset in range(6))
    ]
    rows["dim_curve_tenor"] = [{"curve_id": CURVE_ID, "tenor_months": tenor} for tenor in tenors]
    rows["dim_instrument"] = [
        {"instrument_id": instrument_id, "currency_code": "USD", "issue_date": date(2025, 1, 8),
         "maturity_date": maturity, "annual_coupon_rate": Decimal(0), "coupon_frequency": 0,
         "day_count_convention": "ACT/365F", "curve_id": CURVE_ID}
        for instrument_id, maturity in MATURITIES.items()
    ]
    for book in BOOKS:
        rows["dim_book"].append({"book_version_id": book.id, "book_id": book.id, "book_name": book.name,
                                 "desk_id": CURVE_ID, "effective_from": START, "effective_to": None})
        rows["dim_position"].append({"position_id": book.id, "book_id": book.id, "instrument_id": book.instrument_id})

    ground_truth = {"scenario": SOURCE, "reference_date": REFERENCE, "shock_date": SHOCK_DATE,
                    "yield_shock_bps": 25, "books": []}
    face_amounts = dict.fromkeys((book.id for book in BOOKS), 0)
    prior_marks = dict.fromkeys(face_amounts, Decimal(0))
    prior_pnl = dict.fromkeys(face_amounts, Decimal(0))

    for day_index, day in enumerate(trading_dates):
        annual_yield = BASE_YIELD if day < SHOCK_DATE else BASE_YIELD + SHOCK
        lineage = {"source_system": SOURCE, "batch_id": uuid5(NAMESPACE_URL, f"{SOURCE}/{day}/batch")}
        calculation_run_id = uuid5(NAMESPACE_URL, f"{SOURCE}/{day}/pnl")
        for tenor in tenors:
            rows["fact_market_data"].append({"curve_id": CURVE_ID, "tenor_months": tenor,
                "business_date": day, "yield_rate": annual_yield,
                "observed_at": datetime.combine(day, time(21), UTC), **lineage})

        for book in BOOKS:
            maturity = MATURITIES[book.instrument_id]
            close_price = price_per_100(day, maturity, annual_yield)
            execution_price = price_per_100(day, maturity, BASE_YIELD) if day == SHOCK_DATE else close_price
            trade_face = book.opening_face if day == START else book.shock_trade_face if day == SHOCK_DATE else 0
            fees = Decimal("10.00") if trade_face else Decimal(0)
            book_keys = {"book_version_id": book.id, "book_id": book.id, "instrument_id": book.instrument_id}
            if trade_face:
                rows["fact_trades"].append({"trade_id": book.id * 10 + day_index,
                    "business_date": day, "settlement_date": trading_dates[day_index + 1],
                    "face_amount_delta_usd": trade_face, "dirty_price_per_100": execution_price,
                    "fees_usd": fees, **book_keys, **lineage})

            opening_face = face_amounts[book.id]
            face_amounts[book.id] += trade_face
            close_value = market_value(face_amounts[book.id], close_price)
            trade_value = market_value(trade_face, execution_price)
            opening_value = prior_marks[book.id]
            pnl = close_value - opening_value - trade_value - fees
            rows["fact_positions"].append({"position_id": book.id, "business_date": day,
                "face_amount_usd": face_amounts[book.id], "dirty_price_per_100": close_price,
                **book_keys, **lineage})
            rows["fact_pnl"].append({"position_id": book.id, "business_date": day, "measure_id": "OFFICIAL_PNL",
                "pnl_usd": pnl, "certification_status": "certified", "calculation_run_id": calculation_run_id,
                **lineage})

            if day == SHOCK_DATE:
                opening_unshocked = market_value(opening_face, execution_price)
                opening_shocked = market_value(opening_face, close_price)
                ground_truth["books"].append({"book_id": book.id, "book_name": book.name,
                    "reference_pnl_usd": prior_pnl[book.id], "shock_day_pnl_usd": pnl,
                    "daily_pnl_change_usd": pnl - prior_pnl[book.id],
                    "carry_usd": opening_unshocked - opening_value,
                    "yield_shock_on_opening_usd": opening_shocked - opening_unshocked,
                    "intraday_trade_usd": close_value - opening_shocked - trade_value, "fees_usd": -fees})
            prior_marks[book.id] = close_value
            prior_pnl[book.id] = pnl

    return rows, ground_truth
