"""Repeatable, deterministic synthetic data generator for local demos."""
from __future__ import annotations

import argparse
import random
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.session import engine as default_engine
from app.models import Base, Customer, Inventory, MarketingCampaign, Order, OrderItem, Payment, Product

START_DATE = date(2023, 1, 1)
END_DATE = date(2025, 12, 31)
CHANNELS = ("Paid Search", "Paid Social", "Email", "Influencer", "Organic", "Affiliate")
CATEGORIES = {
    "Skincare": ("Cleanser", "Moisturizer", "Serum", "Sunscreen", "Mask"),
    "Haircare": ("Shampoo", "Conditioner", "Treatment", "Styling"),
    "Makeup": ("Foundation", "Mascara", "Lip", "Cheek"),
    "Wellness": ("Supplement", "Body Care", "Aromatherapy"),
}
FIRST_NAMES = ("Ava", "Mia", "Sophia", "Isabella", "Amelia", "Harper", "Evelyn", "Luna", "Ella", "Aria", "Noah", "Liam", "Oliver", "Elijah", "Mateo", "Leo")
LAST_NAMES = ("Parker", "Morgan", "Reed", "Brooks", "Bennett", "Foster", "Hayes", "Ward", "Price", "Carter", "Rivera", "Collins", "Bailey", "Cooper", "Kelly", "Gray")
CITIES = (("New York", "NY"), ("Los Angeles", "CA"), ("Austin", "TX"), ("Seattle", "WA"), ("Chicago", "IL"), ("Miami", "FL"), ("Denver", "CO"), ("Boston", "MA"))
PAYMENT_METHODS = ("card", "paypal", "apple_pay", "klarna")


def _money(value: float) -> Decimal:
    return Decimal(f"{value:.2f}")


def _random_datetime(rng: random.Random, start: date = START_DATE, end: date = END_DATE) -> datetime:
    days = (end - start).days
    day = start + timedelta(days=rng.randint(0, days))
    return datetime.combine(day, time(rng.randrange(8, 23), rng.randrange(60)), tzinfo=timezone.utc)


def _count(session: Session, model: type) -> int:
    return int(session.scalar(select(func.count()).select_from(model)) or 0)


def create_schema(target_engine: Engine = default_engine) -> None:
    """Create all tables in the configured PostgreSQL database."""
    Base.metadata.create_all(target_engine)


def seed_database(
    target_engine: Engine = default_engine,
    *,
    customer_count: int = 1_000,
    product_count: int = 100,
    order_count: int = 5_000,
    campaign_count: int = 36,
    seed: int = 42,
    reset: bool = False,
) -> dict[str, int]:
    """Insert synthetic records once; set reset=True to rebuild the demo data."""
    rng = random.Random(seed)
    if reset:
        Base.metadata.drop_all(target_engine)
    create_schema(target_engine)
    with Session(target_engine) as session, session.begin():
        if _count(session, Customer):
            models = (Customer, Product, Order, OrderItem, Payment, MarketingCampaign, Inventory)
            return {model.__tablename__: _count(session, model) for model in models}

        customers = []
        for index in range(customer_count):
            city, state = rng.choice(CITIES)
            joined = _random_datetime(rng, date(2022, 1, 1), END_DATE)
            customers.append(Customer(
                first_name=rng.choice(FIRST_NAMES), last_name=rng.choice(LAST_NAMES),
                email=f"customer{index + 1:05d}@example.test", city=city, state=state,
                acquisition_channel=rng.choice(CHANNELS), created_at=joined,
                is_active=rng.random() > 0.06,
            ))
        session.add_all(customers)
        session.flush()

        products = []
        for index in range(product_count):
            category = tuple(CATEGORIES)[index % len(CATEGORIES)]
            subcategory = rng.choice(CATEGORIES[category])
            price = rng.uniform(8, 95)
            products.append(Product(
                sku=f"IQ-{index + 1:04d}", name=f"{subcategory} {('Glow', 'Balance', 'Restore', 'Daily', 'Botanical')[index % 5]} {index + 1}",
                category=category, subcategory=subcategory, unit_price=_money(price),
                unit_cost=_money(price * rng.uniform(0.22, 0.48)), is_active=rng.random() > 0.04,
            ))
        session.add_all(products)
        session.flush()

        campaigns = []
        for index in range(campaign_count):
            start = date(2023 + index // 12, index % 12 + 1, 1)
            end = min(start + timedelta(days=27), END_DATE)
            impressions = rng.randint(20_000, 1_500_000)
            clicks = rng.randint(max(1, impressions // 100), max(2, impressions // 15))
            campaigns.append(MarketingCampaign(
                name=f"{rng.choice(('Glow', 'Fresh Start', 'Everyday Ritual', 'Skin Reset', 'Wellness Week'))} {start:%b %Y}",
                channel=rng.choice(CHANNELS[:4]), start_date=start, end_date=end,
                spend=_money(rng.uniform(800, 18_000)), impressions=impressions, clicks=clicks,
                conversions=max(0, round(clicks * rng.uniform(0.015, 0.09))),
            ))
        session.add_all(campaigns)
        session.flush()
        campaign_by_month = {(campaign.start_date.year, campaign.start_date.month): campaign for campaign in campaigns}

        orders: list[Order] = []
        items: list[OrderItem] = []
        payments: list[Payment] = []
        for index in range(order_count):
            ordered_at = _random_datetime(rng)
            customer = rng.choice(customers)
            chosen_products = rng.sample(products, k=rng.choices((1, 2, 3, 4), (12, 48, 30, 10))[0])
            order_lines = [(product, rng.choices((1, 2, 3), (78, 19, 3))[0]) for product in chosen_products]
            subtotal = sum((Decimal(product.unit_price) * quantity for product, quantity in order_lines), Decimal("0"))
            discount = _money(float(subtotal) * rng.choice((0, 0, 0, 0.05, 0.10, 0.15)))
            status = rng.choices(("delivered", "shipped", "processing", "cancelled", "returned"), (87, 5, 4, 2, 2))[0]
            campaign = campaign_by_month.get((ordered_at.year, ordered_at.month)) if rng.random() < 0.56 else None
            order = Order(
                order_number=f"IQ-{index + 1:07d}", customer_id=customer.id,
                campaign_id=campaign.id if campaign else None, ordered_at=ordered_at,
                status=status, subtotal=_money(float(subtotal)), discount_amount=discount,
            )
            orders.append(order)
            session.add(order)
            session.flush()
            for product, quantity in order_lines:
                items.append(OrderItem(order_id=order.id, product_id=product.id, quantity=quantity, unit_price=product.unit_price))
            paid_status = "refunded" if status == "returned" else "failed" if status == "cancelled" and rng.random() < 0.7 else "paid"
            payments.append(Payment(
                order_id=order.id, amount=_money(max(0, float(subtotal - discount))),
                method=rng.choice(PAYMENT_METHODS), status=paid_status,
                paid_at=ordered_at + timedelta(minutes=rng.randint(1, 45)) if paid_status in ("paid", "refunded") else None,
            ))
        # In the synthetic dataset, recorded campaign conversions match attributed orders.
        attributed_counts = {campaign.id: 0 for campaign in campaigns}
        for order in orders:
            if order.campaign_id is not None and order.status in ("delivered", "shipped"):
                attributed_counts[order.campaign_id] += 1
        for campaign in campaigns:
            campaign.conversions = attributed_counts[campaign.id]
        session.add_all(items)
        session.add_all(payments)
        session.add_all([
            Inventory(
                product_id=product.id, stock_quantity=rng.randint(0, 900),
                reorder_point=rng.randint(25, 100),
                last_restocked_at=_random_datetime(rng, date(2025, 1, 1), END_DATE),
            ) for product in products
        ])
    return {
        "customers": customer_count, "products": product_count, "orders": order_count,
        "order_items": len(items), "payments": order_count,
        "marketing_campaigns": campaign_count, "inventory": product_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="drop and recreate all demo tables")
    parser.add_argument("--customers", type=int, default=1_000)
    parser.add_argument("--products", type=int, default=100)
    parser.add_argument("--orders", type=int, default=5_000)
    args = parser.parse_args()
    counts = seed_database(customer_count=args.customers, product_count=args.products, order_count=args.orders, reset=args.reset)
    print("Synthetic database ready:")
    for name, count in counts.items():
        print(f"  {name}: {count:,}")


if __name__ == "__main__":
    main()
