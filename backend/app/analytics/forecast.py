from __future__ import annotations

from datetime import date
from math import sqrt

import numpy as np
import pandas as pd
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from app.models import Order, OrderItem, Payment, Product


def _month_series(rows: list[object]) -> tuple[int, str, list[float]] | None:
    if not rows:
        return None
    product_id, product_name = int(rows[0].product_id), str(rows[0].product_name)
    observed = {(int(row.year), int(row.month)): float(row.units or 0) for row in rows}
    start = min(observed)
    end = max(observed)
    months = pd.period_range(start=f"{start[0]}-{start[1]:02d}", end=f"{end[0]}-{end[1]:02d}", freq="M")
    return product_id, product_name, [observed.get((period.year, period.month), 0.0) for period in months]


def demand_forecast(session: Session, product_id: int | None = None, horizon: int = 3) -> dict[str, object]:
    statement = (
        select(Product.id.label("product_id"), Product.name.label("product_name"),
               extract("year", Order.ordered_at).label("year"),
               extract("month", Order.ordered_at).label("month"),
               func.sum(OrderItem.quantity).label("units"))
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Payment, Payment.order_id == Order.id)
        .where(Order.status.in_(("delivered", "shipped")), Payment.status == "paid")
        .group_by(Product.id, Product.name, extract("year", Order.ordered_at), extract("month", Order.ordered_at))
    )
    if product_id is not None:
        statement = statement.where(Product.id == product_id)
    rows = session.execute(statement.order_by(Product.id, extract("year", Order.ordered_at), extract("month", Order.ordered_at))).all()
    if not rows:
        return {"product_id": product_id, "product_name": None, "historical": [], "forecast": [],
                "evaluation": {"method": "3-month moving-average baseline", "mae": None, "rmse": None, "holdout_months": 0},
                "message": "No paid historical product demand was found."}

    if product_id is None:
        totals: dict[int, float] = {}
        for row in rows:
            totals[int(row.product_id)] = totals.get(int(row.product_id), 0) + float(row.units or 0)
        selected_id = max(totals, key=totals.get)
        rows = [row for row in rows if int(row.product_id) == selected_id]
    series = _month_series(rows)
    if series is None:
        raise RuntimeError("Demand series could not be built.")
    selected_id, name, values = series
    start_year, start_month = min((int(row.year), int(row.month)) for row in rows)
    months = pd.period_range(start=f"{start_year}-{start_month:02d}", periods=len(values), freq="M")
    holdout = min(3, max(1, len(values) - 3)) if len(values) >= 4 else 0
    actual_holdout: list[float] = []
    predicted_holdout: list[float] = []
    if holdout:
        start_index = len(values) - holdout
        for index in range(start_index, len(values)):
            history = values[max(0, index - 3):index]
            predicted_holdout.append(float(np.mean(history)) if history else 0.0)
            actual_holdout.append(values[index])
        errors = np.array(actual_holdout) - np.array(predicted_holdout)
        mae = float(np.mean(np.abs(errors)))
        rmse = float(sqrt(np.mean(errors ** 2)))
    else:
        mae = rmse = None

    forecast_values: list[float] = []
    rolling = values.copy()
    for _ in range(horizon):
        predicted = max(0.0, float(np.mean(rolling[-3:]))) if rolling else 0.0
        forecast_values.append(predicted)
        rolling.append(predicted)
    last_month = months[-1]
    forecast_months = pd.period_range(start=last_month + 1, periods=horizon, freq="M")
    return {
        "product_id": selected_id, "product_name": name,
        "historical": [{"month": str(month), "units": value, "kind": "actual"} for month, value in zip(months, values)],
        "forecast": [{"month": str(month), "units": value, "kind": "forecast"} for month, value in zip(forecast_months, forecast_values)],
        "evaluation": {"method": "3-month moving-average baseline", "mae": mae, "rmse": rmse,
                       "holdout_months": holdout},
        "message": "Forecast is a statistical baseline, not a learned model." if holdout else "Insufficient monthly history for holdout evaluation; predictions use the available moving average.",
    }
