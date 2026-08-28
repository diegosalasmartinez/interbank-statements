import datetime as dt
from decimal import Decimal

import pytest

from interbank_statements.parser import ParseError, parse_lines

# Anonymized reproduction of the statement text layout, including the
# page break that repeats the TUS CONSUMOS header mid-section.
STATEMENT_LINES = """\
Queremos contarte todo lo que necesitas saber sobre el estado de cuenta
de tu Tarjeta de Crédito del 26/12/2024 al cierre de 24/01/2025
PAGOS REALIZADOS
13-Ene PAGO TARJ WEB APP -3,868.83 0.00
SUBTOTAL
-3,868.83 0.00
TUS CONSUMOS
JUAN PEREZ S/ US$
Fecha Comercio
26-Dic Plaza Vea 161.39 0.00
01-Ene UBER TRIP 0.00 11.56
DETALLE DE PAGO DEL MES
TUS CONSUMOS
JUAN PEREZ S/ US$
Fecha Comercio
18-Ene Mercado Pago 1,049.00 0.00
SUBTOTAL
1,210.39 11.56
OTROS COBROS S/ US$
24-Ene SEGURO DESGRAVAMEN 10.27 0.00
SUBTOTAL
10.27 0.00
""".splitlines()


@pytest.fixture
def statement():
    return parse_lines(STATEMENT_LINES)


def test_billing_period(statement):
    assert statement.period_start == dt.date(2024, 12, 26)
    assert statement.period_end == dt.date(2025, 1, 24)


def test_sections(statement):
    sections = [t.section for t in statement.transactions]
    assert sections.count("payments") == 1
    assert sections.count("purchases") == 3
    assert sections.count("charges") == 1


def test_year_rollover(statement):
    by_description = {t.description: t for t in statement.transactions}
    assert by_description["Plaza Vea"].date == dt.date(2024, 12, 26)
    assert by_description["UBER TRIP"].date == dt.date(2025, 1, 1)


def test_amounts_and_currency(statement):
    by_description = {t.description: t for t in statement.transactions}
    assert by_description["Mercado Pago"].amount == Decimal("1049.00")
    assert by_description["Mercado Pago"].currency == "PEN"
    assert by_description["UBER TRIP"].amount == Decimal("11.56")
    assert by_description["UBER TRIP"].currency == "USD"
    assert by_description["PAGO TARJ WEB APP"].amount == Decimal("-3868.83")
    assert by_description["PAGO TARJ WEB APP"].currency == "PEN"


def test_lines_outside_sections_are_ignored():
    lines = [
        "de tu Tarjeta de Crédito del 26/12/2024 al cierre de 24/01/2025",
        "26-Dic Plaza Vea 161.39 0.00",
    ]
    assert parse_lines(lines).transactions == []


def test_missing_period_raises():
    with pytest.raises(ParseError):
        parse_lines(["TUS CONSUMOS", "26-Dic Plaza Vea 161.39 0.00"])
