"""Milestone 5 — size matrix, sales report export, barcode labels."""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Product, StockMovement
from app.services.product_service import normalize_article

router = APIRouter(prefix="/api", tags=["reports"])


class MatrixCell(BaseModel):
    barcode: str
    stock: int
    mrp: int


class MatrixOut(BaseModel):
    article: str
    leather: str
    series: str
    sizes: list[int]
    colours: list[str]
    # colour -> size(str) -> cell
    cells: dict[str, dict[str, MatrixCell]]
    total_pairs: int


class LabelSku(BaseModel):
    barcode: str
    article: str
    colour: str
    size: int
    mrp: int
    leather: str
    stock: int


class LabelsOut(BaseModel):
    article: str  # summary label, e.g. "A-09" or "Multiple"
    count: int
    filters: dict[str, Any]
    items: list[LabelSku]


def _sale_date(m: StockMovement) -> date | None:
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


@router.get("/matrix", response_model=MatrixOut)
def size_matrix(
    article: str = Query(..., description="e.g. A-09"),
    db: Session = Depends(get_db),
) -> MatrixOut:
    """
    Stock matrix for one article: rows = colours, columns = sizes.
    Useful for factory size-run view.
    """
    try:
        art = normalize_article(article)
    except HTTPException:
        art = article.strip().upper()

    products = db.scalars(
        select(Product)
        .where(Product.article == art)
        .order_by(Product.colour, Product.size)
    ).all()
    if not products:
        raise HTTPException(status_code=404, detail=f"No SKUs for article {art}")

    sizes = sorted({p.size for p in products})
    colours = sorted({p.colour for p in products})
    cells: dict[str, dict[str, MatrixCell]] = {c: {} for c in colours}
    total = 0
    leather = products[0].leather
    series = products[0].series

    for p in products:
        cells[p.colour][str(p.size)] = MatrixCell(
            barcode=p.barcode, stock=p.stock, mrp=p.mrp
        )
        total += int(p.stock or 0)

    return MatrixOut(
        article=art,
        leather=leather,
        series=series,
        sizes=sizes,
        colours=colours,
        cells=cells,
        total_pairs=total,
    )


@router.get("/labels", response_model=LabelsOut)
def article_labels(
    article: Optional[str] = Query(
        None,
        description="One article (A-09) or comma-separated list (A-09,K-54)",
    ),
    colour: Optional[str] = Query(None, description="Optional colour filter, e.g. BLACK"),
    size: Optional[int] = Query(None, description="Optional size filter, e.g. 8"),
    db: Session = Depends(get_db),
) -> LabelsOut:
    """
    SKUs for barcode label printing.

    Filter by article (required), optional colour and size.
    Multiple articles: article=A-09,K-54
    """
    if not article or not str(article).strip():
        raise HTTPException(status_code=400, detail="Select at least one article.")

    articles: list[str] = []
    for part in str(article).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            articles.append(normalize_article(part))
        except HTTPException:
            articles.append(part.upper())

    if not articles:
        raise HTTPException(status_code=400, detail="Select at least one article.")

    stmt = select(Product).where(Product.article.in_(articles))
    if colour and colour.strip():
        stmt = stmt.where(Product.colour == colour.strip().upper())
    if size is not None:
        stmt = stmt.where(Product.size == int(size))

    products = db.scalars(
        stmt.order_by(Product.article, Product.colour, Product.size)
    ).all()
    if not products:
        raise HTTPException(
            status_code=404,
            detail="No SKUs match the selected article / colour / size.",
        )

    items = [
        LabelSku(
            barcode=p.barcode,
            article=p.article,
            colour=p.colour,
            size=p.size,
            mrp=p.mrp,
            leather=p.leather,
            stock=p.stock,
        )
        for p in products
    ]
    title = articles[0] if len(articles) == 1 else f"{len(articles)} articles"
    return LabelsOut(
        article=title,
        count=len(items),
        filters={
            "articles": articles,
            "colour": (colour or "").strip().upper() or None,
            "size": size,
        },
        items=items,
    )


@router.get("/reports/sales.xlsx")
def sales_report_excel(
    from_date: Optional[str] = Query(None, alias="from", description="YYYY-MM-DD"),
    to_date: Optional[str] = Query(None, alias="to", description="YYYY-MM-DD"),
    db: Session = Depends(get_db),
):
    """
    Download sales report Excel for a date range (inclusive).
    Columns: Date, Barcode, Article, Colour, Size, Qty, Unit MRP, Line value, Ref
    """
    try:
        start = date.fromisoformat(from_date) if from_date else date.today().replace(day=1)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid from date") from exc
    try:
        end = date.fromisoformat(to_date) if to_date else date.today()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid to date") from exc
    if end < start:
        raise HTTPException(status_code=400, detail="'to' date must be on/after 'from'")

    sales = db.scalars(
        select(StockMovement)
        .options(joinedload(StockMovement.product))
        .where(
            StockMovement.movement_type == "sale",
            StockMovement.direction == "out",
        )
        .order_by(StockMovement.created_at.asc())
    ).unique().all()

    wb = Workbook()
    ws = wb.active
    ws.title = "Sales"
    ws.append(
        [
            "Date",
            "Barcode",
            "Article",
            "Colour",
            "Size",
            "Qty",
            "Unit_MRP",
            "Line_Value",
            "Reference",
            "Note",
        ]
    )

    # Summary sheet data
    by_article: dict[str, dict[str, Any]] = {}
    total_qty = 0
    total_val = 0
    rows_out = 0

    for m in sales:
        d = _sale_date(m)
        if d is None or d < start or d > end:
            continue
        prod = m.product
        article = prod.article if prod else ""
        colour = prod.colour if prod else ""
        size = prod.size if prod else ""
        qty = int(m.quantity or 0)
        unit = int(m.unit_mrp or 0)
        line = qty * unit
        total_qty += qty
        total_val += line
        rows_out += 1
        ws.append(
            [
                d.isoformat(),
                m.barcode,
                article,
                colour,
                size,
                qty,
                unit,
                line,
                m.reference or "",
                m.note or "",
            ]
        )
        if article not in by_article:
            by_article[article] = {"qty": 0, "value": 0}
        by_article[article]["qty"] += qty
        by_article[article]["value"] += line

    ws2 = wb.create_sheet("By Article")
    ws2.append(["Article", "Pairs", "Value_MRP"])
    for art in sorted(by_article.keys()):
        ws2.append([art, by_article[art]["qty"], by_article[art]["value"]])
    ws2.append([])
    ws2.append(["TOTAL", total_qty, total_val])
    ws2.append([f"Range: {start.isoformat()} to {end.isoformat()}", "", ""])
    ws2.append([f"Sale lines: {rows_out}", "", ""])

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    stamp = f"{start.isoformat()}_to_{end.isoformat()}"
    filename = f"Peiro_Sales_Report_{stamp}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )



