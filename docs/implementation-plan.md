# Implementation plan

1. [x] Project architecture, PostgreSQL schema, and deterministic synthetic data generation.
2. [x] ETL, data quality monitoring, and analytical SQL.
3. [x] FastAPI backend and API tests.
4. [x] React/TypeScript dashboards.
5. [x] Safe natural-language-to-SQL assistant.
6. [x] RFM segmentation, churn analysis, and demand forecasting.
7. [x] Power BI/DAX materials, final integration, and documentation. Power BI Desktop was unavailable, so report files are documented and no PBIX is included.

## Initial structure

```text
backend/
  app/
    api/                 FastAPI routes
    core/                Settings and shared infrastructure
    db/                  SQLAlchemy engine/session and initialization
    models/              Relational schema
    services/            Seed, ETL, AI, and analytics services
  tests/
frontend/                React + TypeScript + Tailwind + Recharts
sql/                     Analytical views and example queries
docs/powerbi/             Power BI model, DAX, and connection guide
```
