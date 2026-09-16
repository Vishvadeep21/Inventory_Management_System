"""Create articles with auto-generated barcodes."""

from __future__ import annotations

import re
from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Product
from app.services.excel_service import COLOUR_CODES, build_barcode, derive_series

ARTICLE_RE = re.compile(r"^[A-Za-z]-\d{1,3}$")


def normalize_article(article: str) -> str:
    """Normalize to A-09 style (letter, dash, number)."""
    raw = (article or "").strip().upper().replace(" ", "")
    if not raw:
        raise HTTPException(status_code=400, detail="Article is required.")

    # Allow A09 → A-09
    if re.match(r"^[A-Z]\d{1,3}$", raw):
        raw = f"{raw[0]}-{raw[1:]}"

    if not ARTICLE_RE.match(raw):
        raise HTTPException(
            status_code=400,
            detail="Article must look like A-09 or K-54 (letter-dash-number).",
        )
    return raw


def format_added_date(value: str | date | datetime | None) -> str:
    """Store catalogue date as MM/YY (matches Excel MFG_MM_YY column)."""
    if value is None or value == "":
        d = date.today()
    elif isinstance(value, datetime):
        d = value.date()
    elif isinstance(value, date):
        d = value
    else:
        try:
            d = date.fromisoformat(str(value).strip()[:10])
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail="Invalid date. Use YYYY-MM-DD.",
            ) from exc
    return d.strftime("%m/%y")


def create_article_skus(
    db: Session,
    *,
    article: str,
    leather: str,
    mrp: int,
    colours: list[str],
    sizes: list[int],
    added_date: str | None = None,
) -> tuple[list[Product], list[str], int]:
    """
    Generate Product rows for article × colours × sizes.

    Returns (created_products, created_barcodes, skipped_count).
    """
    article_n = normalize_article(article)
    leather_n = (leather or "").strip().upper()
    if not leather_n:
        raise HTTPException(status_code=400, detail="Leather type is required.")
    if mrp is None or int(mrp) < 1:
        raise HTTPException(status_code=400, detail="MRP must be at least 1.")

    if not colours:
        raise HTTPException(status_code=400, detail="Select at least one colour.")
    if not sizes:
        raise HTTPException(status_code=400, detail="Select at least one size.")

    mfg = format_added_date(added_date)

    colour_list = []
    for c in colours:
        name = str(c).strip().upper()
        if not name:
            continue
        if name not in COLOUR_CODES:
            # Allow unknown colours with 2-letter code fallback
            pass
        colour_list.append(name)
    if not colour_list:
        raise HTTPException(status_code=400, detail="Select at least one colour.")

    size_list = sorted({int(s) for s in sizes})
    for s in size_list:
        if s < 1 or s > 20:
            raise HTTPException(status_code=400, detail=f"Invalid size: {s}")

    series = derive_series(article_n)
    created: list[Product] = []
    barcodes: list[str] = []
    skipped = 0

    for colour in colour_list:
        for size in size_list:
            barcode = build_barcode(article_n, colour, size)
            exists = db.scalar(select(Product.id).where(Product.barcode == barcode))
            if exists:
                skipped += 1
                continue
            product = Product(
                barcode=barcode,
                article=article_n,
                colour=colour,
                size=size,
                mrp=int(mrp),
                leather=leather_n,
                mfg_mm_yy=mfg,
                stock=0,
                series=series,
            )
            db.add(product)
            created.append(product)
            barcodes.append(barcode)

    if not created and skipped:
        raise HTTPException(
            status_code=409,
            detail=(
                f"All SKUs for {article_n} already exist "
                f"({skipped} barcodes skipped)."
            ),
        )
    if not created:
        raise HTTPException(status_code=400, detail="No SKUs were created.")

    db.commit()
    for p in created:
        db.refresh(p)

    return created, barcodes, skipped
