from sqlalchemy import create_engine, func, select

from app.models import Customer, Inventory, MarketingCampaign, Order, OrderItem, Payment, Product
from app.services.seed import seed_database


def test_seed_creates_related_synthetic_records_and_is_idempotent():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    counts = seed_database(engine, customer_count=20, product_count=12, order_count=60, campaign_count=4)
    assert counts["customers"] == 20
    assert counts["orders"] == counts["payments"] == 60
    assert counts["products"] == counts["inventory"] == 12
    assert 60 <= counts["order_items"] <= 240

    second = seed_database(engine, customer_count=2, product_count=2, order_count=2, campaign_count=1)
    assert second == counts
    with engine.connect() as connection:
        assert connection.scalar(select(Customer.id).limit(1)) is not None
        assert connection.scalar(select(Product.id).limit(1)) is not None
        assert connection.scalar(select(Order.id).limit(1)) is not None
        assert connection.scalar(select(OrderItem.id).limit(1)) is not None
        assert connection.scalar(select(Payment.id).limit(1)) is not None
        assert connection.scalar(select(MarketingCampaign.id).limit(1)) is not None
        assert connection.scalar(select(Inventory.id).limit(1)) is not None
        attributed_conversions = connection.scalar(select(func.sum(MarketingCampaign.conversions)))
        recognized_campaign_orders = connection.scalar(
            select(func.count(Order.id)).where(Order.campaign_id.is_not(None), Order.status.in_(("delivered", "shipped")))
        )
        assert attributed_conversions == recognized_campaign_orders
