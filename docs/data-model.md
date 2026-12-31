# USD bond investigation data model

The first dataset supports an investigation of how a yield-curve shock affects several USD bond books. This contract defines the records that the first migrations and synthetic generator will produce.

## Tables and keys

| Table | One row represents | Key and required fields |
| --- | --- | --- |
| `dim_date` | One calendar date | `business_date` (primary key), `is_business_day`. The generated `trading_date` is populated only on business days. |
| `dim_book` | One effective version of a trading book | `book_version_id` (primary key), stable `book_id`, `book_name`, `desk_id`, `effective_from`, `effective_to`. An open-ended version has a null `effective_to`. |
| `dim_yield_curve` | One curve used to price bonds | `curve_id` (primary key). |
| `dim_curve_tenor` | One required tenor for a curve | Primary key (`curve_id`, `tenor_months`). |
| `dim_instrument` | One fixed-rate USD government bond | `instrument_id` (primary key), `currency_code`, `issue_date`, `maturity_date`, `annual_coupon_rate`, `coupon_frequency`, `day_count_convention`, `curve_id`. |
| `dim_position` | One persistent book and instrument pair | `position_id` (primary key), unique pair (`book_id`, `instrument_id`). |
| `fact_trades` | One executed synthetic trade | `trade_id` (primary key), `business_date`, `settlement_date`, `book_version_id`, `book_id`, `instrument_id`, `face_amount_delta_usd`, `dirty_price_per_100`, `fees_usd`. |
| `fact_positions` | One end-of-day position per book and instrument | Primary key (`position_id`, `business_date`). Stores `book_version_id`, `book_id`, `instrument_id`, `face_amount_usd`, `dirty_price_per_100` and generated `market_value_usd`. |
| `fact_market_data` | One end-of-day yield observation per curve tenor | Primary key (`curve_id`, `tenor_months`, `business_date`). Stores `yield_rate` and `observed_at`. |
| `fact_pnl` | One daily P&L measure per position | Primary key (`position_id`, `business_date`, `measure_id`). Stores `pnl_usd`, `certification_status` and `calculation_run_id`. The initial measure is `OFFICIAL_PNL`. |

## Financial and data-quality rules

- Store USD amounts and rates as decimals. Yield and coupon rates are decimal fractions, so 4.25% is `0.0425`. A 25 basis point upward shock adds `0.0025` to the affected yields.
- Face amount is signed. Buys and long positions are positive. Dirty price includes accrued interest and is quoted in USD per USD 100 of face amount. PostgreSQL generates market value as signed face amount multiplied by dirty price and divided by 100, rounded to four decimal places.
- Positions and P&L use trade-date accounting. Recognize signed trade cash flows on the trade date and record settlement dates for traceability. Calculate daily P&L as closing market value minus opening market value, plus net trade proceeds and coupon or redemption cash flows, less fees. Use positive cash flows for cash received. Post a zero closing position on an exit or maturity date so the day’s P&L has a matching position snapshot.
- Trades and position snapshots reference the book version effective on their business date. PostgreSQL checks validity ranges using temporal foreign keys. A book version includes its start date and ends before its end date. Versions for the same book cannot overlap.
- Use the prior business day in `dim_date` for opening values and the prior close yield curve. The database rejects duplicate observations and tenors outside the curve definition. Check for missing required tenors when validating the complete daily batch for publication.
- Each fact records its `source_system` and UUID `batch_id`. P&L also records a UUID `calculation_run_id` and a `preliminary` or `certified` status. Use certified P&L by default.
- Sum official P&L across disjoint positions. Compare the two daily totals for a period-over-period movement and investigate each day’s underlying P&L drivers separately.
