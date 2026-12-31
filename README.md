# InsightIQ

**AI-powered business intelligence and natural-language analytics for a simulated D2C beauty and personal-care business.** InsightIQ combines a PostgreSQL data model, Python ETL and analytics services, a FastAPI API, and a React dashboard. All generated business records are synthetic.

## Highlights

- Relational PostgreSQL schema with customers, products, orders, order items, payments, campaigns, inventory, ETL runs, and assistant query logs.
- Deterministic synthetic seed data: 1,000 customers, 100 products, 5,000 orders, about 12,000 order lines, 5,000 payments, 36 campaigns, and 100 inventory snapshots.
- CSV extract/transform/load with type cleanup, business checks, duplicate handling, foreign-key validation, row counts, and stored run summaries.
- SQL analytics for revenue, growth, product and category sales, CLV, retention, campaign ROAS, and low stock.
- FastAPI endpoints with database-backed dashboard payloads.
- Natural-language-to-SQL assistant with schema context, SQLGlot validation, table and sensitive-column restrictions, PostgreSQL read-only transactions, timeout and row caps, visible SQL, query history, and a clearly marked template demo mode.
- RFM customer segments and recency-based churn signals.
- Three-month moving-average demand forecast with actual holdout MAE and RMSE.
- Responsive React, TypeScript, Tailwind, and Recharts dashboard.
- Power BI data model instructions and DAX measure definitions. No PBIX is included.

## Architecture

```mermaid
flowchart LR
  CSV[Incoming CSV files] --> ETL[Python ETL and quality checks]
  ETL --> PG[(PostgreSQL)]
  PG --> API[FastAPI and SQLAlchemy]
  API --> WEB[React and TypeScript dashboard]
  WEB --> ASSIST[AI analytics assistant]
  ASSIST --> LLM[OpenAI API]
  ASSIST --> GUARD[SQLGlot validation and read-only execution]
  GUARD --> PG
  PG --> PBI[Power BI Desktop]
```

## Repository layout

```text
backend/app/api/          FastAPI dashboard, pipeline, and assistant routes
backend/app/ai/           schema prompt, OpenAI calls, SQL guard, assistant service
backend/app/analytics/    RFM and demand forecasting calculations
backend/app/etl/          CSV extraction, transformation, quality, loading, pipeline
backend/app/models/       SQLAlchemy relational tables
backend/app/services/     deterministic synthetic data generator
backend/tests/            pytest coverage for schema, ETL, API, AI safety, analytics
frontend/src/             React dashboard and API client
sql/analytics/            named PostgreSQL business queries
sql/views/                reusable PostgreSQL analytical views
docs/                     data model, metrics, AI security, ETL, Power BI
```

## Setup

### 1. PostgreSQL

Install and start PostgreSQL, then create a database and application role. Example SQL (choose a private password):

```sql
CREATE ROLE insightiq LOGIN PASSWORD 'change-this-password';
CREATE DATABASE insightiq OWNER insightiq;
```

Copy `.env.example` to `.env` at the repository root and set `DATABASE_URL`. The backend reads that file on startup. Use a PostgreSQL version supported by your local Power BI connector.

### 2. Backend

PowerShell from the repository root:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Set-Location backend
python -m app.services.seed
uvicorn app.main:app --reload
```

The seed command creates tables and inserts the deterministic synthetic dataset once. Re-running it reports existing counts without duplicating data. To rebuild the demo tables and data, run `python -m app.services.seed --reset`.

FastAPI's OpenAPI page is at `http://127.0.0.1:8000/docs`.

### 3. Frontend

In another PowerShell window from the repository root:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://127.0.0.1:5173`). The frontend defaults to API `http://127.0.0.1:8000`. If needed, copy `frontend/.env.example` to `frontend/.env` and set `VITE_API_URL`.

### 4. Tests and build

From the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
Set-Location backend
pytest -q
Set-Location ..\frontend
npm run build
```

The database-backed tests use isolated in-memory SQLite databases. A running PostgreSQL service is required for the demo seed command and the full application.

## ETL pipeline

Set `CSV_IMPORT_DIR` in `.env` or use the CLI. CSV file names must match table names, for example `customers.csv` and `order_items.csv`.

```powershell
Set-Location backend
python -m app.etl ..\data\incoming
```

Imports are handled in foreign-key order. Invalid required fields, duplicates, basic business violations, and unknown foreign keys are rejected with summarized reasons. The pipeline records processed/loaded/rejected totals in `pipeline_runs`. See [ETL details](docs/etl.md).

## AI assistant

Set `OPENAI_API_KEY` in the root `.env` to use LLM-generated SQL and grounded explanations. The API key remains on the backend. The assistant only runs validated read-only SQL over the seven commerce tables, limits results to 200 rows, and uses a five-second PostgreSQL statement timeout. Email and customer name fields are blocked.

Without a key, choose **Use predefined demo templates** in the UI. That mode supports a limited list of business questions, queries the actual database, and labels the SQL and explanation as template-based rather than LLM-generated. Read the full [security and workflow notes](docs/natural-language-sql.md).

## API routes

- `GET /api/health`
- `GET /api/dashboard/overview`
- `GET /api/dashboard/sales`
- `GET /api/dashboard/products`
- `GET /api/dashboard/inventory`
- `GET /api/dashboard/marketing`
- `GET /api/pipeline/runs`
- `POST /api/pipeline/run`
- `POST /api/assistant/query`
- `GET /api/assistant/history`
- `GET /api/analytics/customers`
- `GET /api/analytics/forecast`

## Power BI

See [Power BI setup and semantic model](docs/powerbi/README.md) and [DAX measures](docs/powerbi/dax-measures.dax). Power BI Desktop was not available in the development environment; the report pages and measures are documented, but no `.pbix` file is claimed.

## Metric and model notes

- Net revenue includes delivered/shipped orders with a paid payment, after order-level discount.
- Product line revenue is gross because order-level discounts are not allocated to products.
- Campaign ROAS uses attributed paid revenue divided by spend; it is not profit ROI.
- Customer churn flags are 60/90-day recency heuristics, not trained probabilities.
- Forecasting uses a three-month moving-average baseline and reports walk-forward holdout MAE/RMSE. No unmeasured accuracy is claimed.
- Dataset generation covers 2023 through 2025; an as-of reference for customer recency derives from the latest recognized order.

See [metric definitions](docs/metrics.md), [customer analytics methodology](docs/customer-analytics.md), and [database schema](docs/database.md).

## Screenshots

Add screenshots after launching the dashboard against a seeded PostgreSQL database.

## Future enhancements

- Add Alembic migrations and a least-privilege PostgreSQL role provisioning script.
- Add scheduled Prefect orchestration where a deployment requires managed schedules and retries.
- Add campaign and customer cohort analysis, forecasting model comparisons, and user authentication.
- Build and validate the documented Power BI reports in Power BI Desktop.
