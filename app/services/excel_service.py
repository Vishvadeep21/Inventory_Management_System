"""Import product catalog from Footwear_Barcode_Data.xlsx."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.config import EXCEL_PATH
from app.models import Product
from app.schemas import ImportResult

# Colour name → barcode colour code (matches existing Excel barcodes)
COLOUR_CODES = {
    "BLACK": "BK",
    "TAN": "TN",
    "BROWN": "BR",
    "CHIKU": "CK",
}


def derive_series(article: str) -> str:
    """A-09 → A, K-54 → K."""
    if not article:
        return ""
    return article.strip()[0].upper()


def format_mfg(value) -> str | None:
    """Normalize MFG column to MM/YY string."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%m/%y")
    text = str(value).strip()
    return text or None


def colour_to_code(colour: str) -> str:
    """
    Map colour name to 2-letter barcode code.
    Known colours use fixed codes; custom names use first 2 letters.
    """
    name = (colour or "").strip().upper()
    if name in COLOUR_CODES:
        return COLOUR_CODES[name]
    letters = re.sub(r"[^A-Z]", "", name)
    if len(letters) >= 2:
        return letters[:2]
    if len(letters) == 1:
        return f"{letters}X"
    return "XX"


def build_barcode(article: str, colour: str, size: int) -> str:
    """
    Build barcode in Peiro format: A09BK06

    Article without dash + colour code + 2-digit size.
    """
    article_code = article.replace("-", "").upper()
    colour_code = colour_to_code(colour)
    return f"{article_code}{colour_code}{int(size):02d}"


def import_excel(
    db: Session,
    excel_path: Path | None = None,
    *,
    only_if_empty: bool = True,
) -> ImportResult:
    """
    Load SKUs from the Excel master file into the products table.

    If only_if_empty is True and products already exist, skip import
    so multi-device restarts do not wipe live stock.
    """
    path = Path(excel_path) if excel_path else EXCEL_PATH

    if not path.exists():
        return ImportResult(
            success=False,
            message=f"Excel file not found: {path.name}",
            source_file=str(path),
        )

    existing = db.scalar(select(func.count()).select_from(Product)) or 0
    if only_if_empty and existing > 0:
        return ImportResult(
            success=True,
            message=f"Catalog already loaded ({existing} SKUs). Import skipped.",
            rows_imported=0,
            rows_skipped=existing,
            source_file=str(path),
        )

    workbook = load_workbook(path, data_only=True)
    sheet = workbook.active
    rows = list(sheet.iter_rows(values_only=True))

    if not rows:
        return ImportResult(
            success=False,
            message="Excel sheet is empty.",
            source_file=str(path),
        )

    headers = [str(h).strip() if h is not None else "" for h in rows[0]]
    expected = ["Barcode", "Article", "Colour", "Size", "MRP", "Leather", "MFG_MM_YY", "Stock"]
    header_map = {name: idx for idx, name in enumerate(headers)}

    for col in expected:
        if col not in header_map:
            return ImportResult(
                success=False,
                message=f"Missing required column: {col}",
                source_file=str(path),
            )

    imported = 0
    skipped = 0

    for raw in rows[1:]:
        if not raw or all(cell is None for cell in raw):
            continue

        barcode = str(raw[header_map["Barcode"]] or "").strip()
        article = str(raw[header_map["Article"]] or "").strip()
        colour = str(raw[header_map["Colour"]] or "").strip().upper()
        size_val = raw[header_map["Size"]]
        mrp_val = raw[header_map["MRP"]]
        leather = str(raw[header_map["Leather"]] or "").strip().upper()
        mfg = format_mfg(raw[header_map["MFG_MM_YY"]])
        stock_val = raw[header_map["Stock"]]

        if not barcode or not article:
            skipped += 1
            continue

        try:
            size = int(size_val)
            mrp = int(mrp_val)
            stock = int(stock_val or 0)
        except (TypeError, ValueError):
            skipped += 1
            continue

        # Skip if barcode already present (re-import safe)
        exists = db.scalar(select(Product.id).where(Product.barcode == barcode))
        if exists:
            skipped += 1
            continue

        product = Product(
            barcode=barcode,
            article=article,
            colour=colour,
            size=size,
            mrp=mrp,
            leather=leather,
            mfg_mm_yy=mfg,
            stock=stock,
            series=derive_series(article),
        )
        db.add(product)
        imported += 1

    db.commit()

    return ImportResult(
        success=True,
        message=f"Imported {imported} SKUs from {path.name}.",
        rows_imported=imported,
        rows_skipped=skipped,
        source_file=str(path),
    )


def export_catalog_workbook(db: Session, article: str | None = None):
    """
    Build an openpyxl workbook for barcode software.

    If article is set (e.g. "A-72"), only that article's SKUs are exported.
    Sort: Article (primary), then Colour, then Size.
    """
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    headers = [
        "Barcode",
        "Article",
        "Colour",
        "Size",
        "MRP",
        "Leather",
        "MFG_MM_YY",
        "Stock",
    ]
    ws.append(headers)

    article_num = cast(func.substr(Product.article, 3), Integer)
    stmt = select(Product).order_by(
        Product.series.asc(),
        article_num.asc(),
        Product.article.asc(),
        Product.colour.asc(),
        Product.size.asc(),
    )
    if article:
        art = article.strip().upper().replace(" ", "")
        if re.match(r"^[A-Z]\d{1,3}$", art):
            art = f"{art[0]}-{art[1:]}"
        stmt = stmt.where(Product.article == art)

    products = db.scalars(stmt).all()

    for p in products:
        ws.append(
            [
                p.barcode,
                p.article,
                p.colour,
                p.size,
                p.mrp,
                p.leather,
                p.mfg_mm_yy or "",
                p.stock,
            ]
        )

    return wb


def save_catalog_excel(
    db: Session, target: Path | None = None, article: str | None = None
) -> Path:
    """Write catalog Excel to disk (for barcode software)."""
    from app.config import DATA_DIR

    if article:
        safe = article.strip().upper().replace("-", "").replace(" ", "") or "Article"
        path = target or (DATA_DIR / f"Peiro_Atelier_{safe}_Barcodes.xlsx")
    else:
        path = target or (DATA_DIR / "Peiro_Atelier_Barcode_Export.xlsx")
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = export_catalog_workbook(db, article=article)
    wb.save(path)
    return path
