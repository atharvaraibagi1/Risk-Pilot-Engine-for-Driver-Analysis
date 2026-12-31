import asyncio
import json
import os
from collections.abc import Iterator
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import IntegrityError

from data_engineering.synthetic.load_usd_bonds import load_dataset
from backend.app.main import app


@pytest.fixture
def migrated_database(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Engine, Config]]:
    configured_url = os.getenv("RISK_PILOT_TEST_DATABASE_URL")
    if not configured_url:
        pytest.skip("Set RISK_PILOT_TEST_DATABASE_URL to run PostgreSQL integration tests.")

    admin_url = make_url(configured_url).set(drivername="postgresql+psycopg")
    database_name = f"risk_pilot_test_{uuid4().hex}"
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as connection:
            connection.exec_driver_sql(f"CREATE DATABASE {database_name}")

        database_url = admin_url.set(database=database_name)
        monkeypatch.setenv("RISK_PILOT_DATABASE_URL", database_url.render_as_string(hide_password=False))
        engine = create_engine(database_url)
        try:
            config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
            command.upgrade(config, "head")
            yield engine, config
        finally:
            engine.dispose()
            with admin_engine.connect() as connection:
                connection.exec_driver_sql(f"DROP DATABASE {database_name}")
    finally:
        admin_engine.dispose()


def test_migration_round_trip(migrated_database: tuple[Engine, Config]) -> None:
    engine, config = migrated_database
    business_tables = {
        "dim_date", "dim_book", "dim_yield_curve", "dim_curve_tenor", "dim_instrument",
        "dim_position", "fact_trades", "fact_positions", "fact_market_data", "fact_pnl",
    }

    command.upgrade(config, "head")
    assert business_tables <= set(inspect(engine).get_table_names())

    command.downgrade(config, "base")
    assert business_tables.isdisjoint(inspect(engine).get_table_names())

    command.upgrade(config, "head")
    assert business_tables <= set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one() == "0002"


def test_usd_bond_constraints(migrated_database: tuple[Engine, Config]) -> None:
    engine, _ = migrated_database
    with engine.begin() as connection:
        connection.exec_driver_sql("""
            INSERT INTO dim_date (business_date, is_business_day) VALUES
                ('2026-01-02', true), ('2026-01-03', false), ('2026-01-05', true), ('2026-01-06', true);
            INSERT INTO dim_book (book_version_id, book_id, book_name, desk_id, effective_from, effective_to) VALUES
                (1, 100, 'USD Government Bonds', 10, '2026-01-02', '2026-01-05'),
                (2, 100, 'USD Government Bonds', 20, '2026-01-05', NULL);
            INSERT INTO dim_yield_curve VALUES (1);
            INSERT INTO dim_curve_tenor VALUES (1, 60);
            INSERT INTO dim_instrument VALUES (1, 'USD', '2025-01-02', '2030-01-02', 0.0425, 2, 'ACT/ACT', 1);
            INSERT INTO dim_position VALUES (1, 100, 1);
            INSERT INTO fact_trades (
                trade_id, business_date, settlement_date, book_version_id, book_id, instrument_id,
                face_amount_delta_usd, dirty_price_per_100, fees_usd, source_system, batch_id
            ) VALUES (1, '2026-01-02', '2026-01-05', 1, 100, 1, -1000000, 99.25, 2.50, 'booking',
                      '00000000-0000-4000-8000-000000000001');
            INSERT INTO fact_positions (
                position_id, business_date, book_version_id, book_id, instrument_id,
                face_amount_usd, dirty_price_per_100, source_system, batch_id
            ) VALUES
                (1, '2026-01-02', 1, 100, 1, -1000000, 99.25, 'positions', '00000000-0000-4000-8000-000000000001'),
                (1, '2026-01-05', 2, 100, 1, 0, 0, 'positions', '00000000-0000-4000-8000-000000000002');
            INSERT INTO fact_market_data VALUES
                (1, 60, '2026-01-02', -0.001, '2026-01-02 21:00:00+00', 'market',
                 '00000000-0000-4000-8000-000000000001'),
                (1, 60, '2026-01-05', 0.0425, '2026-01-05 21:00:00+00', 'market',
                 '00000000-0000-4000-8000-000000000002');
            INSERT INTO fact_pnl VALUES (
                1, '2026-01-05', 'OFFICIAL_PNL', 1000.01, 'certified', '00000000-0000-4000-8000-000000000003',
                'pnl', '00000000-0000-4000-8000-000000000002'
            );
        """)

        values = connection.exec_driver_sql(
            "SELECT market_value_usd FROM fact_positions ORDER BY business_date"
        ).scalars().all()
        assert values == [Decimal("-992500.0000"), Decimal("0.0000")]

        invalid_changes = [
            ("INSERT INTO dim_book (book_version_id, book_id, book_name, desk_id, effective_from) "
             "VALUES (3, 100, 'Overlapping Book', 30, '2026-01-03')", "23P01"),
            ("UPDATE fact_trades SET business_date = '2026-01-05' WHERE trade_id = 1", "23503"),
            ("UPDATE fact_positions SET book_version_id = 1 WHERE business_date = '2026-01-05'", "23503"),
            ("UPDATE dim_book SET effective_from = '2026-01-06' WHERE book_version_id = 2", "23503"),
            ("UPDATE fact_market_data SET business_date = '2026-01-02' WHERE business_date = '2026-01-05'", "23505"),
            ("UPDATE fact_market_data SET business_date = '2026-01-03' WHERE business_date = '2026-01-05'", "23503"),
            ("UPDATE fact_market_data SET tenor_months = 120 WHERE business_date = '2026-01-05'", "23503"),
            ("UPDATE fact_pnl SET business_date = '2026-01-06'", "23503"),
            ("UPDATE fact_pnl SET certification_status = 'unknown'", "23514"),
        ]
        for statement, sqlstate in invalid_changes:
            with pytest.raises(IntegrityError) as error, connection.begin_nested():
                connection.exec_driver_sql(statement)
            assert error.value.orig.sqlstate == sqlstate, statement


def test_synthetic_bond_load(migrated_database: tuple[Engine, Config]) -> None:
    engine, _ = migrated_database
    url = engine.url.render_as_string(hide_password=False)
    truth = load_dataset(url)
    assert load_dataset(url) == truth

    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM fact_pnl").scalar_one() == 12
        assert connection.exec_driver_sql("SELECT count(*) FROM fact_trades").scalar_one() == 4
        differences = connection.exec_driver_sql("""
            WITH positions AS (
                SELECT position_id, business_date, book_id, instrument_id, market_value_usd,
                       lag(market_value_usd, 1, 0) OVER (PARTITION BY position_id ORDER BY business_date) AS opening_value
                FROM fact_positions
            ), trades AS (
                SELECT book_id, instrument_id, business_date,
                       sum(round(face_amount_delta_usd * dirty_price_per_100 / 100, 4) + fees_usd) AS net_outflow
                FROM fact_trades
                GROUP BY book_id, instrument_id, business_date
            )
            SELECT pnl_usd - (market_value_usd - opening_value - coalesce(net_outflow, 0))
            FROM positions
            JOIN fact_pnl USING (position_id, business_date)
            LEFT JOIN trades USING (book_id, instrument_id, business_date)
        """).scalars().all()
    assert differences == [Decimal(0)] * 12

    duration, hedge, short_maturity = truth["books"]
    assert duration["yield_shock_on_opening_usd"] < short_maturity["yield_shock_on_opening_usd"] < 0
    assert hedge["yield_shock_on_opening_usd"] > 0
    assert duration["intraday_trade_usd"] < 0
    for book in truth["books"]:
        assert book["shock_day_pnl_usd"] == sum(book[key] for key in (
            "carry_usd", "yield_shock_on_opening_usd", "intraday_trade_usd", "fees_usd"
        ))

    with engine.begin() as connection:
        connection.exec_driver_sql("DELETE FROM fact_pnl WHERE business_date = '2026-01-08'")
        connection.exec_driver_sql("UPDATE fact_pnl SET pnl_usd = 1 WHERE business_date = '2026-01-13'")
    with pytest.raises(ValueError, match="conflicts with existing fact_pnl"):
        load_dataset(url)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM fact_pnl").scalar_one() == 9


def test_investigation_api(migrated_database: tuple[Engine, Config], monkeypatch: pytest.MonkeyPatch) -> None:
    engine, _ = migrated_database
    truth = load_dataset(engine.url.render_as_string(hide_password=False))
    monkeypatch.setenv("RISK_PILOT_API_TOKEN", "integration-test-token")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    async def exercise() -> None:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
            assert (await client.get("/api/catalog")).status_code == 401
            client.headers["Authorization"] = "Bearer integration-test-token"
            catalog = (await client.get("/api/catalog")).json()
            assert "2026-01-12" in catalog["dates"]
            pnl_reply = await client.post("/api/investigations", json={"question": "Why did P&L fall on 2026-01-12?"})
            assert pnl_reply.status_code == 200, pnl_reply.text
            report = pnl_reply.json()
            assert report["as_of"] == "2026-01-12"
            assert Decimal(report["current"]) == sum(book["shock_day_pnl_usd"] for book in truth["books"])
            assert Decimal(report["drivers"]["Yield repricing"]) == sum(book["yield_shock_on_opening_usd"] for book in truth["books"])
            assert report["reconciliation"]["status"] == "passed"
            archived = await client.get(f"/api/investigations/{report['investigation_id']}")
            assert archived.json() == report

            for metric in ("var", "expected_shortfall", "stress"):
                reply = await client.post("/api/investigations", json={"metric": metric, "as_of": "2026-01-12"})
                assert reply.status_code == 200, reply.text
                risk_report = reply.json()
                assert risk_report["reconciliation"]["status"] == "passed"
                assert sum(map(Decimal, risk_report["drivers"].values())) == pytest.approx(
                    Decimal(risk_report["change"]), abs=Decimal("0.0002")
                )

            book = truth["books"][0]
            reply = await client.post("/api/investigations", json={"metric": "pnl", "as_of": "2026-01-12", "book_id": book["book_id"]})
            assert reply.status_code == 200, reply.text
            assert Decimal(reply.json()["current"]) == book["shock_day_pnl_usd"]
            assert (await client.post("/api/investigations", json={"metric": "pnl", "as_of": "2026-01-08"})).status_code == 422

            stream = await client.post("/api/investigations/stream", json={
                "question": "What drove P&L from January 9 to January 13, 2026?"
            })
            events = [json.loads(line) for line in stream.text.splitlines()]
            assert [event["tool"] for event in events[:-1]] == [
                "resolve_intent", "resolve_scope", "read_certified_snapshots", "calculate_drivers",
                "validate_reconciliation", "write_audit_report",
            ]
            range_report = events[-1]["report"]
            assert (range_report["reference_date"], range_report["as_of"]) == ("2026-01-09", "2026-01-13")
            assert range_report["driver_basis"] == "change_between_closes"
            assert sum(map(Decimal, range_report["drivers"].values())) == Decimal(range_report["change"])
            assert range_report["reconciliation"]["status"] == "passed"
            follow_up = await client.post("/api/investigations", json={
                "question": "Run a +50 bp stress scenario", "context_as_of": range_report["as_of"],
                "context_reference_date": range_report["reference_date"],
            })
            assert follow_up.status_code == 200, follow_up.text
            assert follow_up.json()["shock_bps"] == 50
            assert follow_up.json()["reference_date"] == range_report["reference_date"]

    asyncio.run(exercise())
