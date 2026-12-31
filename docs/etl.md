# ETL pipeline

Run from the `backend` directory with the project virtual environment active:

```powershell
python -m app.etl .\data\incoming
```

Drop CSV files named after target tables (`customers.csv`, `products.csv`, `marketing_campaigns.csv`, `orders.csv`, `order_items.csv`, `payments.csv`, `inventory.csv`). Columns are case-normalized and unknown columns are ignored. Required headers are checked before loading. Rows are type-coerced, whitespace-trimmed, checked for required values, simple business rules, duplicate keys, and foreign-key references. Invalid rows are excluded and counted with reason categories; clean rows are inserted with conflict handling. Each commerce table has a database-defaulted `ingested_at` timestamp. The pipeline runs in dependency order and is safe to rerun against the same source.

Each execution writes a `pipeline_runs` record with processed, loaded, rejected, status, timestamps, and a JSON summary. Pipeline logs use Python's standard logging module. A CSV can contain a subset of table columns when database defaults or generated primary keys supply the remainder.

## SQL analytics

Reusable SQL is in `sql/analytics`; PostgreSQL analytical views are in `sql/views`. Definitions and grain are listed in [metrics.md](metrics.md). Product-level line revenue is gross because discounts are recorded at order level and are not allocated to lines.
