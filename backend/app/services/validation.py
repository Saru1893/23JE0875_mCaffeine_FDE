"""Server-side financial validation. Runs on every submit — never trusts the browser."""
from decimal import Decimal
from typing import Iterable

from app.schemas.purchase_order import ValidationIssue

TOLERANCE = Decimal("1.00")  # ₹1


def _dec(v) -> Decimal | None:
    if v is None:
        return None
    try:
        return Decimal(str(v))
    except Exception:
        return None


def run_checks(
    *,
    po_number: str | None,
    po_date,
    vendor_name: str | None,
    document_total,
    line_items: Iterable,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    # 1. Required fields
    if not po_number or not str(po_number).strip():
        issues.append(ValidationIssue(field="po_number", message="PO number is required"))
    if po_date is None:
        issues.append(ValidationIssue(field="po_date", message="PO date is required"))
    if not vendor_name or not str(vendor_name).strip():
        issues.append(ValidationIssue(field="vendor_name", message="Vendor name is required"))
    doc_total = _dec(document_total)
    if doc_total is None:
        issues.append(ValidationIssue(field="document_total", message="PO total is required and must be a number"))

    items = list(line_items or [])

    # 2/3/4. Line-item maths
    if not items:
        issues.append(ValidationIssue(
            field="line_items",
            message="Line items not checked",
            severity="warning",
        ))
    else:
        calc_sum = Decimal("0")
        for idx, li in enumerate(items):
            qty = _dec(getattr(li, "quantity", None))
            price = _dec(getattr(li, "unit_price", None))
            total = _dec(getattr(li, "line_total", None))
            prefix = f"line_items[{idx}]"
            if qty is None or qty <= 0:
                issues.append(ValidationIssue(field=f"{prefix}.quantity", message="Quantity must be positive"))
            if price is None or price <= 0:
                issues.append(ValidationIssue(field=f"{prefix}.unit_price", message="Unit price must be positive"))
            if qty is not None and price is not None and total is not None:
                expected = (qty * price).quantize(Decimal("0.01"))
                if abs(expected - total) > TOLERANCE:
                    issues.append(ValidationIssue(
                        field=f"{prefix}.line_total",
                        message=f"Quantity × unit price ({expected}) does not match line total ({total})",
                    ))
                calc_sum += total
        # 5. PO maths: sum of lines vs document total
        if doc_total is not None and abs(calc_sum - doc_total) > TOLERANCE:
            issues.append(ValidationIssue(
                field="document_total",
                message=f"Sum of line totals ({calc_sum}) does not match PO total ({doc_total})",
            ))

    return issues


def has_errors(issues: list[ValidationIssue]) -> bool:
    return any(i.severity == "error" for i in issues)
