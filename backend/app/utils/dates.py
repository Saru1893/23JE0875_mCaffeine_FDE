"""Date parsing. All dates are stored as ISO (YYYY-MM-DD) and displayed DD-MM-YYYY.
Assumes day-month-year for ambiguous numeric dates."""
import re
from datetime import date, datetime

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

_NUMERIC_RES = [
    re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b"),   # 15-11-2026 / 15/11/2026 / 15.11.2026
    re.compile(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b"),   # 2026-11-15
]
_TEXT_RE = re.compile(
    r"\b(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{4})\b",
    re.IGNORECASE,
)


def parse_date(text: str) -> date | None:
    if not text:
        return None
    s = str(text).strip()
    # ISO first
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        pass
    m = _TEXT_RE.search(s)
    if m:
        d, mon, y = int(m.group(1)), _MONTHS[m.group(2)[:3].lower()], int(m.group(3))
        try:
            return date(y, mon, d)
        except ValueError:
            return None
    for rx in _NUMERIC_RES:
        m = rx.search(s)
        if m:
            a, b, c = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if a > 31:  # YYYY-MM-DD
                y, mo, d = a, b, c
            else:       # DD-MM-YYYY (day-month-year assumed)
                d, mo, y = a, b, c
            try:
                return date(y, mo, d)
            except ValueError:
                return None
    return None


def fmt_date(d) -> str | None:
    """ISO date/datetime -> DD-MM-YYYY display string."""
    if d is None:
        return None
    if isinstance(d, datetime):
        d = d.date()
    return d.strftime("%d-%m-%Y")
