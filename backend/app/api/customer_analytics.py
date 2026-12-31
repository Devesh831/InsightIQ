from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.analytics.customers import customer_intelligence
from app.analytics.forecast import demand_forecast
from app.api.deps import get_session

router = APIRouter(prefix="/api/analytics", tags=["customer and demand analytics"])


@router.get("/customers")
def customers(session: Session = Depends(get_session)) -> dict[str, object]:
    return customer_intelligence(session)


@router.get("/forecast")
def forecast(product_id: int | None = Query(default=None, ge=1), session: Session = Depends(get_session)) -> dict[str, object]:
    return demand_forecast(session, product_id=product_id)
