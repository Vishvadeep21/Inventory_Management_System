"""Peiro Atelier Inventory — FastAPI application entrypoint."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import __version__
from app.config import (
    APP_NAME,
    EXCEL_PATH,
    STATIC_DIR,
    TEMPLATES_DIR,
    ensure_runtime_files,
)
from app.database import Base, engine, ensure_schema, get_db
from app.models import Product, StockMovement  # noqa: F401 — register tables
from app.routers import products, reports, stock, system
from app.schemas import HealthResponse
from app.services.excel_service import import_excel


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables, migrate columns, seed catalog from Excel."""
    ensure_runtime_files()
    Base.metadata.create_all(bind=engine)
    ensure_schema()
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        result = import_excel(db, only_if_empty=True)
        app.state.import_message = result.message
        print(f"[Peiro Atelier] {result.message}")
    finally:
        db.close()
    yield


app = FastAPI(
    title=APP_NAME,
    description="Inventory management for Peiro Atelier leather footwear",
    version=__version__,
    lifespan=lifespan,
)

app.include_router(products.router)
app.include_router(stock.router)
app.include_router(system.router)
app.include_router(reports.router)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@app.get("/print/labels", response_class=HTMLResponse)
def print_labels_page(request: Request):
    """A4 printable barcode labels (filters via query string in the page JS)."""
    return templates.TemplateResponse(
        request,
        "print_labels.html",
        {
            "app_name": APP_NAME,
        },
    )


@app.get("/api/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)) -> HealthResponse:
    """Health check for multi-device connectivity tests."""
    count = db.scalar(select(func.count()).select_from(Product)) or 0
    return HealthResponse(
        status="ok",
        app=APP_NAME,
        version=__version__,
        database_ready=True,
        product_count=count,
        excel_found=EXCEL_PATH.exists(),
    )


@app.get("/", response_class=HTMLResponse)
def app_home(request: Request):
    """Main SPA UI (sidebar tabs — PC + mobile)."""
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "app_name": APP_NAME,
            "version": __version__,
        },
    )
