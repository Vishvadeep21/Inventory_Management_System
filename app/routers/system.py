"""Dashboard, settings, backup, access lock APIs."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import DATABASE_PATH
from app.database import get_db
from app.models import Product, StockMovement
from app.schemas import MovementOut, ProductOut
from app.services.settings_service import (
    get_low_stock_threshold,
    load_settings,
    public_settings,
    save_settings,
    verify_pin,
)

router = APIRouter(prefix="/api", tags=["system"])


class SettingsOut(BaseModel):
    low_stock_threshold: int
    access_lock_enabled: bool
    has_pin: bool
    default_page: str = "dashboard"


class SettingsUpdate(BaseModel):
    low_stock_threshold: Optional[int] = Field(None, ge=1, le=100)
    access_lock_enabled: Optional[bool] = None
    access_pin: Optional[str] = Field(None, description="New PIN (leave empty to keep)")
    clear_pin: bool = False


class PinCheck(BaseModel):
    pin: str = ""


class PinCheckResult(BaseModel):
    ok: bool
    message: str


class DashboardOut(BaseModel):
    date: str
    stock_in_pairs: int
    stock_in_moves: int
    sales_pairs: int
    sales_moves: int
    sales_value: int
    low_stock_count: int
    zero_stock_count: int
    total_skus: int
    total_stock: int
    total_mrp_value: int
    recent: list[MovementOut]
    low_stock_items: list[ProductOut]


def _movement_out(m: StockMovement) -> MovementOut:
    data = MovementOut.model_validate(m)
    if m.product is not None:
        data.article = m.product.article
        data.colour = m.product.colour
        data.size = m.product.size
    return data


@router.get("/settings", response_model=SettingsOut)
def get_settings() -> SettingsOut:
    return SettingsOut(**public_settings())


@router.put("/settings", response_model=SettingsOut)
def update_settings(body: SettingsUpdate) -> SettingsOut:
    payload: dict[str, Any] = {}
    if body.low_stock_threshold is not None:
        payload["low_stock_threshold"] = body.low_stock_threshold
    if body.access_lock_enabled is not None:
        payload["access_lock_enabled"] = body.access_lock_enabled
    if body.clear_pin:
        payload["access_pin"] = ""
        payload["access_lock_enabled"] = False
    elif body.access_pin is not None and str(body.access_pin).strip() != "":
        payload["access_pin"] = str(body.access_pin).strip()
    save_settings(payload)
    return SettingsOut(**public_settings())


@router.post("/access/verify", response_model=PinCheckResult)
def access_verify(body: PinCheck) -> PinCheckResult:
    s = load_settings()
    if not s.get("access_lock_enabled") or not s.get("access_pin"):
        return PinCheckResult(ok=True, message="Access lock is off.")
    if verify_pin(body.pin):
        return PinCheckResult(ok=True, message="Access granted.")
    raise HTTPException(status_code=401, detail="Incorrect PIN.")


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db)) -> DashboardOut:
    """Today's activity + low stock snapshot for the home page."""
    today = date.today().isoformat()
    threshold = get_low_stock_threshold()

    # Prefer business movement_date; fall back to created_at date
    moves_today = db.scalars(
        select(StockMovement)
        .options(joinedload(StockMovement.product))
        .where(
            (StockMovement.movement_date == today)
            | (
                (StockMovement.movement_date.is_(None))
                & (func.date(StockMovement.created_at) == today)
            )
        )
    ).unique().all()

    stock_in_pairs = 0
    stock_in_moves = 0
    sales_pairs = 0
    sales_moves = 0
    sales_value = 0
    for m in moves_today:
        if m.movement_type == "production" and m.direction == "in":
            stock_in_pairs += m.quantity
            stock_in_moves += 1
        elif m.movement_type == "sale" and m.direction == "out":
            sales_pairs += m.quantity
            sales_moves += 1
            sales_value += m.quantity * (m.unit_mrp or 0)

    total_skus = db.scalar(select(func.count()).select_from(Product)) or 0
    total_stock = db.scalar(select(func.coalesce(func.sum(Product.stock), 0))) or 0
    total_mrp_value = (
        db.scalar(select(func.coalesce(func.sum(Product.stock * Product.mrp), 0))) or 0
    )
    low_stock_count = (
        db.scalar(
            select(func.count())
            .select_from(Product)
            .where(Product.stock > 0, Product.stock < threshold)
        )
        or 0
    )
    zero_stock_count = (
        db.scalar(select(func.count()).select_from(Product).where(Product.stock == 0))
        or 0
    )

    recent = db.scalars(
        select(StockMovement)
        .options(joinedload(StockMovement.product))
        .order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
        .limit(12)
    ).unique().all()

    low_items = db.scalars(
        select(Product)
        .where(Product.stock > 0, Product.stock < threshold)
        .order_by(Product.stock.asc(), Product.article)
        .limit(8)
    ).all()

    return DashboardOut(
        date=today,
        stock_in_pairs=int(stock_in_pairs),
        stock_in_moves=stock_in_moves,
        sales_pairs=int(sales_pairs),
        sales_moves=sales_moves,
        sales_value=int(sales_value),
        low_stock_count=int(low_stock_count),
        zero_stock_count=int(zero_stock_count),
        total_skus=int(total_skus),
        total_stock=int(total_stock),
        total_mrp_value=int(total_mrp_value),
        recent=[_movement_out(m) for m in recent],
        low_stock_items=[ProductOut.model_validate(p) for p in low_items],
    )


class SeriesPoint(BaseModel):
    label: str
    pairs: int
    value: int


class ArticleSalesRow(BaseModel):
    article: str
    series: str
    pairs: int
    value: int
    moves: int


class SalesAnalyticsOut(BaseModel):
    """Sales charts: top articles, weekly and monthly trends."""

    generated_on: str
    total_pairs: int
    total_value: int
    top_articles: list[ArticleSalesRow]
    top_articles_by_value: list[ArticleSalesRow]
    weekly: list[SeriesPoint]
    monthly: list[SeriesPoint]
    top_colours: list[SeriesPoint]
    top_series: list[SeriesPoint]


def _sale_business_date(m: StockMovement) -> date | None:
    """Prefer movement_date (YYYY-MM-DD); else created_at."""
    if m.movement_date:
        try:
            return date.fromisoformat(str(m.movement_date)[:10])
        except ValueError:
            pass
    if m.created_at:
        if isinstance(m.created_at, datetime):
            return m.created_at.date()
        try:
            return datetime.fromisoformat(str(m.created_at).replace("Z", "")).date()
        except ValueError:
            return None
    return None


def _iso_week_label(d: date) -> str:
    """e.g. 2026-W31"""
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _month_label(d: date) -> str:
    """e.g. 2026-07"""
    return d.strftime("%Y-%m")


@router.get("/analytics/sales", response_model=SalesAnalyticsOut)
def sales_analytics(
    top_n: int = Query(10, ge=3, le=30),
    db: Session = Depends(get_db),
) -> SalesAnalyticsOut:
    """
    Sales analysis for dashboard graphs:
    - Top selling articles (by pairs and by MRP value)
    - Weekly sales (last 12 weeks)
    - Monthly sales (last 12 months)
    - Top colours / A vs K series
    """
    sales = db.scalars(
        select(StockMovement)
        .options(joinedload(StockMovement.product))
        .where(
            StockMovement.movement_type == "sale",
            StockMovement.direction == "out",
        )
    ).unique().all()

    # Article / colour / series aggregations
    by_article: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"pairs": 0, "value": 0, "moves": 0, "series": ""}
    )
    by_colour: dict[str, dict[str, int]] = defaultdict(lambda: {"pairs": 0, "value": 0})
    by_series: dict[str, dict[str, int]] = defaultdict(lambda: {"pairs": 0, "value": 0})
    by_week: dict[str, dict[str, int]] = defaultdict(lambda: {"pairs": 0, "value": 0})
    by_month: dict[str, dict[str, int]] = defaultdict(lambda: {"pairs": 0, "value": 0})

    total_pairs = 0
    total_value = 0

    today = date.today()
    week_start = today - timedelta(weeks=11)  # 12 weeks window
    # Align week_start to Monday of that week
    week_start = week_start - timedelta(days=week_start.weekday())
    month_start = (today.replace(day=1) - timedelta(days=365)).replace(day=1)

    for m in sales:
        qty = int(m.quantity or 0)
        val = qty * int(m.unit_mrp or 0)
        total_pairs += qty
        total_value += val

        prod = m.product
        article = (prod.article if prod else None) or m.barcode[:3]
        colour = (prod.colour if prod else None) or "—"
        series = (prod.series if prod else None) or (
            article[0] if article else "?"
        )

        by_article[article]["pairs"] += qty
        by_article[article]["value"] += val
        by_article[article]["moves"] += 1
        by_article[article]["series"] = series

        by_colour[colour]["pairs"] += qty
        by_colour[colour]["value"] += val
        by_series[series]["pairs"] += qty
        by_series[series]["value"] += val

        d = _sale_business_date(m)
        if not d:
            continue
        if d >= week_start:
            by_week[_iso_week_label(d)]["pairs"] += qty
            by_week[_iso_week_label(d)]["value"] += val
        if d >= month_start:
            by_month[_month_label(d)]["pairs"] += qty
            by_month[_month_label(d)]["value"] += val

    # Top articles by pairs
    art_rows = [
        ArticleSalesRow(
            article=a,
            series=str(v["series"] or ""),
            pairs=int(v["pairs"]),
            value=int(v["value"]),
            moves=int(v["moves"]),
        )
        for a, v in by_article.items()
    ]
    top_by_pairs = sorted(art_rows, key=lambda r: (-r.pairs, r.article))[:top_n]
    top_by_value = sorted(art_rows, key=lambda r: (-r.value, r.article))[:top_n]

    # Fill weekly series for last 12 ISO weeks
    weekly: list[SeriesPoint] = []
    cursor = week_start
    for _ in range(12):
        label = _iso_week_label(cursor)
        bucket = by_week.get(label, {"pairs": 0, "value": 0})
        # Friendlier label: W31
        short = f"W{cursor.isocalendar().week}"
        weekly.append(
            SeriesPoint(
                label=short,
                pairs=int(bucket["pairs"]),
                value=int(bucket["value"]),
            )
        )
        cursor += timedelta(weeks=1)

    # Fill monthly series for last 12 months
    monthly: list[SeriesPoint] = []
    y, mth = today.year, today.month
    month_keys: list[str] = []
    for i in range(11, -1, -1):
        mm = mth - i
        yy = y
        while mm <= 0:
            mm += 12
            yy -= 1
        month_keys.append(f"{yy:04d}-{mm:02d}")
    for key in month_keys:
        bucket = by_month.get(key, {"pairs": 0, "value": 0})
        # Label: Jul 26
        dt = datetime.strptime(key + "-01", "%Y-%m-%d")
        monthly.append(
            SeriesPoint(
                label=dt.strftime("%b %y"),
                pairs=int(bucket["pairs"]),
                value=int(bucket["value"]),
            )
        )

    colour_rows = sorted(
        (
            SeriesPoint(label=c, pairs=int(v["pairs"]), value=int(v["value"]))
            for c, v in by_colour.items()
        ),
        key=lambda r: (-r.pairs, r.label),
    )[:8]

    series_rows = sorted(
        (
            SeriesPoint(label=s, pairs=int(v["pairs"]), value=int(v["value"]))
            for s, v in by_series.items()
        ),
        key=lambda r: (-r.pairs, r.label),
    )

    return SalesAnalyticsOut(
        generated_on=today.isoformat(),
        total_pairs=total_pairs,
        total_value=total_value,
        top_articles=top_by_pairs,
        top_articles_by_value=top_by_value,
        weekly=weekly,
        monthly=monthly,
        top_colours=colour_rows,
        top_series=series_rows,
    )


@router.get("/backup/database")
def backup_database():
    """Download the live SQLite database file (full backup)."""
    if not DATABASE_PATH.exists():
        raise HTTPException(status_code=404, detail="Database file not found.")
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    filename = f"Peiro_Atelier_Backup_{stamp}.db"
    return FileResponse(
        path=str(DATABASE_PATH),
        filename=filename,
        media_type="application/octet-stream",
    )
