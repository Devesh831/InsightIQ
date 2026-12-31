import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.dashboard import router
from app.api.assistant import router as assistant_router
from app.api.customer_analytics import router as customer_router

app = FastAPI(
    title="InsightIQ API",
    description="Business analytics and data services for synthetic D2C commerce data.",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)
app.include_router(router)
app.include_router(assistant_router)
app.include_router(customer_router)
