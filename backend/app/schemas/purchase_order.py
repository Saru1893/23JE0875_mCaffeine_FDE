from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class LineItemIn(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    description: str = Field(min_length=1, max_length=500)
    quantity: Decimal = Field(gt=0)
    unit_price: Decimal = Field(gt=0)
    line_total: Decimal = Field(ge=0)


class LineItemOut(LineItemIn):
    id: int

    model_config = {"from_attributes": True}


class PurchaseOrderCreate(BaseModel):
    po_number: str = Field(min_length=1, max_length=64)
    po_date: date
    vendor_name: str = Field(min_length=1, max_length=255)
    vendor_address: Optional[str] = Field(default=None, max_length=1000)
    document_total: Decimal = Field(gt=0)
    line_items: list[LineItemIn] = Field(default_factory=list)
    pdf_storage_path: Optional[str] = None
    extraction_method: Optional[str] = None


class PurchaseOrderUpdate(BaseModel):
    po_number: Optional[str] = Field(default=None, min_length=1, max_length=64)
    po_date: Optional[date] = None
    vendor_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    vendor_address: Optional[str] = Field(default=None, max_length=1000)
    document_total: Optional[Decimal] = Field(default=None, gt=0)
    line_items: Optional[list[LineItemIn]] = None


class ValidationIssue(BaseModel):
    field: str
    message: str
    severity: str = "error"  # error | warning


class PurchaseOrderOut(BaseModel):
    id: int
    po_number: str
    po_date: date
    vendor_name: str
    vendor_address: Optional[str]
    document_total: Decimal
    calculated_total: Optional[Decimal]
    totals_match: Optional[bool]
    status: str
    creator_id: int
    creator_username: Optional[str] = None
    pdf_storage_path: Optional[str]
    extraction_method: Optional[str]
    line_items: list[LineItemOut] = Field(default_factory=list)
    validation: list[ValidationIssue] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ApproveRequest(BaseModel):
    pass


class RejectRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason")
    @classmethod
    def reason_not_blank(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Rejection reason must be non-empty")
        return v.strip()


class HistoryOut(BaseModel):
    id: int
    purchase_order_id: int
    user_id: int
    username: Optional[str] = None
    action: str
    previous_status: Optional[str]
    new_status: str
    remark: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class ExtractedLineItemOut(BaseModel):
    sku: str
    description: str
    quantity: str
    unit_price: str
    line_total: str


class ExtractedPO(BaseModel):
    po_number: Optional[str] = None
    po_date: Optional[str] = None
    vendor_name: Optional[str] = None
    vendor_address: Optional[str] = None
    document_total: Optional[str] = None
    line_items: list[ExtractedLineItemOut] = Field(default_factory=list)


class UploadResult(BaseModel):
    """Returned by POST /purchase-orders/upload. The PO is created afterwards
    via POST /purchase-orders using pdf_storage_path + extracted fields."""
    readable: bool
    message: Optional[str] = None
    extraction_method: str
    pdf_storage_path: str
    extracted: ExtractedPO
