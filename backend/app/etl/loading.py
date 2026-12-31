from __future__ import annotations

import math
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.etl.data_quality import QualityReport


def _native(value: Any) -> Any:
    if value is None or value is pd.NaT:
        return None
    if not isinstance(value, (list, tuple, dict)) and pd.isna(value):
        return None
    if isinstance(value, (float, np.floating)) and math.isnan(float(value)):
        return None
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if isinstance(value, (datetime, date, Decimal, str, int, float, bool)):
        return value
    return value


def load_frame(session: Session, model: type, frame: pd.DataFrame) -> int:
    """Insert rows without duplicating existing primary or unique keys."""
    if frame.empty:
        return 0
    rows = [{key: native for key, value in row.items() if (native := _native(value)) is not None}
            for row in frame.to_dict(orient="records")]
    dialect = session.bind.dialect.name
    table = model.__table__
    inserted = 0
    # Keep generated SQL below PostgreSQL's bind-parameter limit for wide tables.
    for offset in range(0, len(rows), 500):
        batch = rows[offset:offset + 500]
        if dialect == "postgresql":
            statement = pg_insert(table).values(batch).on_conflict_do_nothing()
        elif dialect == "sqlite":
            statement = sqlite_insert(table).values(batch).on_conflict_do_nothing()
        else:
            statement = insert(table).values(batch)
        result = session.execute(statement)
        inserted += max(0, int(result.rowcount or 0))
    return inserted


def validate_foreign_keys(session: Session, model: type, frame: pd.DataFrame, report: QualityReport) -> pd.DataFrame:
    """Reject rows whose non-null foreign-key values do not exist in loaded tables."""
    valid = pd.Series(True, index=frame.index)
    for column in model.__table__.columns:
        if column.name not in frame.columns or not column.foreign_keys:
            continue
        foreign_key = next(iter(column.foreign_keys))
        target_column = foreign_key.column
        values = frame[column.name].dropna().unique().tolist()
        if not values:
            continue
        existing: set[object] = set()
        for offset in range(0, len(values), 1_000):
            existing.update(session.execute(
                select(target_column).where(target_column.in_(values[offset:offset + 1_000]))
            ).scalars().all())
        missing = frame[column.name].notna() & ~frame[column.name].isin(existing)
        for row_id in frame.index[missing]:
            report.reject(f"unknown_{column.name}", row_id)
        valid &= ~missing
    cleaned = frame.loc[valid].copy()
    report.rows_accepted = len(cleaned)
    return cleaned
