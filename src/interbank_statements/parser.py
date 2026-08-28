"""Parser for Interbank (Peru) credit card statement PDFs."""

import datetime as dt
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable, List, Optional, Tuple

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect

MONTHS = {
    "Ene": 1, "Feb": 2, "Mar": 3, "Abr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Ago": 8, "Sep": 9, "Set": 9, "Oct": 10, "Nov": 11, "Dic": 12,
}

# First page: "... del 26/12/2024 al cierre de 24/01/2025"
PERIOD_RE = re.compile(r"del (\d{2}/\d{2}/\d{4}) al cierre de (\d{2}/\d{2}/\d{4})")

# Transaction line: "26-Dic Plaza Vea 161.39 0.00" (S/ column, then US$ column)
TRANSACTION_RE = re.compile(
    r"^(\d{1,2})-(%s) (.+?) (-?[\d,]+\.\d{2}) (-?[\d,]+\.\d{2})$" % "|".join(MONTHS)
)

# Each section starts at its header and ends at a SUBTOTAL line. Headers may
# reappear mid-section when the table continues on the next page.
SECTION_HEADERS = {
    "PAGOS REALIZADOS": "payments",
    "TUS CONSUMOS": "purchases",
    "OTROS COBROS": "charges",
}
SECTION_END = "SUBTOTAL"


class ParseError(Exception):
    pass


@dataclass(frozen=True)
class Transaction:
    date: dt.date
    description: str
    amount: Decimal
    currency: str
    section: str


@dataclass(frozen=True)
class Statement:
    period_start: dt.date
    period_end: dt.date
    transactions: List[Transaction]


def parse_statement(path: str, password: Optional[str] = None) -> Statement:
    """Extract the billing period and all transactions from a statement PDF."""
    try:
        pdf = pdfplumber.open(path, password=password or "")
    except PDFPasswordIncorrect:
        raise ParseError("incorrect PDF password") from None

    lines = []
    with pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                lines.extend(text.splitlines())
    return parse_lines(lines)


def parse_lines(lines: Iterable[str]) -> Statement:
    """Parse statement text that has already been extracted, one line at a time."""
    period = None
    section = None
    transactions = []

    for raw in lines:
        line = raw.strip()

        if period is None:
            match = PERIOD_RE.search(line)
            if match:
                period = (_parse_date(match.group(1)), _parse_date(match.group(2)))
            continue

        new_section = _section_for(line)
        if new_section:
            section = new_section
            continue
        if line.startswith(SECTION_END):
            section = None
            continue
        if section is None:
            continue

        match = TRANSACTION_RE.match(line)
        if not match:
            continue
        day, month, description, pen, usd = match.groups()
        amount, currency = _pick_amount(_parse_amount(pen), _parse_amount(usd))
        transactions.append(
            Transaction(
                date=_resolve_date(int(day), MONTHS[month], period[1]),
                description=description,
                amount=amount,
                currency=currency,
                section=section,
            )
        )

    if period is None:
        raise ParseError("billing period line not found; is this an Interbank statement?")
    return Statement(period_start=period[0], period_end=period[1], transactions=transactions)


def _section_for(line: str) -> Optional[str]:
    for header, name in SECTION_HEADERS.items():
        if line.startswith(header):
            return name
    return None


def _pick_amount(pen: Decimal, usd: Decimal) -> Tuple[Decimal, str]:
    # Statement rows print an S/ and a US$ column; the unused one is 0.00.
    if pen == 0 and usd != 0:
        return usd, "USD"
    return pen, "PEN"


def _resolve_date(day: int, month: int, period_end: dt.date) -> dt.date:
    # Transaction dates carry no year. Anchor to the closing date: a date that
    # would land after the close belongs to the previous year (a December
    # purchase on a January statement).
    date = dt.date(period_end.year, month, day)
    if date > period_end:
        date = date.replace(year=period_end.year - 1)
    return date


def _parse_date(value: str) -> dt.date:
    return dt.datetime.strptime(value, "%d/%m/%Y").date()


def _parse_amount(value: str) -> Decimal:
    return Decimal(value.replace(",", ""))
