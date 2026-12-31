from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.api.dashboard import health, inventory, overview, products
from app.main import app
from app.models import Base, Customer, Inventory, Order, OrderItem, Payment, Product


def make_session_factory():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    with sessions.begin() as session:
        customer = Customer(first_name="Ava", last_name="Reed", email="ava@example.test", city="Austin", state="TX", acquisition_channel="Email", created_at=datetime(2025, 1, 1, tzinfo=timezone.utc), is_active=True)
        product = Product(sku="T-01", name="Daily Glow", category="Skincare", subcategory="Serum", unit_price=30, unit_cost=10, is_active=True)
        session.add_all([customer, product])
        session.flush()
        order = Order(order_number="T-0001", customer_id=customer.id, ordered_at=datetime(2025, 2, 1, tzinfo=timezone.utc), status="delivered", subtotal=30, discount_amount=0)
        session.add(order)
        session.flush()
        session.add_all([OrderItem(order_id=order.id, product_id=product.id, quantity=1, unit_price=30), Payment(order_id=order.id, amount=30, method="card", status="paid")])
        session.add(Inventory(product_id=product.id, stock_quantity=8, reorder_point=10))
    return sessions


def test_health_and_overview_are_database_backed():
    assert health()["status"] == "ok"
    with make_session_factory()() as session:
        body = overview(session)
        assert body["kpis"] == {"revenue": 30.0, "orders": 1, "customers": 1, "average_order_value": 30.0}
        assert body["top_products"][0]["name"] == "Daily Glow"
        assert products(session)["products"][0]["revenue"] == 30.0
        assert inventory(session)["low_stock_count"] == 1


def test_routes_are_registered_in_openapi():
    paths = app.openapi()["paths"]
    assert "/api/dashboard/overview" in paths
    assert "/api/dashboard/inventory" in paths
    assert "/api/assistant/query" in paths
    assert "/api/assistant/history" in paths
    assert "/api/analytics/customers" in paths
    assert "/api/analytics/forecast" in paths
