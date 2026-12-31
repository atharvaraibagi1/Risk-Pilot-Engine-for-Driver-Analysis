"""Provision the restricted database role for the local Compose stack."""

import os

import psycopg
from psycopg import sql


def main() -> None:
    admin_url = os.environ["RISK_PILOT_DATABASE_URL"]
    password = os.environ["RISK_PILOT_APP_DB_PASSWORD"]
    with psycopg.connect(admin_url) as connection:
        role = connection.execute("SELECT 1 FROM pg_roles WHERE rolname = 'risk_pilot_app'").fetchone()
        if role is None:
            connection.execute("CREATE ROLE risk_pilot_app LOGIN")
        connection.execute(sql.SQL("ALTER ROLE risk_pilot_app PASSWORD {}").format(sql.Literal(password)))
        connection.execute("GRANT USAGE ON SCHEMA public TO risk_pilot_app")
        connection.execute("""
            GRANT SELECT ON dim_date, dim_book, dim_instrument, dim_curve_tenor,
            fact_positions, fact_trades, fact_market_data, fact_pnl TO risk_pilot_app
        """)
        connection.execute("GRANT SELECT, INSERT ON investigation_audit TO risk_pilot_app")


if __name__ == "__main__":
    main()
