"""Purchase order API. Every permission rule is enforced here on the server."""
import logging
from decimal import Decimal
from typing import Optional

from fastapi import (
    APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status,
)
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user, require_approver
from app.models import ActionHistory, LineItem, POStatus, PurchaseOrder, User
from app.schemas.purchase_order import (
    ApproveRequest, HistoryOut, LineItemIn, LineItemOut, PurchaseOrderCreate,
    PurchaseOrderOut, PurchaseOrderUpdate, RejectRequest, UploadResult,
    ValidationIssue,
)
from app.services import storage
from app.services.pdf_extractor import extract_po_pdf
from app.services.validation import has_errors, run_checks
from app.config import settings

logger = logging.getLogger("pep.po")
router = APIRouter(prefix="/purchase-orders", tags=["purchase-orders"])

TOLERANCE = Decimal("1.00")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _dec(v) -> Optional[Decimal]:
    if v is None:
        return None
    try:
        return Decimal(str(v))
    except Exception:
        return None


def _calc_totals(po: PurchaseOrder):
    calc = sum((_dec(li.line_total) or Decimal("0") for li in po.line_items), Decimal("0"))
    po.calculated_total = calc.quantize(Decimal("0.01"))
    doc = _dec(po.document_total)
    po.totals_match = (abs(calc - doc) <= TOLERANCE) if doc is not None else None


def _po_out(po: PurchaseOrder, db: Session) -> PurchaseOrderOut:
    issues = run_checks(
        po_number=po.po_number, po_date=po.po_date, vendor_name=po.vendor_name,
        document_total=po.document_total, line_items=po.line_items,
    )
    data = {
        "id": po.id, "po_number": po.po_number, "po_date": po.po_date,
        "vendor_name": po.vendor_name, "vendor_address": po.vendor_address,
        "document_total": po.document_total, "calculated_total": po.calculated_total,
        "totals_match": po.totals_match, "status": po.status,
        "creator_id": po.creator_id,
        "creator_username": po.creator.username if po.creator else None,
        "pdf_storage_path": po.pdf_storage_path,
        "extraction_method": po.extraction_method,
        "line_items": [LineItemOut.model_validate(li) for li in po.line_items],
        "validation": issues,
        "created_at": po.created_at, "updated_at": po.updated_at,
    }
    return PurchaseOrderOut(**data)


def _get_po(db: Session, po_id: int) -> PurchaseOrder:
    po = db.get(PurchaseOrder, po_id)
    if po is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Purchase order not found")
    return po


def _can_view(user: User, po: PurchaseOrder) -> bool:
    """Owner always; approvers may view any PO (oversight). Others: 404 (no leak)."""
    return po.creator_id == user.id or user.is_approver()


def _assert_view(user: User, po: PurchaseOrder):
    if not _can_view(user, po):
        # 404 rather than 403 so creators cannot probe other creators' PO ids
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Purchase order not found")


def _assert_owner_editable(user: User, po: PurchaseOrder):
    """Edit rights: owner only, and only while DRAFT or REJECTED."""
    if po.creator_id != user.id:
        if user.is_approver():
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Approvers cannot edit PO contents")
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Purchase order not found")
    if po.status in (POStatus.SUBMITTED.value, POStatus.APPROVED.value):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Cannot edit a {po.status} purchase order",
        )


def _check_duplicate(db: Session, po_number: str, exclude_id: Optional[int] = None):
    q = db.query(PurchaseOrder.id).filter(PurchaseOrder.po_number == po_number)
    if exclude_id is not None:
        q = q.filter(PurchaseOrder.id != exclude_id)
    if q.first() is not None:
        # Deliberately generic: never reveal whose PO it is or its contents
        raise HTTPException(status.HTTP_409_CONFLICT, "PO number already exists")


def _add_history(db: Session, po: PurchaseOrder, user: User, action: str,
                 prev: Optional[str], new: str, remark: Optional[str] = None):
    db.add(ActionHistory(
        purchase_order_id=po.id, user_id=user.id, action=action,
        previous_status=prev, new_status=new, remark=remark,
    ))


def _apply_line_items(po: PurchaseOrder, items: list[LineItemIn]):
    po.line_items.clear()
    for li in items:
        po.line_items.append(LineItem(
            sku=li.sku.strip(), description=li.description.strip(),
            quantity=li.quantity, unit_price=li.unit_price, line_total=li.line_total,
        ))


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("", response_model=PurchaseOrderOut, status_code=status.HTTP_201_CREATED)
def create_po(payload: PurchaseOrderCreate, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    _check_duplicate(db, payload.po_number)
    po = PurchaseOrder(
        po_number=payload.po_number.strip(),
        po_date=payload.po_date,
        vendor_name=payload.vendor_name.strip(),
        vendor_address=payload.vendor_address,
        document_total=payload.document_total,
        status=POStatus.DRAFT.value,
        creator_id=user.id,
        pdf_storage_path=payload.pdf_storage_path,
        extraction_method=payload.extraction_method or ("text_layer" if payload.pdf_storage_path else "manual"),
    )
    _apply_line_items(po, payload.line_items)
    _calc_totals(po)
    db.add(po)
    try:
        db.flush()  # get po.id for history
        _add_history(db, po, user, "CREATED", None, POStatus.DRAFT.value)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "PO number already exists")
    db.refresh(po)
    logger.info("PO %s created by user %s", po.po_number, user.username)
    return _po_out(po, db)


@router.get("", response_model=list[PurchaseOrderOut])
def list_pos(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(PurchaseOrder)
    if user.is_approver():
        pass  # approvers see all POs for oversight
    else:
        q = q.filter(PurchaseOrder.creator_id == user.id)
    if status_filter:
        q = q.filter(PurchaseOrder.status == status_filter.upper())
    pos = q.order_by(PurchaseOrder.created_at.desc()).all()
    return [_po_out(po, db) for po in pos]


@router.get("/{po_id}", response_model=PurchaseOrderOut)
def get_po(po_id: int, db: Session = Depends(get_db),
           user: User = Depends(get_current_user)):
    po = _get_po(db, po_id)
    _assert_view(user, po)
    return _po_out(po, db)


@router.put("/{po_id}", response_model=PurchaseOrderOut)
def update_po(po_id: int, payload: PurchaseOrderUpdate, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    po = _get_po(db, po_id)
    _assert_owner_editable(user, po)

    data = payload.model_dump(exclude_unset=True)
    if "po_number" in data and data["po_number"]:
        _check_duplicate(db, data["po_number"].strip(), exclude_id=po.id)
        po.po_number = data["po_number"].strip()
    for f in ("po_date", "vendor_name", "vendor_address", "document_total"):
        if f in data and data[f] is not None:
            setattr(po, f, data[f])
    if "line_items" in data and payload.line_items is not None:
        _apply_line_items(po, payload.line_items)
    _calc_totals(po)

    _add_history(db, po, user, "UPDATED", po.status, po.status)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "PO number already exists")
    db.refresh(po)
    return _po_out(po, db)


@router.post("/{po_id}/submit", response_model=PurchaseOrderOut)
def submit_po(po_id: int, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    po = _get_po(db, po_id)
    if po.creator_id != user.id:
        if user.is_approver():
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the creator can submit this PO")
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Purchase order not found")
    if po.status not in (POStatus.DRAFT.value, POStatus.REJECTED.value):
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot submit a {po.status} purchase order")

    # Re-run ALL financial checks server-side — never trust the browser
    issues = run_checks(
        po_number=po.po_number, po_date=po.po_date, vendor_name=po.vendor_name,
        document_total=po.document_total, line_items=po.line_items,
    )
    if has_errors(issues):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail={
            "message": "Validation failed",
            "issues": [i.model_dump() for i in issues],
        })
    # Friendly duplicate check before submit (DB unique constraint is the backstop)
    _check_duplicate(db, po.po_number, exclude_id=po.id)

    prev = po.status
    resubmitted = prev == POStatus.REJECTED.value
    po.status = POStatus.SUBMITTED.value
    action = "RESUBMITTED" if resubmitted else "SUBMITTED"
    _add_history(db, po, user, action, prev, POStatus.SUBMITTED.value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "PO number already exists")
    db.refresh(po)
    logger.info("PO %s %s by user %s", po.po_number, action, user.username)
    return _po_out(po, db)


@router.post("/{po_id}/approve", response_model=PurchaseOrderOut)
def approve_po(po_id: int, payload: ApproveRequest, db: Session = Depends(get_db),
               user: User = Depends(require_approver)):
    po = _get_po(db, po_id)
    if po.creator_id == user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You cannot approve a purchase order you created",
        )
    # Atomic transition: only succeeds while status is still SUBMITTED
    updated = db.query(PurchaseOrder).filter(
        PurchaseOrder.id == po.id,
        PurchaseOrder.status == POStatus.SUBMITTED.value,
    ).update({"status": POStatus.APPROVED.value, "updated_at": func.now()})
    if updated == 0:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot approve a {po.status} purchase order")
    _add_history(db, po, user, "APPROVED", POStatus.SUBMITTED.value, POStatus.APPROVED.value)
    db.commit()
    db.refresh(po)
    logger.info("PO %s approved by user %s", po.po_number, user.username)
    return _po_out(po, db)


@router.post("/{po_id}/reject", response_model=PurchaseOrderOut)
def reject_po(po_id: int, payload: RejectRequest, db: Session = Depends(get_db),
              user: User = Depends(require_approver)):
    reason = payload.reason.strip()
    if not reason:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Rejection reason is required")
    po = _get_po(db, po_id)
    if po.creator_id == user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You cannot reject a purchase order you created",
        )
    updated = db.query(PurchaseOrder).filter(
        PurchaseOrder.id == po.id,
        PurchaseOrder.status == POStatus.SUBMITTED.value,
    ).update({"status": POStatus.REJECTED.value, "updated_at": func.now()})
    if updated == 0:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, f"Cannot reject a {po.status} purchase order")
    _add_history(db, po, user, "REJECTED", POStatus.SUBMITTED.value,
                 POStatus.REJECTED.value, remark=reason)
    db.commit()
    db.refresh(po)
    logger.info("PO %s rejected by user %s: %s", po.po_number, user.username, reason)
    return _po_out(po, db)


@router.get("/{po_id}/history", response_model=list[HistoryOut])
def get_history(po_id: int, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    po = _get_po(db, po_id)
    _assert_view(user, po)
    rows = db.query(ActionHistory).filter(
        ActionHistory.purchase_order_id == po.id
    ).order_by(ActionHistory.created_at.asc(), ActionHistory.id.asc()).all()
    return [
        HistoryOut(
            id=h.id, purchase_order_id=h.purchase_order_id, user_id=h.user_id,
            username=h.user.username if h.user else None,
            action=h.action, previous_status=h.previous_status,
            new_status=h.new_status, remark=h.remark, created_at=h.created_at,
        )
        for h in rows
    ]


@router.get("/{po_id}/pdf")
def get_pdf(po_id: int, db: Session = Depends(get_db),
            user: User = Depends(get_current_user)):
    po = _get_po(db, po_id)
    _assert_view(user, po)
    if not po.pdf_storage_path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No PDF attached to this PO")
    try:
        data = storage.read_pdf(po.pdf_storage_path)
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "PDF file not found in storage")
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to read PDF for PO %s: %s", po_id, exc)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Could not retrieve PDF from storage")
    return Response(content=data, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{po.po_number}.pdf"'})


@router.post("/upload", response_model=UploadResult, status_code=status.HTTP_201_CREATED)
async def upload_po_pdf(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Upload a PO PDF: validate, extract (L1+L2), store in object storage.
    Returns extracted fields + storage path; the PO itself is created when the
    creator reviews and saves the form (POST /purchase-orders)."""
    filename = file.filename or "po.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only PDF files are accepted")
    data = await file.read()
    if len(data) > settings.max_pdf_size_bytes:
        raise HTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            f"File exceeds the {settings.max_pdf_size_mb} MB limit",
        )
    if len(data) < 100:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is empty or not a valid PDF")

    result = extract_po_pdf(data)
    storage_path = storage.save_pdf(data, filename)
    logger.info("PDF uploaded by %s: readable=%s method-items=%d",
                user.username, result.readable, len(result.line_items))

    # Build a lightweight PO-shaped payload for the review form (not persisted)
    extracted = {
        "po_number": result.po_number,
        "po_date": result.po_date,
        "vendor_name": result.vendor_name,
        "vendor_address": result.vendor_address,
        "document_total": result.document_total,
        "line_items": [
            {
                "sku": li.sku, "description": li.description,
                "quantity": str(li.quantity), "unit_price": str(li.unit_price),
                "line_total": str(li.line_total),
            }
            for li in result.line_items
        ],
    }
    return UploadResult(
        readable=result.readable,
        message=result.message,
        extraction_method="text_layer" if result.readable else "manual",
        pdf_storage_path=storage_path,
        extracted=extracted,
    )
