"""Create the USD bond investigation schema."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    op.execute("""
        CREATE TABLE dim_date (
            business_date date PRIMARY KEY CHECK (isfinite(business_date)),
            is_business_day boolean NOT NULL,
            trading_date date GENERATED ALWAYS AS (
                CASE WHEN is_business_day THEN business_date END
            ) STORED UNIQUE
        )
    """)
    op.execute("""
        CREATE TABLE dim_book (
            book_version_id bigint PRIMARY KEY,
            book_id bigint NOT NULL,
            book_name text NOT NULL,
            desk_id bigint NOT NULL,
            effective_from date NOT NULL CHECK (isfinite(effective_from)),
            effective_to date,
            valid_during daterange GENERATED ALWAYS AS (
                daterange(effective_from, effective_to, '[)')
            ) STORED NOT NULL,
            CONSTRAINT dim_book_valid_dates CHECK (
                effective_to IS NULL OR (isfinite(effective_to) AND effective_to > effective_from)
            ),
            CONSTRAINT dim_book_nonoverlapping_versions UNIQUE (book_id, valid_during WITHOUT OVERLAPS),
            CONSTRAINT dim_book_version_period UNIQUE (book_version_id, book_id, valid_during WITHOUT OVERLAPS)
        )
    """)
    op.execute("CREATE TABLE dim_yield_curve (curve_id bigint PRIMARY KEY)")
    op.execute("""
        CREATE TABLE dim_curve_tenor (
            curve_id bigint NOT NULL REFERENCES dim_yield_curve (curve_id),
            tenor_months integer NOT NULL CHECK (tenor_months > 0),
            PRIMARY KEY (curve_id, tenor_months)
        )
    """)
    op.execute("""
        CREATE TABLE dim_instrument (
            instrument_id bigint PRIMARY KEY,
            currency_code text NOT NULL CHECK (currency_code = 'USD'),
            issue_date date NOT NULL CHECK (isfinite(issue_date)),
            maturity_date date NOT NULL CHECK (isfinite(maturity_date) AND maturity_date > issue_date),
            annual_coupon_rate numeric(16, 8) NOT NULL CHECK (
                annual_coupon_rate >= 0 AND annual_coupon_rate <> 'NaN'::numeric
            ),
            coupon_frequency smallint NOT NULL CHECK (
                coupon_frequency >= 0 AND (coupon_frequency > 0 OR annual_coupon_rate = 0)
            ),
            day_count_convention text NOT NULL,
            curve_id bigint NOT NULL REFERENCES dim_yield_curve (curve_id)
        )
    """)
    op.execute("""
        CREATE TABLE dim_position (
            position_id bigint PRIMARY KEY,
            book_id bigint NOT NULL,
            instrument_id bigint NOT NULL REFERENCES dim_instrument (instrument_id),
            UNIQUE (book_id, instrument_id),
            UNIQUE (position_id, book_id, instrument_id)
        )
    """)
    op.execute("""
        CREATE TABLE fact_trades (
            trade_id bigint PRIMARY KEY,
            business_date date NOT NULL REFERENCES dim_date (trading_date),
            settlement_date date NOT NULL REFERENCES dim_date (business_date),
            book_version_id bigint NOT NULL,
            book_id bigint NOT NULL,
            instrument_id bigint NOT NULL REFERENCES dim_instrument (instrument_id),
            face_amount_delta_usd numeric(22, 4) NOT NULL CHECK (
                face_amount_delta_usd <> 0 AND face_amount_delta_usd <> 'NaN'::numeric
            ),
            dirty_price_per_100 numeric(18, 8) NOT NULL CHECK (
                dirty_price_per_100 > 0 AND dirty_price_per_100 <> 'NaN'::numeric
            ),
            fees_usd numeric(22, 4) NOT NULL CHECK (fees_usd >= 0 AND fees_usd <> 'NaN'::numeric),
            source_system text NOT NULL,
            batch_id uuid NOT NULL,
            business_period daterange GENERATED ALWAYS AS (
                daterange(business_date, business_date + 1, '[)')
            ) STORED NOT NULL,
            CHECK (settlement_date >= business_date),
            CONSTRAINT fact_trades_effective_book FOREIGN KEY (book_version_id, book_id, PERIOD business_period)
                REFERENCES dim_book (book_version_id, book_id, PERIOD valid_during)
        )
    """)
    op.execute("""
        CREATE TABLE fact_positions (
            position_id bigint NOT NULL,
            business_date date NOT NULL REFERENCES dim_date (trading_date),
            book_version_id bigint NOT NULL,
            book_id bigint NOT NULL,
            instrument_id bigint NOT NULL,
            face_amount_usd numeric(22, 4) NOT NULL CHECK (face_amount_usd <> 'NaN'::numeric),
            dirty_price_per_100 numeric(18, 8) NOT NULL CHECK (
                dirty_price_per_100 >= 0 AND dirty_price_per_100 <> 'NaN'::numeric
            ),
            market_value_usd numeric(22, 4) GENERATED ALWAYS AS (
                round(face_amount_usd * dirty_price_per_100 / 100, 4)
            ) STORED,
            source_system text NOT NULL,
            batch_id uuid NOT NULL,
            business_period daterange GENERATED ALWAYS AS (
                daterange(business_date, business_date + 1, '[)')
            ) STORED NOT NULL,
            PRIMARY KEY (position_id, business_date),
            CONSTRAINT fact_positions_identity FOREIGN KEY (position_id, book_id, instrument_id)
                REFERENCES dim_position (position_id, book_id, instrument_id),
            CONSTRAINT fact_positions_effective_book FOREIGN KEY (book_version_id, book_id, PERIOD business_period)
                REFERENCES dim_book (book_version_id, book_id, PERIOD valid_during)
        )
    """)
    op.execute("""
        CREATE TABLE fact_market_data (
            curve_id bigint NOT NULL,
            tenor_months integer NOT NULL,
            business_date date NOT NULL REFERENCES dim_date (trading_date),
            yield_rate numeric(16, 8) NOT NULL CHECK (yield_rate <> 'NaN'::numeric),
            observed_at timestamptz NOT NULL,
            source_system text NOT NULL,
            batch_id uuid NOT NULL,
            PRIMARY KEY (curve_id, tenor_months, business_date),
            FOREIGN KEY (curve_id, tenor_months) REFERENCES dim_curve_tenor (curve_id, tenor_months)
        )
    """)
    op.execute("""
        CREATE TABLE fact_pnl (
            position_id bigint NOT NULL,
            business_date date NOT NULL,
            measure_id text NOT NULL CHECK (measure_id = 'OFFICIAL_PNL'),
            pnl_usd numeric(22, 4) NOT NULL CHECK (pnl_usd <> 'NaN'::numeric),
            certification_status text NOT NULL CHECK (certification_status IN ('preliminary', 'certified')),
            calculation_run_id uuid NOT NULL,
            source_system text NOT NULL,
            batch_id uuid NOT NULL,
            PRIMARY KEY (position_id, business_date, measure_id),
            FOREIGN KEY (position_id, business_date) REFERENCES fact_positions (position_id, business_date)
        )
    """)

    op.create_index("ix_fact_trades_date", "fact_trades", ["business_date"])
    op.create_index("ix_fact_positions_date_book", "fact_positions", ["business_date", "book_id"])
    op.create_index("ix_fact_market_data_date", "fact_market_data", ["business_date"])
    op.create_index("ix_fact_pnl_date_measure", "fact_pnl", ["business_date", "measure_id", "certification_status"])


def downgrade() -> None:
    op.drop_table("fact_pnl")
    op.drop_table("fact_market_data")
    op.drop_table("fact_positions")
    op.drop_table("fact_trades")
    op.drop_table("dim_position")
    op.drop_table("dim_instrument")
    op.drop_table("dim_curve_tenor")
    op.drop_table("dim_yield_curve")
    op.drop_table("dim_book")
    op.drop_table("dim_date")
