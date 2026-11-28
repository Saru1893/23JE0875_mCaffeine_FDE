"""Deterministic PDF text extraction with PyMuPDF (no LLM).

Handles the PEP Brands PO layouts:
- Header labels: "PO Number", "PO No.", "P.O. #", "Order No.", "Purchase Order No."
- Dates: DD-MM-YYYY, DD/MM/YYYY, DD.MM.YYYY, "15 Nov 2026", ISO
- Money: ₹1,24,500.00 / Rs. 124500 / INR 1,24,500 / 124,500
- Line items where each field is on its own line and descriptions may wrap
  (the continuation line can appear AFTER the numeric fields).
"""
import io
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

import pymupdf

from app.utils.dates import parse_date
from app.utils.money import parse_money

MAX_TEXT_LEN = 200_000

# A "readable" PDF must have mostly printable characters and look like a PO.
_PRINTABLE = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    " \t\n\r.,:;#%()[]{}<>/\\|@_+-=*&^$!?'\"₹"
)


@dataclass
class ExtractedLineItem:
    sku: str
    description: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal


@dataclass
class ExtractionResult:
    readable: bool
    message: Optional[str]
    po_number: Optional[str] = None
    po_date: Optional[str] = None       # ISO YYYY-MM-DD
    vendor_name: Optional[str] = None
    vendor_address: Optional[str] = None
    document_total: Optional[str] = None  # decimal string
    line_items: list[ExtractedLineItem] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _pdf_text(data: bytes) -> str:
    doc = pymupdf.open(stream=data, filetype="pdf")
    try:
        parts = []
        for page in doc:
            parts.append(page.get_text("text"))
        return "\n".join(parts)[:MAX_TEXT_LEN]
    finally:
        doc.close()


def _printable_ratio(text: str) -> float:
    if not text:
        return 0.0
    # Mojibake/garbled layers score low: few letters, digits, spaces, common punct
    good = sum(
        1 for c in text
        if c.isalnum() or c.isspace() or c in ".,:;#%()[]{}<>/\\|@_+-=*&^$!?'\"₹"
    )
    return good / len(text)


# ---------------------------------------------------------------------------
# Field extraction
# ---------------------------------------------------------------------------

_PO_NUM_RE = re.compile(
    r"(?:purchase\s+order\s*(?:no\.?|number|#)|po\s*(?:number|no\.?|#)|"
    r"p\.?\s*o\.?\s*#|order\s*(?:no\.?|number))\s*[:.\-]?\s*([A-Za-z0-9][A-Za-z0-9\-_/.]*)",
    re.IGNORECASE,
)
_LABEL_WORDS = {"po", "order", "number", "no", "nr"}
_DATE_LABEL_RE = re.compile(
    r"(?:po\s*date|order\s*date|date)\s*[:.\-]?\s*(.+)", re.IGNORECASE
)
_VENDOR_RE = re.compile(r"vendor\s*[:.\-]?\s*(.*)", re.IGNORECASE)
_TOTAL_RE = re.compile(
    r"(?:po\s*total|grand\s*total|total\s*(?:amount|payable)?)\s*[:.\-]?\s*(.*)",
    re.IGNORECASE,
)

# Lines that terminate the vendor-address block
_ADDR_STOP_RE = re.compile(
    r"^(delivery|payment|terms|sku|description|qty|quantity|unit\s*price|amount|"
    r"po\s*total|grand\s*total|total|authorised|authorized|e\s*&|gstin|pan)\b",
    re.IGNORECASE,
)

_SKU_RE = re.compile(r"^[A-Za-z]{1,6}-\d{1,6}[A-Za-z0-9\-]*$")
_INT_RE = re.compile(r"^\d{1,3}(,\d{2,3})*$|^\d+$")
_MONEY_HINT_RE = re.compile(r"[₹$€£]|rs\.?|inr|,|\.\d{2}\b", re.IGNORECASE)


def _is_qty_line(s: str) -> bool:
    return bool(re.fullmatch(r"\d{1,9}", s.strip()))


_MONEY_VALUE_RE = re.compile(r"-?\d{1,3}(?:,\d{2,3})*(?:\.\d{1,2})?|-?\d+(?:\.\d{1,2})?")
_CURRENCY_RE = re.compile(r"[₹$€£]|rs\.?|inr", re.IGNORECASE)


def _is_money_line(s: str) -> bool:
    """True only when the WHOLE line is a money expression.
    Requires a currency symbol, comma or decimal point so that plain integers
    (quantities) and text containing digits (descriptions) are not matched."""
    t = s.strip()
    if not t:
        return False
    has_hint = bool(_CURRENCY_RE.search(t)) or "," in t or re.search(r"\.\d", t)
    if not has_hint:
        return False
    t = _CURRENCY_RE.sub("", t).strip()
    return bool(_MONEY_VALUE_RE.fullmatch(t))


def _extract_header(lines: list[str], text: str) -> dict:
    out = {}

    # PO number — search raw text first (label and value may share a line)
    m = _PO_NUM_RE.search(text)
    if m:
        val = m.group(1).strip().rstrip(".")
        # Guard against matching the label itself when value is on next line
        if val and not re.fullmatch(r"(number|no\.?|#)", val, re.IGNORECASE):
            out["po_number"] = val

    # Date — find the label line, then parse a date from it or following text
    for i, ln in enumerate(lines):
        m = _DATE_LABEL_RE.search(ln)
        if m:
            candidate = m.group(1).strip()
            d = parse_date(candidate)
            if d is None and i + 1 < len(lines):
                d = parse_date(lines[i + 1])
            if d:
                out["po_date"] = d.isoformat()
            break

    # Vendor — name on the label line, address on following lines
    for i, ln in enumerate(lines):
        m = _VENDOR_RE.search(ln)
        if m:
            name = m.group(1).strip()
            if name:
                out["vendor_name"] = name
            addr_lines = []
            for j in range(i + 1, min(i + 6, len(lines))):
                nxt = lines[j].strip()
                if not nxt or _ADDR_STOP_RE.match(nxt):
                    break
                addr_lines.append(nxt)
            if addr_lines:
                out["vendor_address"] = ", ".join(addr_lines)
            break

    # Total — "PO TOTAL :" may have the amount on the next line
    for i, ln in enumerate(lines):
        if re.search(r"\b(?:po\s*total|grand\s*total)\b", ln, re.IGNORECASE):
            m = _TOTAL_RE.search(ln)
            candidate = (m.group(1).strip() if m else "")
            total = parse_money(candidate) if candidate else None
            if total is None and i + 1 < len(lines):
                total = parse_money(lines[i + 1])
            if total is not None:
                out["document_total"] = str(total)
            break

    return out


def _extract_line_items(lines: list[str]) -> list[ExtractedLineItem]:
    items: list[ExtractedLineItem] = []
    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i].strip()
        if not _SKU_RE.match(ln):
            i += 1
            continue
        sku = ln
        i += 1
        desc_parts: list[str] = []
        # Description lines: non-numeric text until qty line
        while i < n:
            cur = lines[i].strip()
            if _is_qty_line(cur):
                break
            if _is_money_line(cur) or _SKU_RE.match(cur):
                break
            if cur:
                desc_parts.append(cur)
            i += 1
        if i >= n or not _is_qty_line(lines[i].strip()):
            continue  # malformed row; skip
        qty = Decimal(lines[i].strip())
        i += 1
        if i >= n or not _is_money_line(lines[i].strip()):
            continue
        unit_price = parse_money(lines[i].strip())
        i += 1
        if i >= n or not _is_money_line(lines[i].strip()):
            continue
        line_total = parse_money(lines[i].strip())
        i += 1
        # Wrapped description continuation may appear AFTER the numbers
        while i < n:
            cur = lines[i].strip()
            if not cur:
                i += 1
                continue
            if _SKU_RE.match(cur) or _is_qty_line(cur) or _is_money_line(cur):
                break
            if re.match(r"^(po\s*total|grand\s*total|terms|authorised|authorized)\b", cur, re.IGNORECASE):
                break
            desc_parts.append(cur)
            i += 1
        items.append(ExtractedLineItem(
            sku=sku,
            description=" ".join(desc_parts).strip() or sku,
            quantity=qty,
            unit_price=unit_price,
            line_total=line_total,
        ))
    return items


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_po_pdf(data: bytes) -> ExtractionResult:
    """Extract header fields and line items from a digital PO PDF."""
    try:
        text = _pdf_text(data)
    except Exception:
        return ExtractionResult(readable=False, message="File is not a valid PDF.")

    if not text or len(text.strip()) < 20:
        return ExtractionResult(
            readable=False,
            message="This PDF has no readable text layer (it may be a scan). "
                    "Please enter the PO details manually.",
        )

    ratio = _printable_ratio(text)
    lines = [l.strip() for l in text.splitlines() if l.strip()]

    header = _extract_header(lines, text)
    items = _extract_line_items(lines)

    # A readable PO should yield at least a PO number or a total; garbled text
    # layers produce mojibake that fails the printable-ratio check or yields
    # nothing parseable.
    looks_like_po = bool(header.get("po_number") or header.get("document_total"))
    if ratio < 0.80 or not looks_like_po:
        return ExtractionResult(
            readable=False,
            message="The text layer of this PDF appears garbled or unreadable. "
                    "Automatic reading is unavailable — please enter the details manually.",
        )

    return ExtractionResult(
        readable=True,
        message=None,
        po_number=header.get("po_number"),
        po_date=header.get("po_date"),
        vendor_name=header.get("vendor_name"),
        vendor_address=header.get("vendor_address"),
        document_total=header.get("document_total"),
        line_items=items,
    )
