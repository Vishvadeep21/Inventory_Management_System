"""Pydantic schemas for API request/response."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProductOut(BaseModel):
    """Single product / SKU as returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    barcode: str
    article: str
    colour: str
    size: int
    mrp: int
    leather: str
    mfg_mm_yy: Optional[str] = None
    stock: int
    series: str
    created_at: datetime
    updated_at: datetime


class CatalogStats(BaseModel):
    """High-level catalog numbers for the UI header."""

    total_skus: int
    total_articles: int
    total_stock: int
    total_mrp_value: int
    series_a_count: int
    series_k_count: int
    zero_stock_count: int
    low_stock_count: int = 0


class ProductListResponse(BaseModel):
    """Paginated product list with summary stats."""

    total: int
    page: int
    page_size: int
    items: list[ProductOut]
    stats: CatalogStats


class FilterOptions(BaseModel):
    """Distinct values for filter dropdowns."""

    articles: list[str]
    colours: list[str]
    sizes: list[int]
    leathers: list[str]
    series: list[str]
    mrps: list[int]


class ImportResult(BaseModel):
    """Result of seeding/importing the Excel catalog."""

    success: bool
    message: str
    rows_imported: int = 0
    rows_skipped: int = 0
    source_file: str = ""


class HealthResponse(BaseModel):
    """App health + seed status."""

    status: str = "ok"
    app: str
    version: str
    database_ready: bool
    product_count: int
    excel_found: bool


# --- Stock ---


class StockInRequest(BaseModel):
    """Factory production stock in."""

    barcode: str = Field(..., min_length=1, examples=["A09BK08"])
    quantity: int = Field(..., ge=1, examples=[10])
    movement_date: Optional[str] = Field(
        None, description="YYYY-MM-DD", examples=["2026-07-28"]
    )


class StockOutRequest(BaseModel):
    """Sale / stock out."""

    barcode: str = Field(..., min_length=1, examples=["A09BK08"])
    quantity: int = Field(..., ge=1, examples=[1])
    movement_date: Optional[str] = Field(
        None, description="YYYY-MM-DD", examples=["2026-07-28"]
    )


class StockAdjustRequest(BaseModel):
    """Manual stock adjustment."""

    barcode: str = Field(..., min_length=1)
    quantity: int = Field(..., ge=1)
    direction: Literal["in", "out"]
    movement_date: Optional[str] = None
    note: Optional[str] = None


class StockReturnRequest(BaseModel):
    """Sales return — put pairs back into stock."""

    barcode: str = Field(..., min_length=1)
    quantity: int = Field(..., ge=1)
    movement_date: Optional[str] = None
    note: Optional[str] = None


class SizeQty(BaseModel):
    size: int = Field(..., ge=1, le=20)
    quantity: int = Field(..., ge=0)


class BulkStockInRequest(BaseModel):
    """
    Factory size-run stock in for one article + colour.
    Provide qty per size, or uniform_qty for every size that exists.
    """

    article: str = Field(..., min_length=2, examples=["A-09"])
    colour: str = Field(..., min_length=2, examples=["BLACK"])
    movement_date: Optional[str] = None
    sizes: list[SizeQty] = Field(default_factory=list)
    uniform_qty: Optional[int] = Field(
        None, ge=0, description="If set, apply this qty to every size for the colour"
    )


class BulkStockInLine(BaseModel):
    barcode: str
    size: int
    quantity: int
    stock_after: int


class BulkStockInResponse(BaseModel):
    success: bool
    message: str
    article: str
    colour: str
    total_pairs: int
    lines: list[BulkStockInLine]


class ProductUpdateRequest(BaseModel):
    """Update editable fields on a single SKU."""

    mrp: Optional[int] = Field(None, ge=1)
    leather: Optional[str] = Field(None, min_length=1)


class ArticleMrpUpdateRequest(BaseModel):
    """Update MRP for all SKUs of an article."""

    mrp: int = Field(..., ge=1)


class MovementOut(BaseModel):
    """One stock movement row."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    barcode: str
    movement_type: str
    direction: str
    quantity: int
    stock_before: int
    stock_after: int
    unit_mrp: int
    movement_date: Optional[str] = None
    reference: Optional[str] = None
    note: Optional[str] = None
    performed_by: Optional[str] = None
    created_at: datetime
    article: Optional[str] = None
    colour: Optional[str] = None
    size: Optional[int] = None


class StockActionResponse(BaseModel):
    """Result of a stock in/out action."""

    success: bool
    message: str
    product: ProductOut
    movement: MovementOut


class MovementListResponse(BaseModel):
    """Paginated movement history."""

    total: int
    page: int
    page_size: int
    items: list[MovementOut]


class LowStockResponse(BaseModel):
    """SKUs at or below the reorder threshold (and above zero)."""

    threshold: int
    count: int
    items: list[ProductOut]


# --- Milestone 3: new article + export ---


class AddArticleRequest(BaseModel):
    """
    Create a new article and auto-generate barcode SKUs
    for every colour × size combination.
    """

    article: str = Field(..., min_length=2, examples=["A-72", "K-12"])
    leather: str = Field(..., min_length=2, examples=["NUBUCK", "SYNTHETIC"])
    mrp: int = Field(..., ge=1, examples=[2799])
    colours: list[str] = Field(
        ..., min_length=1, examples=[["BLACK", "TAN", "BROWN"]]
    )
    sizes: list[int] = Field(
        default_factory=lambda: [6, 7, 8, 9, 10, 11],
        examples=[[6, 7, 8, 9, 10, 11]],
    )
    # Catalogue date (defaults to today on the UI); stored as MFG_MM_YY (MM/YY)
    added_date: Optional[str] = Field(
        None,
        description="YYYY-MM-DD — date the article was added to catalogue",
        examples=["2026-07-28"],
    )


class AddArticleResponse(BaseModel):
    """Result of auto-generating barcodes for a new article."""

    success: bool
    message: str
    article: str
    series: str
    created_count: int
    skipped_count: int
    barcodes: list[str]
    products: list[ProductOut]
