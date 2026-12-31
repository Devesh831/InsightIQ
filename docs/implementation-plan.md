# Implementation plan

1. Project architecture, PostgreSQL schema, and deterministic synthetic data generation.
2. ETL, data quality monitoring, and analytical SQL.
3. FastAPI backend and API tests.
4. React/TypeScript dashboards.
5. Safe natural-language-to-SQL assistant.
6. RFM segmentation, churn analysis, and demand forecasting.
7. Power BI/DAX materials, final integration, and documentation.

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
