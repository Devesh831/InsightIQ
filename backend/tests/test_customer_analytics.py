from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.analytics.customers import customer_intelligence
from app.analytics.forecast import demand_forecast
from app.models import Base, Customer, Order, OrderItem, Payment, Product


def add_order(session, customer_id, product_id, order_no, when, amount, quantity=1):
    order = Order(order_number=order_no, customer_id=customer_id,
                  ordered_at=datetime.fromisoformat(when).replace(tzinfo=timezone.utc),
                  status="delivered", subtotal=amount, discount_amount=0)
    session.add(order)
    session.flush()
    session.add_all([Payment(order_id=order.id, amount=amount, method="card", status="paid"),
                     OrderItem(order_id=order.id, product_id=product_id, quantity=quantity, unit_price=amount / quantity)])


def test_rfm_segments_and_repeat_metrics_use_paid_orders():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        customers = [Customer(first_name="Test", last_name=str(i), email=f"c{i}@example.test", city="Austin", state="TX", acquisition_channel="Email", created_at=datetime(2024, 1, 1, tzinfo=timezone.utc), is_active=True) for i in range(3)]
        product = Product(sku="RFM-1", name="Serum", category="Skincare", subcategory="Serum", unit_price=25, unit_cost=8, is_active=True)
        session.add_all([*customers, product])
        session.flush()
        for i, month in enumerate(("2025-01-01", "2025-03-01", "2025-06-01", "2025-10-01")):
            add_order(session, customers[0].id, product.id, f"C1-{i}", month, 30)
        for i, month in enumerate(("2025-01-02", "2025-02-02", "2025-03-02")):
            add_order(session, customers[1].id, product.id, f"C2-{i}", month, 20)
        add_order(session, customers[2].id, product.id, "C3-1", "2025-09-01", 45)

    with Session(engine) as session:
        result = customer_intelligence(session)
    assert result["summary"]["customers_with_orders"] == 3
    assert result["summary"]["repeat_customers"] == 2
    assert result["summary"]["repeat_purchase_rate"] == 2 / 3
    segments = {row["segment"]: row["customers"] for row in result["segments"]}
    assert sum(segments.values()) == 3
    assert segments["Champions"] == 1
    assert segments["At Risk"] == 1
    assert any(row["churn_risk"] == "high" for row in result["customers"])


def test_forecast_reports_actual_holdout_errors_and_future_months():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        customer = Customer(first_name="Test", last_name="User", email="f@example.test", city="Austin", state="TX", acquisition_channel="Email", created_at=datetime(2024, 1, 1, tzinfo=timezone.utc), is_active=True)
        product = Product(sku="FC-1", name="Daily Cream", category="Skincare", subcategory="Moisturizer", unit_price=20, unit_cost=7, is_active=True)
        session.add_all([customer, product])
        session.flush()
        for index in range(12):
            month = index + 1
            when = f"2025-{month:02d}-15"
            add_order(session, customer.id, product.id, f"F-{index}", when, 20 * (index + 1), index + 1)

    with Session(engine) as session:
        result = demand_forecast(session, product_id=1)
    assert len(result["historical"]) == 12
    assert len(result["forecast"]) == 3
    assert result["evaluation"]["holdout_months"] == 3
    assert result["evaluation"]["mae"] >= 0
    assert result["evaluation"]["rmse"] >= result["evaluation"]["mae"]
    assert result["forecast"][0]["kind"] == "forecast"
