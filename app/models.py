"""SQLAlchemy models for Peiro Atelier inventory."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Product(Base):
    """One row per sellable SKU (barcode level)."""

    __tablename__ = "products"
    __table_args__ = (UniqueConstraint("barcode", name="uq_products_barcode"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    barcode: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    article: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    colour: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    size: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    mrp: Mapped[int] = mapped_column(Integer, nullable=False)
    leather: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    mfg_mm_yy: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    series: Mapped[str] = mapped_column(String(8), nullable=False, index=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    movements: Mapped[list["StockMovement"]] = relationship(
        "StockMovement", back_populates="product", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Product {self.barcode} stock={self.stock}>"


class StockMovement(Base):
    """
    Audit log for every stock change.

    Types: production | sale | adjustment
    """

    __tablename__ = "stock_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    product_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    barcode: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    movement_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(8), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    stock_before: Mapped[int] = mapped_column(Integer, nullable=False)
    stock_after: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_mrp: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Business date chosen by user (YYYY-MM-DD)
    movement_date: Mapped[Optional[str]] = mapped_column(String(16), nullable=True, index=True)
    reference: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    performed_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    product: Mapped["Product"] = relationship("Product", back_populates="movements")

    def __repr__(self) -> str:
        return (
            f"<StockMovement {self.movement_type} {self.direction} "
            f"{self.barcode} qty={self.quantity}>"
        )
