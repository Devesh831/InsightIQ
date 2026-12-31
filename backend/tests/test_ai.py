from datetime import datetime, timezone

import pytest
import sqlglot
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.ai.assistant import database_schema_prompt, demo_sql
from app.ai.service import answer_demo_question, answer_question
from app.ai.sql_guard import MAX_ROWS, SQLValidationError, validate_read_only_sql
from app.models import Base, Customer, Order, Payment


@pytest.mark.parametrize("sql", [
    "DROP TABLE customers",
    "DELETE FROM orders",
    "UPDATE customers SET city='x'",
    "SELECT email FROM customers",
    "SELECT * FROM customers",
    "SELECT id FROM sqlite_master",
    "SELECT pg_sleep(20)",
    "SELECT nextval('orders_id_seq')",
    "SELECT set_config('statement_timeout', '0', false)",
    "SELECT id FROM customers; SELECT id FROM orders",
])
def test_sql_guard_rejects_unsafe_or_private_queries(sql):
    with pytest.raises(SQLValidationError):
        validate_read_only_sql(sql)


def test_sql_guard_allows_select_cte_and_clamps_rows():
    validated = validate_read_only_sql("WITH paid AS (SELECT customer_id FROM orders) SELECT customer_id FROM paid LIMIT 5000")
    assert "LIMIT 200" in validated.sql
    assert validated.row_limit == MAX_ROWS
    assert "LIMIT 200" in validate_read_only_sql("SELECT COUNT(*) FROM orders").sql


def test_documented_analytics_sql_parses_as_postgresql():
    root = __import__("pathlib").Path(__file__).resolve().parents[2]
    files = [*root.glob("sql/analytics/*.sql"), *root.glob("sql/views/*.sql")]
    assert len(files) >= 10
    for path in files:
        assert sqlglot.parse(path.read_text(encoding="utf-8"), read="postgres"), path.name


def test_schema_prompt_does_not_expose_customer_pii():
    schema = database_schema_prompt()
    assert "customers(id, city, state" in schema
    assert "customers(id, first_name" not in schema
    assert "products(id, sku, name" in schema


def test_chart_hint_builds_month_axis_from_year_and_month_columns():
    from app.ai.service import _chart_hint
    rows = [{"year": 2025, "month": 1, "revenue": 250.0}]
    assert _chart_hint(["year", "month", "revenue"], rows) == {"type": "line", "x": "_month", "y": "revenue"}
    assert rows[0]["_month"] == "2025-01"


def test_demo_assistant_queries_actual_database_and_logs_mode():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session, session.begin():
        customer = Customer(first_name="Ava", last_name="Reed", email="ava@example.test", city="Austin", state="TX", acquisition_channel="Email", created_at=datetime(2025, 1, 1, tzinfo=timezone.utc), is_active=True)
        session.add(customer)
        session.flush()
        order = Order(order_number="A-1", customer_id=customer.id, ordered_at=datetime(2025, 2, 1, tzinfo=timezone.utc), status="delivered", subtotal=75, discount_amount=5)
        session.add(order)
        session.flush()
        session.add(Payment(order_id=order.id, amount=70, method="card", status="paid"))

    answer = answer_demo_question(engine, "What was our total revenue?")
    assert answer["mode"] == "demo_template"
    assert answer["execution"]["status"] == "success"
    assert answer["rows"] == [{"total_revenue": 70.0}]
    assert "predefined SQL template" in answer["explanation"]
    assert answer["explanation_source"] == "computed_summary"
    assert "demo_template" in str(answer)


def test_demo_mode_rejects_questions_outside_its_templates():
    with pytest.raises(ValueError, match="Demo mode supports"):
        demo_sql("Tell me something surprising")


def test_llm_workflow_validates_executes_and_explains_actual_results(monkeypatch):
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)

    class Immediate:
        def __init__(self, value): self.value = value
        def __await__(self):
            if False: yield None
            return self.value

    monkeypatch.setattr("app.ai.service.generate_sql", lambda question: Immediate("SELECT COUNT(*) AS customer_count FROM customers"))
    monkeypatch.setattr("app.ai.service.explain_results", lambda question, sql, rows: Immediate(("The database contains zero customers.", "llm_grounded")))
    coroutine = answer_question(engine, "How many customers do we have?")
    with pytest.raises(StopIteration) as finished:
        coroutine.send(None)
    answer = finished.value.value
    assert answer["mode"] == "openai"
    assert answer["validation"]["valid"] is True
    assert answer["rows"] == [{"customer_count": 0}]
    assert answer["explanation_source"] == "llm_grounded"
