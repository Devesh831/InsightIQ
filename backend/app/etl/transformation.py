from dataclasses import dataclass
from typing import Callable

import pandas as pd
from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, UniqueConstraint

from app.etl.data_quality import QualityReport


@dataclass
class TransformResult:
    frame: pd.DataFrame
    report: QualityReport


def transform_frame(source: pd.DataFrame, model: type, source_name: str) -> TransformResult:
    """Normalize values, discard duplicate/invalid rows, and report every rejection."""
    table = model.__table__
    frame = source.copy()
    frame.columns = [str(column).strip().lower() for column in frame.columns]
    report = QualityReport(source=source_name, rows_read=len(frame))
    allowed = {column.name for column in table.columns}
    frame = frame[[column for column in frame.columns if column in allowed]]
    invalid = pd.Series(False, index=frame.index)

    required = [
        column.name for column in table.columns
        if not column.nullable and column.default is None and column.server_default is None
        and (not column.primary_key or not column.autoincrement)
    ]
    for column_name in required:
        if column_name not in frame.columns:
            frame[column_name] = pd.NA

    for column in table.columns:
        name = column.name
        if name not in frame.columns:
            continue
        if isinstance(column.type, Integer):
            converted = pd.to_numeric(frame[name], errors="coerce")
            bad = frame[name].notna() & (converted.isna() | ((converted % 1) != 0))
            for row_id in frame.index[bad]:
                report.reject(f"invalid_integer_{name}", row_id)
            invalid |= bad
            frame[name] = converted.mask(bad)
        elif isinstance(column.type, Numeric):
            converted = pd.to_numeric(frame[name], errors="coerce")
            bad = frame[name].notna() & converted.isna()
            for row_id in frame.index[bad]:
                report.reject(f"invalid_numeric_{name}", row_id)
            invalid |= bad
            frame[name] = converted
        elif isinstance(column.type, DateTime):
            converted = pd.to_datetime(frame[name], errors="coerce", utc=True)
            bad = frame[name].notna() & converted.isna()
            for row_id in frame.index[bad]:
                report.reject(f"invalid_datetime_{name}", row_id)
            invalid |= bad
            frame[name] = converted
        elif isinstance(column.type, Date):
            converted = pd.to_datetime(frame[name], errors="coerce")
            bad = frame[name].notna() & converted.isna()
            for row_id in frame.index[bad]:
                report.reject(f"invalid_date_{name}", row_id)
            invalid |= bad
            frame[name] = converted.dt.date
        elif isinstance(column.type, Boolean):
            mapping = {"true": True, "false": False, "1": True, "0": False, "yes": True, "no": False}
            converted = frame[name].map(lambda value: mapping.get(str(value).strip().lower(), value if isinstance(value, bool) else pd.NA))
            bad = frame[name].notna() & converted.isna()
            for row_id in frame.index[bad]:
                report.reject(f"invalid_boolean_{name}", row_id)
            invalid |= bad
            frame[name] = converted
        else:
            frame[name] = frame[name].map(lambda value: value.strip() if isinstance(value, str) else value)

    if required:
        missing = frame[required].isna().any(axis=1)
        for row_id in frame.index[missing]:
            report.reject("missing_or_invalid_required_value", row_id)
        invalid |= missing

    constraints: dict[str, list[tuple[str, Callable]]] = {
        "products": [("unit_price", lambda value: value >= 0), ("unit_cost", lambda value: value >= 0)],
        "orders": [("subtotal", lambda value: value >= 0), ("discount_amount", lambda value: value >= 0)],
        "order_items": [("quantity", lambda value: value > 0), ("unit_price", lambda value: value >= 0)],
        "payments": [("amount", lambda value: value >= 0)],
        "inventory": [("stock_quantity", lambda value: value >= 0), ("reorder_point", lambda value: value >= 0)],
        "marketing_campaigns": [("spend", lambda value: value >= 0), ("impressions", lambda value: value >= 0), ("clicks", lambda value: value >= 0), ("conversions", lambda value: value >= 0)],
    }
    for column_name, predicate in constraints.get(table.name, []):
        if column_name in frame.columns:
            bad = frame[column_name].notna() & ~frame[column_name].map(lambda value: bool(predicate(value)))
            for row_id in frame.index[bad]:
                report.reject(f"invalid_{column_name}", row_id)
            invalid |= bad
    if table.name == "marketing_campaigns" and {"clicks", "impressions"}.issubset(frame.columns):
        bad = frame["clicks"].notna() & frame["impressions"].notna() & (frame["clicks"] > frame["impressions"])
        for row_id in frame.index[bad]:
            report.reject("clicks_exceed_impressions", row_id)
        invalid |= bad
    enum_values = {
        "orders": {"status": {"delivered", "shipped", "processing", "cancelled", "returned"}},
        "payments": {"status": {"paid", "pending", "refunded", "failed"}},
    }
    for column_name, allowed_values in enum_values.get(table.name, {}).items():
        if column_name in frame.columns:
            bad = frame[column_name].notna() & ~frame[column_name].isin(allowed_values)
            for row_id in frame.index[bad]:
                report.reject(f"invalid_{column_name}", row_id)
            invalid |= bad
    if table.name == "orders" and {"subtotal", "discount_amount"}.issubset(frame.columns):
        bad = frame["subtotal"].notna() & frame["discount_amount"].notna() & (frame["discount_amount"] > frame["subtotal"])
        for row_id in frame.index[bad]:
            report.reject("discount_exceeds_subtotal", row_id)
        invalid |= bad
    if table.name == "marketing_campaigns" and {"start_date", "end_date"}.issubset(frame.columns):
        bad = frame["start_date"].notna() & frame["end_date"].notna() & (frame["start_date"] > frame["end_date"])
        for row_id in frame.index[bad]:
            report.reject("campaign_dates_reversed", row_id)
        invalid |= bad

    key_sets = [("duplicate_primary_key", [column.name for column in table.primary_key.columns])]
    for column in table.columns:
        if column.unique:
            key_sets.append((f"duplicate_{column.name}", [column.name]))
    for constraint in table.constraints:
        if isinstance(constraint, UniqueConstraint):
            key_sets.append(("duplicate_unique_key", [column.name for column in constraint.columns]))
    seen_keys: set[tuple[str, tuple[str, ...]]] = set()
    for reason, key_columns in key_sets:
        key = (reason, tuple(key_columns))
        if key in seen_keys or not key_columns or any(column not in frame.columns for column in key_columns):
            continue
        seen_keys.add(key)
        duplicate = frame.duplicated(subset=key_columns, keep="first")
        for row_id in frame.index[duplicate]:
            report.reject(reason, row_id)
        invalid |= duplicate
    cleaned = frame.loc[~invalid].copy()
    report.rows_accepted = len(cleaned)
    return TransformResult(frame=cleaned, report=report)
