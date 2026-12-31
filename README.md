# Risk Pilot

Risk Pilot investigates certified P&L, 99% Value at Risk, 99% Expected Shortfall, and parallel rate stress for a synthetic USD Treasury portfolio. The workspace compares reporting closes, ranks position contributions, runs controlled repricing, and links each report to source batches and calculation runs.

## Start the product

With Docker Desktop running, start the database, API, and web workspace from the repository root.

```sh
docker compose up --build -d
```

Open [the investigation workspace](http://localhost:3000). The first run applies both migrations and loads the synthetic fixture automatically. [API documentation](http://localhost:8000/docs) includes the catalog, investigation, and audit endpoints. `docker compose logs bootstrap api` shows initialization and application status. `docker compose down` stops the stack and retains the database in its named volume.

The Analyst chat streams tool activity, scope, data checks, quantitative calculations, reconciliation, and the saved report ID. Ask a question such as “What drove P&L from Jan 9 to Jan 12?” or “Run a +50 bp stress scenario.” Follow-ups can reuse the dashboard’s date range. The expanded activity timeline shows the tools and their recorded outcomes. P&L comparisons use the two selected daily closes and compare their attribution where both opening snapshots are certified.

See [Risk Pilot design](DESIGN.md) for the visual system and [the frontend review](docs/design-review/README.md) for before-and-after screenshots and verification.

The default local intent resolver works without a key. To enable OpenAI, copy `.env.example` to `.env`, set `OPENAI_API_KEY` and `RISK_PILOT_OPENAI_MODEL`, and restart the stack. The model classifies the question into a supported metric. LangGraph calls the same deterministic investigation functions in both modes. The model receives the submitted question and the supported metric descriptions. API keys stay server-side. [OpenAI structured output documentation](https://developers.openai.com/api/docs/guides/structured-outputs)

The stack binds to localhost. Its API database role can read investigation inputs and append audit reports. `RISK_PILOT_API_TOKEN` optionally protects direct API routes. The browser workspace uses a same-origin proxy with the configured token. Shared deployment requires authentication at the web boundary.

## Local development

Install `uv` and use Python 3.12, the version selected in `.python-version`.

```sh
uv sync --locked
uv run uvicorn backend.app.main:app --reload
```

The API serves `GET /health` and interactive API documentation at `/docs` on port `8000`.

Run the tests with `uv run pytest`. The Next.js workspace can run separately with `npm ci` and `npm run dev` in `frontend/`.

## Run in Docker

```sh
docker build -t risk-pilot .
docker run --rm -p 8000:8000 risk-pilot
```

## First investigation

The [USD bond data model](docs/data-model.md) defines the tables and financial conventions for investigating a simulated yield-curve shock.

### Create the PostgreSQL schema

The migrations use PostgreSQL 18 or later for effective-date foreign keys. For a disposable local database, start a PostgreSQL 18 container and wait for it to accept connections before applying the migration. These commands use PowerShell.

```powershell
docker run --rm -d --name risk-pilot-postgres -p 127.0.0.1:5432:5432 -e POSTGRES_DB=risk_pilot -e POSTGRES_PASSWORD=risk_pilot_dev postgres:18
$env:RISK_PILOT_DATABASE_URL = 'postgresql://postgres:risk_pilot_dev@127.0.0.1:5432/risk_pilot'
uv run --locked alembic upgrade head
uv run --locked alembic current
```

`alembic upgrade head` records the applied revision and can be rerun. The migration role needs permission to create tables and install the `btree_gist` extension in the target database.

To run the PostgreSQL integration tests, set `RISK_PILOT_TEST_DATABASE_URL` to a connection whose role can create databases. The tests create and remove their own temporary databases.

```powershell
$env:RISK_PILOT_TEST_DATABASE_URL = $env:RISK_PILOT_DATABASE_URL
uv run --locked pytest
```

### Load the synthetic bond scenario

After applying the migrations, load the fixture into the configured local database.

```powershell
uv run --locked python -m data_engineering.synthetic.load_usd_bonds
```

The loader prints scenario ground truth and row counts as JSON. It accepts an identical existing fixture and rolls back the batch if an existing record conflicts.

The scenario includes three books, two zero-coupon government bonds and four closes. On January 12, 2026, the synthetic USD curve rises from 4.00% to 4.25%. The duration book also buys additional face amount before the simulated shock. Prices use annual discounting of the maturity cash flow with ACT/365F and the same yield at every curve tenor. The ground truth records the book-level effects of carry, repricing opening positions, the intraday trade and fees.

### Methodology and evaluation

The metric catalog contains the calculation and aggregation rules. Official P&L compares two consecutive certified closes and reconciles the current day's carry, market, trading, and fees. VaR and Expected Shortfall net signed DV01 across positions before applying the one-factor normal loss model with assumed daily yield volatility of 5 bp. Risk changes are decomposed by rolling the date, switching positions, then switching the market curve. Stress P&L fully reprices the synthetic zero-coupon holdings under a parallel shift. These are simulation methodologies for the USD bond fixture.

Each completed investigation stores its question, resolved dates, planner, scope, methodology version, risk results, reconciliation, and source identifiers in PostgreSQL. The test suite includes 100 yield-shock cases and PostgreSQL integration checks against the fixture's known P&L drivers. GitHub Actions runs the tests with PostgreSQL and builds the web workspace on pushes and pull requests.

The local firm VaR limit defaults to an illustrative $25,000 and is configurable with `RISK_PILOT_VAR_LIMIT_USD`. P&L anomaly scoring uses up to 30 prior certified closes and requires at least 10. The four-close fixture displays its history as insufficient.
