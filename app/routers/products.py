"""Product catalog API routes."""

from __future__ import annotations

from datetime import datetime
from io import BytesIO
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Product
from app.schemas import (
    AddArticleRequest,
    AddArticleResponse,
    ArticleMrpUpdateRequest,
    CatalogStats,
    FilterOptions,
    ImportResult,
    ProductListResponse,
    ProductOut,
    ProductUpdateRequest,
)
from app.services.excel_service import export_catalog_workbook, import_excel, save_catalog_excel
from app.services.product_service import create_article_skus
from app.services.settings_service import get_low_stock_threshold

router = APIRouter(prefix="/api", tags=["products"])


def _build_stats(db: Session) -> CatalogStats:
    threshold = get_low_stock_threshold()
    total_skus = db.scalar(select(func.count()).select_from(Product)) or 0
    total_articles = (
        db.scalar(select(func.count(func.distinct(Product.article)))) or 0
    )
    total_stock = db.scalar(select(func.coalesce(func.sum(Product.stock), 0))) or 0
    total_mrp_value = (
        db.scalar(
            select(func.coalesce(func.sum(Product.stock * Product.mrp), 0))
        )
        or 0
    )
    series_a = (
        db.scalar(
            select(func.count()).select_from(Product).where(Product.series == "A")
        )
        or 0
    )
    series_k = (
        db.scalar(
            select(func.count()).select_from(Product).where(Product.series == "K")
        )
        or 0
    )
    zero_stock = (
        db.scalar(
            select(func.count()).select_from(Product).where(Product.stock == 0)
        )
        or 0
    )
    low_stock = (
        db.scalar(
            select(func.count())
            .select_from(Product)
            .where(Product.stock > 0, Product.stock < threshold)
        )
        or 0
    )
    return CatalogStats(
        total_skus=total_skus,
        total_articles=total_articles,
        total_stock=int(total_stock),
        total_mrp_value=int(total_mrp_value),
        series_a_count=series_a,
        series_k_count=series_k,
        zero_stock_count=zero_stock,
        low_stock_count=low_stock,
    )


@router.get("/products", response_model=ProductListResponse)
def list_products(
    q: Optional[str] = Query(None, description="Search barcode, article, colour"),
    article: Optional[str] = None,
    colour: Optional[str] = None,
    size: Optional[int] = None,
    leather: Optional[str] = None,
    series: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    """List SKUs with search, filters, and pagination."""
    stmt = select(Product)

    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            (Product.barcode.ilike(term))
            | (Product.article.ilike(term))
            | (Product.colour.ilike(term))
            | (Product.leather.ilike(term))
        )
    if article:
        stmt = stmt.where(Product.article == article)
    if colour:
        stmt = stmt.where(Product.colour == colour.upper())
    if size is not None:
        stmt = stmt.where(Product.size == size)
    if leather:
        stmt = stmt.where(Product.leather == leather.upper())
    if series:
        stmt = stmt.where(Product.series == series.upper())

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    # Article is primary sort key (series + article number), then colour, then size
    article_num = cast(func.substr(Product.article, 3), Integer)
    stmt = (
        stmt.order_by(
            Product.series.asc(),
            article_num.asc(),
            Product.article.asc(),
            Product.colour.asc(),
            Product.size.asc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = db.scalars(stmt).all()

    return ProductListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[ProductOut.model_validate(p) for p in items],
        stats=_build_stats(db),
    )


@router.get("/products/filters", response_model=FilterOptions)
def get_filter_options(db: Session = Depends(get_db)) -> FilterOptions:
    """Distinct filter values for the catalog UI."""
    # Natural article order: A-09, A-18, … then K-…
    article_num = cast(func.substr(Product.article, 3), Integer)
    articles = list(
        db.scalars(
            select(Product.article)
            .distinct()
            .order_by(Product.series.asc(), article_num.asc(), Product.article.asc())
        ).all()
    )
    colours = sorted(db.scalars(select(Product.colour).distinct()).all())
    sizes = sorted(db.scalars(select(Product.size).distinct()).all())
    leathers = sorted(db.scalars(select(Product.leather).distinct()).all())
    series = sorted(db.scalars(select(Product.series).distinct()).all())
    mrps = sorted(db.scalars(select(Product.mrp).distinct()).all())
    return FilterOptions(
        articles=articles,
        colours=colours,
        sizes=sizes,
        leathers=leathers,
        series=series,
        mrps=mrps,
    )


@router.get("/stats", response_model=CatalogStats)
def get_stats(db: Session = Depends(get_db)) -> CatalogStats:
    """Stats for the common header on every page."""
    return _build_stats(db)


@router.post("/articles", response_model=AddArticleResponse)
def add_article(body: AddArticleRequest, db: Session = Depends(get_db)) -> AddArticleResponse:
    """
    Add a new article and auto-generate barcodes for each colour × size.
    Example: A-72 + BLACK/TAN + sizes 6–11 → A72BK06 … A72TN11
    """
    created, barcodes, skipped = create_article_skus(
        db,
        article=body.article,
        leather=body.leather,
        mrp=body.mrp,
        colours=body.colours,
        sizes=body.sizes,
        added_date=body.added_date,
    )
    # Also refresh on-disk export for barcode software
    try:
        save_catalog_excel(db)
    except Exception:
        pass

    series = created[0].series if created else ""
    return AddArticleResponse(
        success=True,
        message=(
            f"Created {len(created)} SKUs for {created[0].article}. "
            f"Skipped existing: {skipped}."
        ),
        article=created[0].article,
        series=series,
        created_count=len(created),
        skipped_count=skipped,
        barcodes=barcodes,
        products=[ProductOut.model_validate(p) for p in created],
    )


@router.get("/export/excel")
def export_excel(
    article: Optional[str] = Query(
        None,
        description="If set, export only this article's SKUs (e.g. A-72)",
    ),
    db: Session = Depends(get_db),
):
    """
    Download catalog Excel for barcode printing software.

    - No article → full catalog
    - ?article=A-72 → only that article (for new-article barcode print runs)
    """
    try:
        save_catalog_excel(db, article=article)
    except Exception:
        pass

    wb = export_catalog_workbook(db, article=article)
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    if article:
        safe = article.strip().upper().replace("-", "").replace(" ", "") or "Article"
        filename = f"Peiro_Atelier_{safe}_Barcodes_{stamp}.xlsx"
    else:
        filename = f"Peiro_Atelier_Barcodes_{stamp}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/products/{barcode}", response_model=ProductOut)
def get_product_by_barcode(barcode: str, db: Session = Depends(get_db)) -> ProductOut:
    """Lookup a single SKU by barcode (scan-friendly)."""
    product = db.scalar(select(Product).where(Product.barcode == barcode.upper()))
    if product is None:
        product = db.scalar(select(Product).where(Product.barcode == barcode))
    if product is None:
        raise HTTPException(status_code=404, detail=f"Barcode not found: {barcode}")
    return ProductOut.model_validate(product)


@router.patch("/products/{barcode}", response_model=ProductOut)
def update_product(
    barcode: str,
    body: ProductUpdateRequest,
    db: Session = Depends(get_db),
) -> ProductOut:
    """Edit MRP and/or leather for one SKU."""
    product = db.scalar(select(Product).where(Product.barcode == barcode.upper()))
    if product is None:
        product = db.scalar(select(Product).where(Product.barcode == barcode))
    if product is None:
        raise HTTPException(status_code=404, detail=f"Barcode not found: {barcode}")

    changed = False
    if body.mrp is not None:
        product.mrp = int(body.mrp)
        changed = True
    if body.leather is not None and body.leather.strip():
        product.leather = body.leather.strip().upper()
        changed = True
    if not changed:
        raise HTTPException(status_code=400, detail="Nothing to update.")

    db.commit()
    db.refresh(product)
    return ProductOut.model_validate(product)


@router.patch("/articles/{article}/mrp", response_model=dict)
def update_article_mrp(
    article: str,
    body: ArticleMrpUpdateRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Set the same MRP on every SKU of an article."""
    from app.services.product_service import normalize_article

    try:
        art = normalize_article(article)
    except HTTPException:
        art = article.strip().upper()

    products = db.scalars(select(Product).where(Product.article == art)).all()
    if not products:
        raise HTTPException(status_code=404, detail=f"No SKUs for article {art}")

    for p in products:
        p.mrp = int(body.mrp)
    db.commit()
    return {
        "success": True,
        "article": art,
        "mrp": int(body.mrp),
        "updated_count": len(products),
        "message": f"Updated MRP to ₹{body.mrp:,} on {len(products)} SKUs for {art}.",
    }


@router.post("/import", response_model=ImportResult)
def reimport_catalog(
    force: bool = Query(
        False,
        description="If true, import even when catalog already has rows (skips existing barcodes)",
    ),
    db: Session = Depends(get_db),
) -> ImportResult:
    """Manually re-run Excel import (safe: never overwrites existing barcodes)."""
    return import_excel(db, only_if_empty=not force)
