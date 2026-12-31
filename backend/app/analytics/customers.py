from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dashboard import NET_ORDER_AMOUNT, PAID_ORDER
from app.models import Customer, Order, Payment

SEGMENTS = ("Champions", "Loyal Customers", "Potential Loyalists", "At Risk", "Hibernating")


def customer_intelligence(session: Session) -> dict[str, object]:
    rows = session.execute(
        select(Customer.id, func.max(Order.ordered_at).label("last_order"),
               func.count(Order.id).label("frequency"), func.sum(NET_ORDER_AMOUNT).label("monetary"),
               func.min(Order.ordered_at).label("first_order"))
        .join(Order, Order.customer_id == Customer.id)
        .join(Payment, Payment.order_id == Order.id)
        .where(*PAID_ORDER)
        .group_by(Customer.id)
    ).all()
    if not rows:
        return {"as_of_date": None, "summary": {"customers_with_orders": 0, "repeat_purchase_rate": 0, "at_risk_customers": 0},
                "segments": [{"segment": name, "customers": 0, "revenue": 0, "average_spend": 0, "average_frequency": 0, "revenue_share": 0} for name in SEGMENTS],
                "customers": []}

    as_of = max(row.last_order.date() for row in rows) + timedelta(days=1)
    latest_order_date = max(row.last_order.date() for row in rows)
    def average_rank(value_by_customer: dict[int, object], reverse: bool = False) -> dict[int, float]:
        ordered = sorted(value_by_customer.values(), reverse=reverse)
        position_by_value: dict[object, list[int]] = {}
        for index, value in enumerate(ordered):
            position_by_value.setdefault(value, []).append(index)
        return {customer_id: sum(position_by_value[value]) / len(position_by_value[value])
                for customer_id, value in value_by_customer.items()}

    ranks = {
        "recency": average_rank({row.id: (as_of - row.last_order.date()).days for row in rows}),
        "frequency": average_rank({row.id: int(row.frequency) for row in rows}, reverse=True),
        "monetary": average_rank({row.id: float(row.monetary or 0) for row in rows}, reverse=True),
    }

    def score(rank: float, population: int) -> int:
        bucket = min(4, (rank * 5) // max(population, 1))
        return 5 - bucket

    records: list[dict[str, object]] = []
    for row in rows:
        recency = (as_of - row.last_order.date()).days
        r_score = score(ranks["recency"][row.id], len(rows))
        f_score = score(ranks["frequency"][row.id], len(rows))
        m_score = score(ranks["monetary"][row.id], len(rows))
        if r_score >= 4 and f_score >= 4:
            segment = "Champions"
        elif r_score <= 2 and f_score >= 2:
            segment = "At Risk"
        elif f_score >= 4:
            segment = "Loyal Customers"
        elif r_score >= 4 and f_score >= 2:
            segment = "Potential Loyalists"
        else:
            segment = "Hibernating"
        records.append({
            "customer_id": row.id, "recency_days": recency, "frequency": int(row.frequency),
            "monetary": float(row.monetary or 0), "r_score": r_score, "f_score": f_score,
            "m_score": m_score, "segment": segment,
            "churn_risk": "high" if recency >= 90 else "moderate" if recency >= 60 else "low",
        })

    total_revenue = sum(float(record["monetary"]) for record in records)
    total_customers = len(records)
    segments = []
    for name in SEGMENTS:
        members = [record for record in records if record["segment"] == name]
        segment_revenue = sum(float(record["monetary"]) for record in members)
        segments.append({
            "segment": name, "customers": len(members), "revenue": segment_revenue,
            "average_spend": segment_revenue / len(members) if members else 0,
            "average_frequency": sum(int(record["frequency"]) for record in members) / len(members) if members else 0,
            "revenue_share": segment_revenue / total_revenue if total_revenue else 0,
        })
    first_order_count = sum(1 for row in rows if row.first_order.date().year == latest_order_date.year and row.first_order.date().month == latest_order_date.month)
    repeat_count = sum(1 for record in records if int(record["frequency"]) > 1)
    at_risk = sum(1 for record in records if record["churn_risk"] == "high")
    return {
        "as_of_date": as_of.isoformat(),
        "summary": {"customers_with_orders": total_customers,
                    "repeat_purchase_rate": repeat_count / total_customers if total_customers else 0,
                    "repeat_customers": repeat_count, "new_customers": first_order_count,
                    "at_risk_customers": at_risk, "customer_revenue": total_revenue},
        "segments": segments,
        "customers": sorted(records, key=lambda record: (float(record["monetary"]), -int(record["recency_days"])), reverse=True)[:100],
    }
