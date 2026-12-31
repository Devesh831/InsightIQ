# Power BI integration

No `.pbix` file is included. Power BI Desktop was not available in this development environment, so the following is a connection and report specification that can be implemented in Power BI Desktop.

## Connect to PostgreSQL

1. Start PostgreSQL and seed InsightIQ as described in [database.md](../database.md).
2. In Power BI Desktop, choose **Get data → PostgreSQL database**.
3. Enter the server (`host:port`) and database (`insightiq`), choose Import or DirectQuery, and sign in using a read-only reporting account.
4. Import `customers`, `products`, `orders`, `order_items`, `payments`, `marketing_campaigns`, and `inventory`. Prefer the documented analytics views for monthly revenue and product performance when those views have been installed.
5. Set data types: IDs to whole number, order/campaign dates to date or date/time, money to fixed decimal, and quantity/count fields to whole number.

The Power BI credential should have read access only. Do not use the application or ETL credential in a shared PBIX.

## Data model

Use a single-direction star-like model with `customers`, `products`, `marketing_campaigns`, and a date table as dimensions. `orders` is the order fact/header table; `order_items` is the product-line fact; `payments` is one row per order; `inventory` is one current snapshot per product. Relationships:

| One side | Many side | Direction |
| --- | --- | --- |
| `customers[id]` | `orders[customer_id]` | Dimension to fact |
| `marketing_campaigns[id]` | `orders[campaign_id]` | Dimension to fact |
| `orders[id]` | `order_items[order_id]` | Header to line |
| `products[id]` | `order_items[product_id]` | Dimension to line |
| `orders[id]` | `payments[order_id]` | One-to-one in the seed |
| `products[id]` | `inventory[product_id]` | One-to-one current snapshot |
| `Date[Date]` | `orders[OrderDate]` | Date dimension to order fact |

Add a calculated `OrderDate = DATE(YEAR(orders[ordered_at]), MONTH(orders[ordered_at]), DAY(orders[ordered_at]))` if the connector imported a timestamp. Mark the calendar table as the date table. Avoid bidirectional filters because order lines, payments, and inventory have different grains.

## DAX measures

Import [dax-measures.dax](dax-measures.dax). Measures use recognized net order revenue: delivered/shipped status and paid payment, after order discount. Product category revenue is gross line revenue because order discounts are not allocated to lines. Inventory turnover is explicitly a stock-velocity proxy because historical average inventory is not stored.

## Report pages

- **Executive Overview:** net revenue, paid orders, active customer count, AOV, monthly revenue and MoM growth, category gross line revenue, top products.
- **Customer Analytics:** RFM customer counts and revenue by segment, repeat purchase rate, lifetime value, recency distribution, heuristic churn flags.
- **Product and Inventory Analytics:** product units and gross line revenue, category, current units and inventory value, low-stock rows, stock-velocity proxy.

Label all data as synthetic. Use slicers for date, product category, campaign channel, and RFM segment. Date and category filters should apply to their dimension relationships; the current inventory snapshot has no historical date grain.
