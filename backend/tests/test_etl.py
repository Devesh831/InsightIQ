import pandas as pd
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.etl.extraction import extract_csv_files
from app.etl.pipeline import run_pipeline
from app.etl.transformation import transform_frame
from app.models import Customer, Order, PipelineRun


def test_transform_removes_invalid_and_duplicate_rows():
    source = pd.DataFrame([
        {"id": 1, "first_name": " Ava ", "last_name": "Reed", "email": "a@example.test", "city": "Austin", "state": "TX", "acquisition_channel": "Email", "created_at": "2025-01-01T00:00:00Z", "is_active": True},
        {"id": 2, "first_name": "Bad", "last_name": "Row", "email": "a@example.test", "city": "Austin", "state": "TX", "acquisition_channel": "Email", "created_at": "2025-01-01T00:00:00Z", "is_active": True},
        {"id": 3, "first_name": None, "last_name": "Row", "email": "c@example.test", "city": "Austin", "state": "TX", "acquisition_channel": "Email", "created_at": "bad-date", "is_active": True},
    ])
    result = transform_frame(source, Customer, "customers")
    assert len(result.frame) == 1
    assert result.frame.iloc[0]["first_name"] == "Ava"
    assert result.report.rows_rejected == 2
    assert result.report.status == "warning"


def test_transform_rejects_fractional_integer_and_unrecognized_boolean():
    source = pd.DataFrame([{
        "id": 4.5, "first_name": "Bad", "last_name": "Types", "email": "bad@example.test",
        "city": "Austin", "state": "TX", "acquisition_channel": "Email",
        "created_at": "2025-01-01", "is_active": "maybe",
    }])
    result = transform_frame(source, Customer, "customers")
    assert result.frame.empty
    assert result.report.rows_rejected == 1
    assert "invalid_integer_id" in result.report.reasons
    assert "invalid_boolean_is_active" in result.report.reasons


def test_pipeline_loads_csv_idempotently_and_records_run(tmp_path):
    engine = create_engine("sqlite+pysqlite:///:memory:")
    customers = pd.DataFrame([
        {"id": 1, "first_name": "Ava", "last_name": "Reed", "email": "a@example.test", "city": "Austin", "state": "TX", "acquisition_channel": "Email", "created_at": "2025-01-01T00:00:00Z", "is_active": True},
        {"id": 2, "first_name": "Mia", "last_name": "Gray", "email": "m@example.test", "city": "Denver", "state": "CO", "acquisition_channel": "Organic", "created_at": "2025-01-02T00:00:00Z", "is_active": True},
    ])
    customers.to_csv(tmp_path / "customers.csv", index=False)
    pd.DataFrame([
        {"id": 11, "order_number": "IQ-11", "customer_id": 1, "campaign_id": None, "ordered_at": "2025-02-01T00:00:00Z", "status": "delivered", "subtotal": 45.0, "discount_amount": 0.0},
        {"id": 12, "order_number": "IQ-12", "customer_id": 999, "campaign_id": None, "ordered_at": "2025-02-02T00:00:00Z", "status": "delivered", "subtotal": 29.0, "discount_amount": 0.0},
    ]).to_csv(tmp_path / "orders.csv", index=False)
    assert extract_csv_files(tmp_path)["customers"].shape[0] == 2

    first = run_pipeline(tmp_path, engine)
    second = run_pipeline(tmp_path, engine)
    assert first["status"] == "completed_with_warnings"
    assert first["records_loaded"] == 3
    assert first["records_failed"] == 1
    assert second["records_loaded"] == 0
    with Session(engine) as session:
        assert session.scalar(select(Customer).where(Customer.email == "a@example.test")) is not None
        assert session.scalar(select(Customer).where(Customer.email == "a@example.test")).ingested_at is not None
        assert session.scalar(select(func.count()).select_from(Order)) == 1
        assert session.scalar(select(func.count()).select_from(PipelineRun)) == 2
