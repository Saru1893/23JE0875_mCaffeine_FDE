import enum

from sqlalchemy import (
    Column, Integer, String, Date, DateTime, Numeric, Boolean,
    ForeignKey, UniqueConstraint, Index, func,
)
from sqlalchemy.orm import relationship

from app.database import Base


class POStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, index=True)
    po_number = Column(String(64), nullable=False, unique=True, index=True)
    po_date = Column(Date, nullable=False)
    vendor_name = Column(String(255), nullable=False)
    vendor_address = Column(String(1000), nullable=True)
    document_total = Column(Numeric(14, 2), nullable=False)
    calculated_total = Column(Numeric(14, 2), nullable=True)
    totals_match = Column(Boolean, nullable=True)
    status = Column(String(16), nullable=False, default=POStatus.DRAFT.value, index=True)
    creator_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    pdf_storage_path = Column(String(512), nullable=True)
    extraction_method = Column(String(32), nullable=True)  # text_layer | manual | none
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    creator = relationship("User", lazy="joined")
    line_items = relationship(
        "LineItem", back_populates="purchase_order",
        cascade="all, delete-orphan", order_by="LineItem.id",
    )
    history = relationship(
        "ActionHistory", back_populates="purchase_order",
        cascade="all, delete-orphan", order_by="ActionHistory.id",
    )


class LineItem(Base):
    __tablename__ = "line_items"

    id = Column(Integer, primary_key=True, index=True)
    purchase_order_id = Column(
        Integer, ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku = Column(String(64), nullable=False)
    description = Column(String(500), nullable=False)
    quantity = Column(Numeric(14, 3), nullable=False)
    unit_price = Column(Numeric(14, 2), nullable=False)
    line_total = Column(Numeric(14, 2), nullable=False)

    purchase_order = relationship("PurchaseOrder", back_populates="line_items")


class ActionHistory(Base):
    """Append-only audit trail. No update/delete endpoints exist for this table."""
    __tablename__ = "action_history"

    id = Column(Integer, primary_key=True, index=True)
    purchase_order_id = Column(
        Integer, ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    action = Column(String(32), nullable=False)  # CREATED|SUBMITTED|APPROVED|REJECTED|RESUBMITTED|UPDATED
    previous_status = Column(String(16), nullable=True)
    new_status = Column(String(16), nullable=False)
    remark = Column(String(1000), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    purchase_order = relationship("PurchaseOrder", back_populates="history")
    user = relationship("User", lazy="joined")


# Indexes required by the brief
Index("ix_po_creator_status", PurchaseOrder.creator_id, PurchaseOrder.status)
Index("ix_history_po_created", ActionHistory.purchase_order_id, ActionHistory.created_at)
