from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, extract, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_session
from app.etl.pipeline import run_pipeline
from app.models import (
    Customer, Inventory, MarketingCampaign, Order, OrderItem, Payment, PipelineRun, Product,
)

router = APIRouter(prefix="/api", tags=["analytics"])
PAID_ORDER = (Order.status.in_(("delivered", "shipped")), Payment.status == "paid")
NET_ORDER_AMOUNT = Order.subtotal - Order.discount_amount


def _as_float(value: object) -> float:
    return float(value or 0)


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "InsightIQ API"}


@router.get("/dashboard/overview")
def overview(session: Session = Depends(get_session)) -> dict[str, object]:
    revenue, order_count = session.execute(
        select(func.coalesce(func.sum(NET_ORDER_AMOUNT), 0), func.count(Order.id))
        .join(Payment, Payment.order_id == Order.id).where(*PAID_ORDER)
    ).one()
    customer_count = session.scalar(select(func.count(Customer.id))) or 0

    month_rows = session.execute(
        select(
            extract("year", Order.ordered_at).label("year"),
            extract("month", Order.ordered_at).label("month"),
            func.sum(NET_ORDER_AMOUNT).label("revenue"),
        ).join(Payment, Payment.order_id == Order.id).where(*PAID_ORDER)
        .group_by(extract("year", Order.ordered_at), extract("month", Order.ordered_at))
        .order_by(extract("year", Order.ordered_at), extract("month", Order.ordered_at))
    ).all()
    monthly = [{"month": f"{int(row.year):04d}-{int(row.month):02d}", "revenue": _as_float(row.revenue)} for row in month_rows]
    for index, item in enumerate(monthly):
        previous = monthly[index - 1]["revenue"] if index else None
        item["growth"] = None if not previous else (item["revenue"] - previous) / previous

    categories = session.execute(
        select(Product.category, func.sum(OrderItem.quantity * OrderItem.unit_price).label("revenue"))
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Payment, Payment.order_id == Order.id)
        .where(*PAID_ORDER).group_by(Product.category).order_by(func.sum(OrderItem.quantity * OrderItem.unit_price).desc())
    ).all()
    top_products = session.execute(
        select(Product.id, Product.name, Product.category,
               func.sum(OrderItem.quantity).label("units_sold"),
               func.sum(OrderItem.quantity * OrderItem.unit_price).label("revenue"))
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Payment, Payment.order_id == Order.id)
        .where(*PAID_ORDER)
        .group_by(Product.id, Product.name, Product.category)
        .order_by(func.sum(OrderItem.quantity * OrderItem.unit_price).desc()).limit(10)
    ).all()
    return {
        "kpis": {
            "revenue": _as_float(revenue), "orders": int(order_count),
            "customers": int(customer_count),
            "average_order_value": _as_float(revenue) / order_count if order_count else 0,
        },
        "monthly_revenue": monthly,
        "category_revenue": [{"category": row.category, "revenue": _as_float(row.revenue)} for row in categories],
        "top_products": [{"id": row.id, "name": row.name, "category": row.category,
                          "units_sold": int(row.units_sold), "revenue": _as_float(row.revenue)} for row in top_products],
        "synthetic_data": True,
    }


@router.get("/dashboard/sales")
def sales(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category: str | None = Query(default=None),
    session: Session = Depends(get_session),
) -> dict[str, object]:
    filters = [*PAID_ORDER]
    if start_date:
        filters.append(func.date(Order.ordered_at) >= start_date.isoformat())
    if end_date:
        filters.append(func.date(Order.ordered_at) <= end_date.isoformat())
    if category:
        summary = session.execute(
            select(func.coalesce(func.sum(OrderItem.quantity * OrderItem.unit_price), 0),
                   func.count(func.distinct(Order.id)))
            .join(OrderItem, OrderItem.order_id == Order.id).join(Product, Product.id == OrderItem.product_id)
            .join(Payment, Payment.order_id == Order.id).where(*filters, Product.category == category)
        ).one()
        monthly_stmt = (
            select(extract("year", Order.ordered_at).label("year"), extract("month", Order.ordered_at).label("month"),
                   func.sum(OrderItem.quantity * OrderItem.unit_price).label("revenue"),
                   func.count(func.distinct(Order.id)).label("orders"))
            .join(OrderItem, OrderItem.order_id == Order.id).join(Product, Product.id == OrderItem.product_id)
            .join(Payment, Payment.order_id == Order.id).where(*filters, Product.category == category)
            .group_by(extract("year", Order.ordered_at), extract("month", Order.ordered_at))
        )
    else:
        summary = session.execute(
            select(func.coalesce(func.sum(NET_ORDER_AMOUNT), 0), func.count(func.distinct(Order.id)))
            .join(Payment, Payment.order_id == Order.id).where(*filters)
        ).one()
        monthly_stmt = (
            select(extract("year", Order.ordered_at).label("year"), extract("month", Order.ordered_at).label("month"),
                   func.sum(NET_ORDER_AMOUNT).label("revenue"), func.count(func.distinct(Order.id)).label("orders"))
            .join(Payment, Payment.order_id == Order.id).where(*filters)
            .group_by(extract("year", Order.ordered_at), extract("month", Order.ordered_at))
        )
    month_rows = session.execute(monthly_stmt.order_by(extract("year", Order.ordered_at), extract("month", Order.ordered_at))).all()
    category_stmt = (
        select(Product.category, func.sum(OrderItem.quantity).label("units"),
               func.sum(OrderItem.quantity * OrderItem.unit_price).label("revenue"),
               func.count(func.distinct(Order.id)).label("orders"))
        .join(OrderItem, OrderItem.product_id == Product.id).join(Order, Order.id == OrderItem.order_id)
        .join(Payment, Payment.order_id == Order.id).where(*filters)
    )
    if category:
        category_stmt = category_stmt.where(Product.category == category)
    category_rows = session.execute(category_stmt.group_by(Product.category).order_by(Product.category)).all()
    return {
        "summary": {"revenue": _as_float(summary[0]), "orders": int(summary[1]),
                    "average_order_value": _as_float(summary[0]) / int(summary[1]) if summary[1] else 0},
        "revenue_basis": "gross_product_line_revenue" if category else "net_order_revenue",
        "monthly_revenue": [{"month": f"{int(row.year):04d}-{int(row.month):02d}", "revenue": _as_float(row.revenue), "orders": int(row.orders)} for row in month_rows],
        "categories": [{"category": row.category, "units": int(row.units or 0),
                        "revenue": _as_float(row.revenue), "orders": int(row.orders)} for row in category_rows],
    }


@router.get("/dashboard/products")
def products(session: Session = Depends(get_session)) -> dict[str, object]:
    rows = session.execute(
        select(Product.id, Product.sku, Product.name, Product.category, Product.unit_price,
               func.coalesce(func.sum(case((Payment.id.is_not(None), OrderItem.quantity), else_=0)), 0).label("units_sold"),
               func.coalesce(func.sum(case((Payment.id.is_not(None), OrderItem.quantity * OrderItem.unit_price), else_=0)), 0).label("gross_revenue"))
        .outerjoin(OrderItem, OrderItem.product_id == Product.id)
        .outerjoin(Order, Order.id == OrderItem.order_id)
        .outerjoin(Payment, (Payment.order_id == Order.id) & (Payment.status == "paid") & (Order.status.in_(("delivered", "shipped"))))
        .group_by(Product.id, Product.sku, Product.name, Product.category, Product.unit_price)
        .order_by(func.sum(case((Payment.id.is_not(None), OrderItem.quantity * OrderItem.unit_price), else_=0)).desc())
    ).all()
    return {"products": [{"id": row.id, "sku": row.sku, "name": row.name, "category": row.category,
                          "unit_price": _as_float(row.unit_price), "units_sold": int(row.units_sold),
                          "revenue": _as_float(row.gross_revenue)} for row in rows]}


@router.get("/dashboard/inventory")
def inventory(session: Session = Depends(get_session)) -> dict[str, object]:
    rows = session.execute(
        select(Product.id, Product.name, Product.category, Product.unit_cost,
               Inventory.stock_quantity, Inventory.reorder_point)
        .join(Inventory, Inventory.product_id == Product.id).order_by(Inventory.stock_quantity)
    ).all()
    total_units = sum(row.stock_quantity for row in rows)
    stock_value = sum(Decimal(row.unit_cost) * row.stock_quantity for row in rows)
    low_stock = [{"product_id": row.id, "name": row.name, "category": row.category,
                  "stock_quantity": row.stock_quantity, "reorder_point": row.reorder_point}
                 for row in rows if row.stock_quantity <= row.reorder_point]
    return {"current_units": total_units, "inventory_value": _as_float(stock_value),
            "low_stock_count": len(low_stock), "low_stock": low_stock}


@router.get("/dashboard/marketing")
def marketing(channel: str | None = Query(default=None), session: Session = Depends(get_session)) -> dict[str, object]:
    filters = [MarketingCampaign.channel == channel] if channel else []
    rows = session.execute(
        select(MarketingCampaign.id, MarketingCampaign.name, MarketingCampaign.channel,
               MarketingCampaign.spend, MarketingCampaign.impressions, MarketingCampaign.clicks,
               MarketingCampaign.conversions,
               func.count(func.distinct(Order.id)).filter(Payment.id.is_not(None)).label("paid_orders"),
               func.coalesce(func.sum(NET_ORDER_AMOUNT).filter(Payment.id.is_not(None)), 0).label("revenue"))
        .outerjoin(Order, Order.campaign_id == MarketingCampaign.id)
        .outerjoin(Payment, (Payment.order_id == Order.id) & (Payment.status == "paid") & (Order.status.in_(("delivered", "shipped"))))
        .where(*filters)
        .group_by(MarketingCampaign.id, MarketingCampaign.name, MarketingCampaign.channel, MarketingCampaign.spend,
                  MarketingCampaign.impressions, MarketingCampaign.clicks, MarketingCampaign.conversions)
        .order_by(MarketingCampaign.start_date)
    ).all()
    return {"campaigns": [{"id": row.id, "name": row.name, "channel": row.channel,
                           "spend": _as_float(row.spend), "impressions": int(row.impressions),
                           "clicks": int(row.clicks), "conversions": int(row.conversions),
                           "paid_orders": int(row.paid_orders),
                           "revenue": _as_float(row.revenue),
                           "roas": _as_float(row.revenue) / float(row.spend) if row.spend else None} for row in rows]}


@router.get("/pipeline/runs")
def pipeline_runs(limit: int = Query(default=20, ge=1, le=100), session: Session = Depends(get_session)) -> dict[str, object]:
    rows = session.scalars(select(PipelineRun).order_by(PipelineRun.started_at.desc()).limit(limit)).all()
    return {"runs": [{"id": row.id, "pipeline_name": row.pipeline_name, "status": row.status,
                      "records_processed": row.records_processed, "records_loaded": row.records_loaded,
                      "records_failed": row.records_failed, "quality_status": row.quality_status,
                      "started_at": row.started_at.isoformat(),
                      "finished_at": row.finished_at.isoformat() if row.finished_at else None,
                      "summary": row.summary} for row in rows]}


@router.post("/pipeline/run")
def trigger_pipeline() -> dict[str, object]:
    """Process CSVs from the server-configured import folder."""
    from os import getenv

    source_dir = getenv("CSV_IMPORT_DIR", "./data/incoming")
    try:
        return run_pipeline(source_dir)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
