from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .database import Base, engine
from .routers import auth, feedback, orders, payment, products, uploads
from .routers.admin import (
    dashboard as admin_dashboard,
    feedback as admin_feedback,
    orders as admin_orders,
    products as admin_products,
    reports as admin_reports,
    users as admin_users,
)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name)

    # CORS (relaxed for MVP / local dev)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # User-facing routers
    app.include_router(auth.router, prefix="/auth", tags=["auth"])
    app.include_router(products.router, prefix="/products", tags=["products"])
    app.include_router(orders.router, prefix="/orders", tags=["orders"])
    app.include_router(payment.router, prefix="/payment", tags=["payment"])
    app.include_router(feedback.router, prefix="/feedback", tags=["feedback"])

    # Admin routers
    app.include_router(admin_dashboard.router, prefix="/admin/dashboard", tags=["admin"])
    app.include_router(admin_products.router, prefix="/admin/products", tags=["admin"])
    app.include_router(admin_orders.router, prefix="/admin/orders", tags=["admin"])
    app.include_router(admin_users.router, prefix="/admin/users", tags=["admin"])
    app.include_router(admin_feedback.router, prefix="/admin/feedback", tags=["admin"])
    app.include_router(admin_reports.router, prefix="/admin/reports", tags=["admin"])
    app.include_router(uploads.router, prefix="/admin/uploads", tags=["admin"])

    # Static file serving for uploaded images
    uploads_dir = Path(__file__).resolve().parent.parent / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(uploads_dir)), name="uploads")

    @app.on_event("startup")
    async def on_startup() -> None:
        # For MVP: create tables automatically (not for production)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    return app


app = create_app()
