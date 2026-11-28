"""Money parsing: handles ₹1,24,500.00, Rs. 124500, INR 1,24,500, 124,500.
All money is handled as Decimal — never float."""
import re
from decimal import Decimal, InvalidOperation

_MONEY_RE = re.compile(
    r"(?:₹|rs\.?|inr)?\s*([0-9]{1,3}(?:,[0-9]{2,3})*(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)",
    re.IGNORECASE,
)


def parse_money(text: str) -> Decimal | None:
    """Extract the first monetary-looking number from text. Returns Decimal or None."""
    if text is None:
        return None
    m = _MONEY_RE.search(str(text))
    if not m:
        return None
    raw = m.group(1).replace(",", "")
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def to_decimal(value) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return None


def money_str(value) -> str:
    """Format Decimal as Indian-style string for display."""
    if value is None:
        return ""
    d = Decimal(str(value))
    sign = "-" if d < 0 else ""
    d = abs(d)
    int_part, _, frac = f"{d:.2f}".partition(".")
    # Indian grouping: last 3 digits, then groups of 2
    if len(int_part) > 3:
        head, tail = int_part[:-3], int_part[-3:]
        groups = []
        while head:
            groups.append(head[-2:])
            head = head[:-2]
        int_part = ",".join(reversed(groups)) + "," + tail
    return f"{sign}{int_part}.{frac}"
