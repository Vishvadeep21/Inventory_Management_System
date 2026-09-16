"""Stock in / out / history / low-stock API routes."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Product, StockMovement
from app.schemas import (
    BulkStockInLine,
    BulkStockInRequest,
    BulkStockInResponse,
    LowStockResponse,
    MovementListResponse,
    MovementOut,
    ProductOut,
    StockActionResponse,
    StockAdjustRequest,
    StockInRequest,
    StockOutRequest,
    StockReturnRequest,
)
from app.services.product_service import normalize_article
from app.services.settings_service import get_low_stock_threshold
from app.services.stock_service import (
    stock_adjustment,
    stock_in_production,
    stock_out_sale,
    stock_return,
)

router = APIRouter(prefix="/api/stock", tags=["stock"])


def _movement_out(movement: StockMovement, product: Product | None = None) -> MovementOut:
    prod = product or movement.product
    data = MovementOut.model_validate(movement)
    if prod is not None:
        data.article = prod.article
        data.colour = prod.colour
        data.size = prod.size
    return data


@router.post("/in", response_model=StockActionResponse)
def api_stock_in(body: StockInRequest, db: Session = Depends(get_db)) -> StockActionResponse:
    """Factory production: increase stock for a barcode."""
    product, movement = stock_in_production(
        db,
        barcode=body.barcode,
        quantity=body.quantity,
        movement_date=body.movement_date,
    )
    return StockActionResponse(
        success=True,
        message=(
            f"Stock in +{body.quantity} for {product.barcode} "
            f"on {movement.movement_date}. New stock: {product.stock}."
        ),
        product=ProductOut.model_validate(product),
        movement=_movement_out(movement, product),
    )


@router.post("/sale", response_model=StockActionResponse)
def api_stock_sale(body: StockOutRequest, db: Session = Depends(get_db)) -> StockActionResponse:
    """Record a sale: decrease stock for a barcode."""
    product, movement = stock_out_sale(
        db,
        barcode=body.barcode,
        quantity=body.quantity,
        movement_date=body.movement_date,
    )
    line_value = body.quantity * product.mrp
    return StockActionResponse(
        success=True,
        message=(
            f"Sale −{body.quantity} for {product.barcode} "
            f"on {movement.movement_date}. New stock: {product.stock}. "
            f"Value: ₹{line_value:,}."
        ),
        product=ProductOut.model_validate(product),
        movement=_movement_out(movement, product),
    )


@router.post("/adjust", response_model=StockActionResponse)
def api_stock_adjust(
    body: StockAdjustRequest, db: Session = Depends(get_db)
) -> StockActionResponse:
    """Manual adjustment (damage, recount, found pairs)."""
    product, movement = stock_adjustment(
        db,
        barcode=body.barcode,
        quantity=body.quantity,
        direction=body.direction,
        movement_date=body.movement_date,
        note=body.note,
    )
    sign = "+" if body.direction == "in" else "−"
    return StockActionResponse(
        success=True,
        message=(
            f"Adjustment {sign}{body.quantity} for {product.barcode}. "
            f"New stock: {product.stock}."
        ),
        product=ProductOut.model_validate(product),
        movement=_movement_out(movement, product),
    )


@router.post("/return", response_model=StockActionResponse)
def api_stock_return(
    body: StockReturnRequest, db: Session = Depends(get_db)
) -> StockActionResponse:
    """Sales return: increase stock (pairs came back)."""
    product, movement = stock_return(
        db,
        barcode=body.barcode,
        quantity=body.quantity,
        movement_date=body.movement_date,
        note=body.note,
    )
    return StockActionResponse(
        success=True,
        message=(
            f"Return +{body.quantity} for {product.barcode} "
            f"on {movement.movement_date}. New stock: {product.stock}."
        ),
        product=ProductOut.model_validate(product),
        movement=_movement_out(movement, product),
    )


@router.post("/bulk-in", response_model=BulkStockInResponse)
def api_bulk_stock_in(
    body: BulkStockInRequest, db: Session = Depends(get_db)
) -> BulkStockInResponse:
    """
    Size-run stock in: one article + colour, quantities per size.
    Typical factory production inward.
    """
    try:
        article = normalize_article(body.article)
    except HTTPException:
        article = body.article.strip().upper()
    colour = body.colour.strip().upper()

    products = db.scalars(
        select(Product)
        .where(Product.article == article, Product.colour == colour)
        .order_by(Product.size)
    ).all()
    if not products:
        raise HTTPException(
            status_code=404,
            detail=f"No SKUs for {article} / {colour}.",
        )

    # Build size → qty map
    qty_map: dict[int, int] = {}
    if body.uniform_qty is not None and body.uniform_qty > 0:
        for p in products:
            qty_map[p.size] = int(body.uniform_qty)
    for row in body.sizes or []:
        if row.quantity and row.quantity > 0:
            qty_map[int(row.size)] = int(row.quantity)

    if not qty_map:
        raise HTTPException(
            status_code=400,
            detail="Enter quantity for at least one size (or set uniform qty).",
        )

    lines: list[BulkStockInLine] = []
    total = 0
    for p in products:
        qty = qty_map.get(p.size, 0)
        if qty < 1:
            continue
        product, _mov = stock_in_production(
            db,
            barcode=p.barcode,
            quantity=qty,
            movement_date=body.movement_date,
        )
        total += qty
        lines.append(
            BulkStockInLine(
                barcode=product.barcode,
                size=product.size,
                quantity=qty,
                stock_after=product.stock,
            )
        )

    if not lines:
        raise HTTPException(
            status_code=400,
            detail="No matching sizes received a quantity > 0.",
        )

    return BulkStockInResponse(
        success=True,
        message=(
            f"Size-run stock in: +{total} pairs for {article} {colour} "
            f"({len(lines)} sizes)."
        ),
        article=article,
        colour=colour,
        total_pairs=total,
        lines=lines,
    )


@router.get("/history", response_model=MovementListResponse)
def api_stock_history(
    q: Optional[str] = Query(None, description="Search barcode"),
    movement_type: Optional[str] = None,
    direction: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> MovementListResponse:
    """Paginated movement history (newest first)."""
    filters = []
    if q:
        term = f"%{q.strip()}%"
        filters.append(StockMovement.barcode.ilike(term))
    if movement_type:
        filters.append(StockMovement.movement_type == movement_type.lower())
    if direction:
        filters.append(StockMovement.direction == direction.lower())

    count_base = select(func.count()).select_from(StockMovement)
    stmt = select(StockMovement).options(joinedload(StockMovement.product))
    for f in filters:
        count_base = count_base.where(f)
        stmt = stmt.where(f)

    total = db.scalar(count_base) or 0
    stmt = (
        stmt.order_by(StockMovement.created_at.desc(), StockMovement.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = db.scalars(stmt).unique().all()

    return MovementListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[_movement_out(m) for m in rows],
    )


@router.get("/low", response_model=LowStockResponse)
def api_low_stock(
    threshold: Optional[int] = Query(
        None, ge=1, le=100, description="Defaults to Settings threshold"
    ),
    db: Session = Depends(get_db),
) -> LowStockResponse:
    """SKUs with stock > 0 and stock < threshold."""
    limit = threshold if threshold is not None else get_low_stock_threshold()
    stmt = (
        select(Product)
        .where(Product.stock > 0, Product.stock < limit)
        .order_by(Product.stock.asc(), Product.article, Product.colour, Product.size)
    )
    items = db.scalars(stmt).all()
    return LowStockResponse(
        threshold=limit,
        count=len(items),
        items=[ProductOut.model_validate(p) for p in items],
    )
