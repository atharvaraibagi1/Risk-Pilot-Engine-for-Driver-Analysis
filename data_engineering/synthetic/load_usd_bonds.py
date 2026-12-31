"""Load the synthetic USD bond dataset and emit the scenario ground truth as JSON."""

import json
import os

import psycopg
from psycopg import sql

from data_engineering.synthetic.usd_bonds import generate_dataset

PRIMARY_KEYS = {
    "dim_date": ("business_date",),
    "dim_book": ("book_version_id",),
    "dim_yield_curve": ("curve_id",),
    "dim_curve_tenor": ("curve_id", "tenor_months"),
    "dim_instrument": ("instrument_id",),
    "dim_position": ("position_id",),
    "fact_trades": ("trade_id",),
    "fact_positions": ("position_id", "business_date"),
    "fact_market_data": ("curve_id", "tenor_months", "business_date"),
    "fact_pnl": ("position_id", "business_date", "measure_id"),
}


def load_dataset(database_url: str) -> dict:
    rows, ground_truth = generate_dataset()
    if database_url.startswith("postgresql+psycopg://"):
        database_url = database_url.replace("postgresql+psycopg://", "postgresql://", 1)

    with psycopg.connect(database_url) as connection:
        for table, records in rows.items():
            keys = PRIMARY_KEYS[table]
            identifier = sql.Identifier(table)
            columns = sql.SQL(", ").join(map(sql.Identifier, records[0]))
            insert = sql.SQL("INSERT INTO {} ({}) VALUES ({}) ON CONFLICT DO NOTHING").format(
                identifier, columns, sql.SQL(", ").join(map(sql.Placeholder, records[0]))
            )
            predicate = sql.SQL(" AND ").join(
                sql.SQL("{} = {}").format(sql.Identifier(key), sql.Placeholder(key)) for key in keys
            )
            lookup = sql.SQL("SELECT {} FROM {} WHERE {} FOR UPDATE").format(columns, identifier, predicate)
            for record in records:
                inserted = connection.execute(insert, record).rowcount
                if not inserted and connection.execute(lookup, record).fetchone() != tuple(record.values()):
                    key_values = ", ".join(str(record[key]) for key in keys)
                    raise ValueError(f"Synthetic data conflicts with existing {table} row ({key_values}).")

    return {**ground_truth, "row_counts": {table: len(records) for table, records in rows.items()}}


def main() -> None:
    database_url = os.getenv("RISK_PILOT_DATABASE_URL")
    if not database_url:
        raise SystemExit("Set RISK_PILOT_DATABASE_URL and apply the migrations before loading synthetic data.")
    print(json.dumps(load_dataset(database_url), default=str, indent=2))


if __name__ == "__main__":
    main()
