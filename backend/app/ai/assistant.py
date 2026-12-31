from __future__ import annotations

import json
import os
import time
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.ai.sql_guard import MAX_ROWS, ValidatedQuery, validate_read_only_sql
from app.models import Customer, Inventory, MarketingCampaign, Order, OrderItem, Payment, Product

SCHEMA_TABLES = (Customer, Product, Order, OrderItem, Payment, MarketingCampaign, Inventory)
METRIC_DEFINITIONS = """Business metric definitions:
- Net revenue: SUM(orders.subtotal - orders.discount_amount) for delivered or shipped orders with a paid payment.
- Average order value: recognized net revenue divided by recognized paid orders.
- Product line revenue: quantity * order_items.unit_price (gross; order discounts are not allocated to lines).
- Customer lifetime value: cumulative recognized net revenue per customer.
- Repeat purchase rate: customers with more than one recognized paid order divided by customers with any recognized paid order.
- Campaign revenue ROAS: paid revenue attributed to campaign / campaign spend; this is revenue ROAS, not profit ROI.
- Low stock: inventory.stock_quantity <= inventory.reorder_point.
"""


def database_schema_prompt() -> str:
    """Describe only assistant-approved tables and non-sensitive columns."""
    lines = ["PostgreSQL schema (only these tables/columns are available):"]
    hidden = {"email", "first_name", "last_name"}
    for model in SCHEMA_TABLES:
        columns = [column.name for column in model.__table__.columns if column.name not in hidden]
        lines.append(f"{model.__tablename__}({', '.join(columns)})")
    lines.extend((
        "Relationships: orders.customer_id -> customers.id; orders.campaign_id -> marketing_campaigns.id;",
        "order_items.order_id -> orders.id; order_items.product_id -> products.id; payments.order_id -> orders.id;",
        "inventory.product_id -> products.id.",
        "Use explicit result columns, never select customer email or names, and return a single SELECT statement.",
    ))
    return "\n".join(lines)


DEMO_TEMPLATES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("total revenue", "revenue overall", "net revenue"), "SELECT COALESCE(SUM(o.subtotal - o.discount_amount), 0) AS total_revenue FROM orders o JOIN payments p ON p.order_id=o.id AND p.status='paid' WHERE o.status IN ('delivered','shipped')"),
    (("top product", "highest revenue product", "best selling product", "products generated the highest"), "SELECT pr.name, pr.category, SUM(oi.quantity) AS units_sold, SUM(oi.quantity*oi.unit_price) AS gross_line_revenue FROM products pr JOIN order_items oi ON oi.product_id=pr.id JOIN orders o ON o.id=oi.order_id AND o.status IN ('delivered','shipped') JOIN payments p ON p.order_id=o.id AND p.status='paid' GROUP BY pr.id,pr.name,pr.category ORDER BY gross_line_revenue DESC LIMIT 5"),
    (("category", "categories", "compare sales across"), "SELECT pr.category, SUM(oi.quantity*oi.unit_price) AS gross_line_revenue, SUM(oi.quantity) AS units_sold FROM products pr JOIN order_items oi ON oi.product_id=pr.id JOIN orders o ON o.id=oi.order_id AND o.status IN ('delivered','shipped') JOIN payments p ON p.order_id=o.id AND p.status='paid' GROUP BY pr.category ORDER BY gross_line_revenue DESC"),
    (("low stock", "running low", "reorder"), "SELECT pr.sku,pr.name,pr.category,i.stock_quantity,i.reorder_point FROM products pr JOIN inventory i ON i.product_id=pr.id WHERE i.stock_quantity<=i.reorder_point ORDER BY i.stock_quantity LIMIT 50"),
    (("monthly revenue", "revenue growth", "month over month", "monthly growth"), "WITH monthly AS (SELECT EXTRACT(YEAR FROM o.ordered_at) AS year,EXTRACT(MONTH FROM o.ordered_at) AS month,SUM(o.subtotal-o.discount_amount) AS revenue FROM orders o JOIN payments p ON p.order_id=o.id AND p.status='paid' WHERE o.status IN ('delivered','shipped') GROUP BY EXTRACT(YEAR FROM o.ordered_at),EXTRACT(MONTH FROM o.ordered_at)) SELECT year,month,revenue,LAG(revenue) OVER (ORDER BY year,month) AS prior_month_revenue FROM monthly ORDER BY year,month"),
    (("repeat purchase", "repeat customers", "retention"), "WITH paid AS (SELECT o.customer_id,COUNT(*) AS order_count FROM orders o JOIN payments p ON p.order_id=o.id AND p.status='paid' WHERE o.status IN ('delivered','shipped') GROUP BY o.customer_id) SELECT COUNT(*) FILTER (WHERE order_count>1) AS repeat_customers,COUNT(*) AS customers_with_paid_orders,COUNT(*) FILTER (WHERE order_count>1)::numeric/NULLIF(COUNT(*),0) AS repeat_purchase_rate FROM paid"),
    (("campaign", "roas", "return on ad", "marketing"), "SELECT c.name,c.channel,c.spend,COUNT(DISTINCT o.id) FILTER (WHERE p.id IS NOT NULL) AS paid_orders,COALESCE(SUM(o.subtotal-o.discount_amount) FILTER (WHERE p.id IS NOT NULL),0) AS attributed_revenue,COALESCE(SUM(o.subtotal-o.discount_amount) FILTER (WHERE p.id IS NOT NULL),0)/NULLIF(c.spend,0) AS revenue_roas FROM marketing_campaigns c LEFT JOIN orders o ON o.campaign_id=c.id AND o.status IN ('delivered','shipped') LEFT JOIN payments p ON p.order_id=o.id AND p.status='paid' GROUP BY c.id,c.name,c.channel,c.spend ORDER BY revenue_roas DESC NULLS LAST LIMIT 10"),
    (("lifetime value", "lifetime spend", "highest value customers"), "SELECT o.customer_id,SUM(o.subtotal-o.discount_amount) AS lifetime_value,COUNT(o.id) AS paid_orders FROM orders o JOIN payments p ON p.order_id=o.id AND p.status='paid' WHERE o.status IN ('delivered','shipped') GROUP BY o.customer_id ORDER BY lifetime_value DESC LIMIT 10"),
)


class LLMUnavailable(RuntimeError):
    pass


async def openai_completion(system_prompt: str, user_prompt: str, max_tokens: int = 900) -> str:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise LLMUnavailable("OpenAI is not configured. Set OPENAI_API_KEY in the backend environment, or select the clearly labeled demo-template mode.")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(22, connect=5)) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={"model": model, "temperature": 0, "max_tokens": max_tokens,
                      "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}]},
            )
            response.raise_for_status()
            payload = response.json()
            return payload["choices"][0]["message"]["content"].strip()
    except LLMUnavailable:
        raise
    except (httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
        raise LLMUnavailable(f"OpenAI request failed: {exc}") from exc


async def generate_sql(question: str) -> str:
    system = "You translate business questions into PostgreSQL SELECT queries. Output only SQL, with no Markdown. Use only the supplied schema; never use DML, DDL, PRAGMA, system tables, wildcard columns, customer names, or emails. Apply the metric definitions exactly."
    prompt = f"{database_schema_prompt()}\n\n{METRIC_DEFINITIONS}\n\nBusiness question: {question}\nSQL:"
    result = await openai_completion(system, prompt, max_tokens=700)
    return result.removeprefix("```sql").removeprefix("```").removesuffix("```").strip()


def demo_sql(question: str) -> str:
    normalized = question.lower()
    for triggers, sql in DEMO_TEMPLATES:
        if any(trigger in normalized for trigger in triggers):
            return sql
    raise ValueError("Demo mode supports total revenue, top products, category sales, low stock, monthly revenue, repeat purchases, campaign ROAS, and customer lifetime value. Try one of those questions.")


def execute_read_only(engine: Engine, query: ValidatedQuery) -> tuple[list[str], list[dict[str, Any]], bool]:
    """Run only validated SQL inside a read-only, bounded database transaction."""
    with Session(engine) as session, session.begin():
        dialect = session.bind.dialect.name
        raw_connection = session.connection()
        progress_dbapi = None
        if dialect == "postgresql":
            session.execute(text("SET TRANSACTION READ ONLY"))
            session.execute(text("SET LOCAL statement_timeout = '5000ms'"))
        elif dialect == "sqlite":
            progress_dbapi = raw_connection.connection.dbapi_connection
            deadline = time.monotonic() + 5.0
            progress_dbapi.set_progress_handler(lambda: 1 if time.monotonic() >= deadline else 0, 10_000)
        try:
            result = session.execute(text(query.sql))
            columns = list(result.keys())
            raw_rows = result.mappings().fetchmany(query.row_limit + 1)
            truncated = len(raw_rows) > query.row_limit
            rows = [{key: _json_value(value) for key, value in row.items()} for row in raw_rows[:query.row_limit]]
            return columns, rows, truncated
        finally:
            if progress_dbapi is not None:
                progress_dbapi.set_progress_handler(None, 0)


def _json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, bytes):
        return "[binary omitted]"
    return value


async def explain_results(question: str, sql: str, rows: list[dict[str, Any]]) -> tuple[str, str]:
    if not rows:
        return "The query ran successfully and returned no matching records.", "data_summary"
    try:
        summary = await openai_completion(
            "Explain only what the query result supports. Do not infer causes, add facts, or claim significance not shown. Be concise.",
            f"Question: {question}\nSQL: {sql}\nActual database result (up to 20 rows): {json.dumps(rows[:20], default=str)}",
            max_tokens=220,
        )
        return summary, "llm_grounded"
    except LLMUnavailable:
        first = rows[0]
        sample = ", ".join(f"{key}: {value}" for key, value in list(first.items())[:4])
        return f"Query returned {len(rows)} row(s). First result: {sample}.", "data_summary"
