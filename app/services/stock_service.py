"""Stock in / out business logic with full movement history."""

from __future__ import annotations

from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Product, StockMovement


def get_product_by_barcode(db: Session, barcode: str) -> Product:
    """Find product by barcode (case-insensitive)."""
    code = (barcode or "").strip()
    if not code:
        raise HTTPException(status_code=400, detail="Barcode is required.")

    product = db.scalar(select(Product).where(Product.barcode == code.upper()))
    if product is None:
        product = db.scalar(select(Product).where(Product.barcode == code))
    if product is None:
        raise HTTPException(status_code=404, detail=f"Barcode not found: {code}")
    return product


def normalize_movement_date(value: str | date | datetime | None) -> str:
    """Return YYYY-MM-DD; default today."""
    if value is None or value == "":
        return date.today().isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    # Accept YYYY-MM-DD
    try:
        return date.fromisoformat(text[:10]).isoformat()
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid date. Use YYYY-MM-DD.",
        ) from exc


def apply_stock_change(
    db: Session,
    *,
    barcode: str,
    quantity: int,
    movement_type: str,
    direction: str,
    movement_date: str | date | datetime | None = None,
    reference: str | None = None,
    note: str | None = None,
    performed_by: str | None = None,
) -> tuple[Product, StockMovement]:
    """Change product stock and write an immutable movement row."""
    if quantity is None or quantity < 1:
        raise HTTPException(status_code=400, detail="Quantity must be at least 1.")

    direction = direction.lower().strip()
    if direction not in {"in", "out"}:
        raise HTTPException(status_code=400, detail="Direction must be 'in' or 'out'.")

    product = get_product_by_barcode(db, barcode)
    before = int(product.stock or 0)

    if direction == "out" and quantity > before:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Insufficient stock for {product.barcode}. "
                f"Available: {before}, requested: {quantity}."
            ),
        )

    after = before + quantity if direction == "in" else before - quantity
    product.stock = after

    movement = StockMovement(
        product_id=product.id,
        barcode=product.barcode,
        movement_type=movement_type,
        direction=direction,
        quantity=quantity,
        stock_before=before,
        stock_after=after,
        unit_mrp=product.mrp,
        movement_date=normalize_movement_date(movement_date),
        reference=(reference or "").strip() or None,
        note=(note or "").strip() or None,
        performed_by=(performed_by or "").strip() or None,
    )
    db.add(movement)
    db.commit()
    db.refresh(product)
    db.refresh(movement)
    return product, movement


def stock_in_production(
    db: Session,
    *,
    barcode: str,
    quantity: int,
    movement_date: str | None = None,
) -> tuple[Product, StockMovement]:
    """Factory production → stock increases."""
    return apply_stock_change(
        db,
        barcode=barcode,
        quantity=quantity,
        movement_type="production",
        direction="in",
        movement_date=movement_date,
    )


def stock_out_sale(
    db: Session,
    *,
    barcode: str,
    quantity: int,
    movement_date: str | None = None,
) -> tuple[Product, StockMovement]:
    """Sale → stock decreases."""
    return apply_stock_change(
        db,
        barcode=barcode,
        quantity=quantity,
        movement_type="sale",
        direction="out",
        movement_date=movement_date,
    )


def stock_return(
    db: Session,
    *,
    barcode: str,
    quantity: int,
    movement_date: str | None = None,
    note: str | None = None,
) -> tuple[Product, StockMovement]:
    """Customer / shop return → stock increases again."""
    return apply_stock_change(
        db,
        barcode=barcode,
        quantity=quantity,
        movement_type="return",
        direction="in",
        movement_date=movement_date,
        note=note,
    )


def stock_adjustment(
    db: Session,
    *,
    barcode: str,
    quantity: int,
    direction: str,
    movement_date: str | None = None,
    note: str | None = None,
) -> tuple[Product, StockMovement]:
    """Manual correction (damage, recount, found pairs)."""
    return apply_stock_change(
        db,
        barcode=barcode,
        quantity=quantity,
        movement_type="adjustment",
        direction=direction,
        movement_date=movement_date,
        note=note,
    )
