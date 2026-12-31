import os
from contextlib import contextmanager
from datetime import date

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


class InvestigationError(Exception):
    pass


@contextmanager
def database():
    url = os.getenv("RISK_PILOT_DATABASE_URL")
    if not url:
        raise InvestigationError("The Risk Pilot database is not configured.")
    if url.startswith("postgresql+psycopg://"):
        url = url.replace("postgresql+psycopg://", "postgresql://", 1)
    with psycopg.connect(url, row_factory=dict_row, connect_timeout=5, options="-c statement_timeout=5000") as connection:
        yield connection


def dates(connection, comparison_ready: bool = True) -> list[date]:
    return [row["business_date"] for row in connection.execute("""
        WITH certified AS (
            SELECT p.business_date
            FROM fact_positions p
            LEFT JOIN fact_pnl f USING (position_id, business_date)
            GROUP BY p.business_date
            HAVING bool_and(coalesce(f.certification_status = 'certified', false))
        )
        SELECT c.business_date FROM certified c
        JOIN LATERAL (
            SELECT max(business_date) AS business_date FROM dim_date
            WHERE is_business_day AND business_date < c.business_date
        ) previous ON true
        LEFT JOIN certified p ON p.business_date = previous.business_date
        WHERE NOT %s OR p.business_date IS NOT NULL
        ORDER BY c.business_date DESC LIMIT 250
    """, (comparison_ready,))]


def snapshot(connection, day: date, book_id: int | None) -> dict:
    rows = connection.execute("""
        SELECT p.position_id, p.book_id, b.book_name, p.face_amount_usd, p.market_value_usd,
               i.instrument_id, i.maturity_date, i.annual_coupon_rate, i.day_count_convention, i.curve_id,
               pnl.pnl_usd, pnl.calculation_run_id, pnl.batch_id AS pnl_batch, p.batch_id AS position_batch,
               p.dirty_price_per_100
        FROM fact_positions p
        JOIN dim_book b USING (book_version_id)
        JOIN dim_instrument i USING (instrument_id)
        JOIN fact_pnl pnl USING (position_id, business_date)
        WHERE p.business_date = %(date)s AND pnl.certification_status = 'certified'
          AND (%(book)s::bigint IS NULL OR p.book_id = %(book)s::bigint)
        ORDER BY p.position_id
    """, {"date": day, "book": book_id}).fetchall()
    if not rows:
        raise InvestigationError(f"No certified positions for the selected scope on {day}.")
    market = connection.execute("""
        SELECT t.curve_id, t.tenor_months, m.yield_rate, m.batch_id FROM dim_curve_tenor t
        LEFT JOIN fact_market_data m ON (t.curve_id, t.tenor_months, m.business_date) =
                                        (m.curve_id, m.tenor_months, %s)
        WHERE t.curve_id = ANY(%s)
    """, (day, list({row["curve_id"] for row in rows}))).fetchall()
    curves = {}
    for row in market:
        if row["yield_rate"] is None or row["yield_rate"] <= -1:
            raise InvestigationError(f"Missing or invalid yield for curve {row['curve_id']} on {day}.")
        if curves.setdefault(row["curve_id"], row["yield_rate"]) != row["yield_rate"]:
            raise InvestigationError("The current pricing methodology requires a flat yield curve.")
    if any(row["curve_id"] not in curves for row in rows):
        raise InvestigationError(f"A position has no published curve on {day}.")
    if any(row["annual_coupon_rate"] != 0 or row["day_count_convention"] != "ACT/365F"
           or row["maturity_date"] <= day for row in rows):
        raise InvestigationError("The current methodology supports unmatured ACT/365F zero-coupon bonds.")
    return {"rows": rows, "curves": curves, "market": market,
            "trades": trades(connection, day)}


def trades(connection, day: date, after: date | None = None) -> dict:
    rows = connection.execute("""
        SELECT book_id, instrument_id, sum(face_amount_delta_usd) AS face,
               sum(round(face_amount_delta_usd * dirty_price_per_100 / 100, 4)) AS executed,
               sum(fees_usd) AS fees, array_agg(DISTINCT batch_id) AS batches
        FROM fact_trades
        WHERE business_date <= %(day)s AND
            (%(after)s::date IS NOT NULL AND business_date > %(after)s::date
             OR %(after)s::date IS NULL AND business_date = %(day)s)
        GROUP BY book_id, instrument_id
    """, {"day": day, "after": after})
    return {(row["book_id"], row["instrument_id"]): row for row in rows}


def save(connection, report: dict) -> None:
    connection.execute("INSERT INTO investigation_audit (investigation_id, report) VALUES (%s, %s)",
                       (report["investigation_id"], Jsonb(report)))


def pnl_history(connection, before: date, book_id: int | None) -> list:
    return [row["daily_pnl"] for row in connection.execute("""
        SELECT sum(f.pnl_usd) AS daily_pnl FROM fact_positions p
        LEFT JOIN fact_pnl f USING (position_id, business_date)
        WHERE p.business_date < %(date)s AND (%(book)s::bigint IS NULL OR p.book_id = %(book)s::bigint)
        GROUP BY p.business_date
        HAVING bool_and(coalesce(f.certification_status = 'certified', false))
        ORDER BY p.business_date DESC LIMIT 30
    """, {"date": before, "book": book_id})]
