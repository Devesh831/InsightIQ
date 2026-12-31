# Database schema

InsightIQ uses PostgreSQL through SQLAlchemy 2.x. Each commerce table has a server-generated `ingested_at` timestamp so ETL-loaded rows retain their ingestion time. The seed generator creates synthetic records only; generated emails use the reserved `example.test` domain. Default seed scale: 1,000 customers, 100 products, 5,000 orders, roughly 12,000 order lines, one payment per order, 36 campaigns, and one inventory row per product. The exact line count depends on the fixed random seed.

## Relationships

```mermaid
erDiagram
  CUSTOMERS ||--o{ ORDERS : places
  MARKETING_CAMPAIGNS o|--o{ ORDERS : attributes
  ORDERS ||--|{ ORDER_ITEMS : contains
  PRODUCTS ||--o{ ORDER_ITEMS : sold_as
  ORDERS ||--o| PAYMENTS : paid_by
  PRODUCTS ||--o| INVENTORY : stocked_as
```

## Tables

| Table | Grain and key fields | Constraints and indexes |
| --- | --- | --- |
| `customers` | One customer; generated identity, location, acquisition channel, signup timestamp, active flag | Unique email; signup-date index |
| `products` | One SKU; name, category, subcategory, unit price and cost, active flag | Unique SKU; nonnegative price/cost; category index |
| `marketing_campaigns` | One campaign; channel, date range, spend, impressions, clicks, conversions | Nonnegative spend/impressions; clicks cannot exceed impressions; date index |
| `orders` | One customer order; optional attributed campaign, timestamp, status, subtotal and discount | Customer FK; campaign FK; unique order number; status/amount checks; customer/date and timestamp indexes |
| `order_items` | One product line per order; quantity and sold unit price | Order/product FKs; unique `(order_id, product_id)`; positive quantity; product index |
| `payments` | One payment record per order; amount, method, status, optional paid timestamp | Unique order FK; nonnegative amount; status check; order index |
| `inventory` | One current stock snapshot per product; stock, reorder point, restock/update timestamps | Unique product FK; nonnegative stock and reorder point |
| `pipeline_runs` | One ETL execution; record counts, status, quality summary, timestamps | Started-at index |
| `query_logs` | One assistant request; question, SQL, mode, status, row count, timestamp | Started-at index; query results are not stored |

Order revenue in the seed records is represented by `orders.subtotal - orders.discount_amount`. For recognized sales, analytical queries should include `delivered` and `shipped` orders with successful (`paid`) payments, and exclude cancelled/returned orders. `order_items.unit_price * quantity` gives the undiscounted product-line amount.

## Initialize and seed

1. Start PostgreSQL and create a database/user matching `.env.example` (or change `DATABASE_URL`).
2. Copy `.env.example` to `.env` at the repository root and set the connection string.
3. From `backend`, install `requirements.txt`, then run `python -m app.services.seed`.
4. Use `python -m app.services.seed --reset` only when you want the generated database rebuilt.

The seed command is deterministic (`seed=42`) and idempotent by default: if customer rows exist, it reports current table counts and leaves existing data unchanged.
