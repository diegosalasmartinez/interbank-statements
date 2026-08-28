# interbank-statements

Interbank (Peru) emails credit card statements as password-protected PDFs.
This package opens them and extracts the billing period and every transaction
into structured data: CSV from the command line, or Python objects from the
library API.

## Installation

```
pip install git+https://github.com/diegosalasmartinez/interbank-statements
```

Requires Python 3.8 or newer.

## Command line

```
interbank-statements EECC.pdf -o transactions.csv
```

The password is taken from `--password`, then from the `INTERBANK_PDF_PASSWORD`
environment variable, and otherwise prompted for interactively. It is usually
your national ID number (DNI); the bank mentions this in the email.

Without `-o` the CSV goes to stdout. Columns:

| column       | meaning                                          |
| ------------ | ------------------------------------------------ |
| `date`       | transaction date, ISO format                     |
| `description`| merchant or concept as printed on the statement  |
| `amount`     | amount in the currency the charge was made in    |
| `currency`   | `PEN` or `USD`                                   |
| `section`    | `purchases`, `payments` or `charges`             |

Amounts are kept in their original currency; no exchange rate is applied.

## Library

```python
from interbank_statements import parse_statement

statement = parse_statement("EECC.pdf", password="12345678")
print(statement.period_start, statement.period_end)
for t in statement.transactions:
    print(t.date, t.description, t.amount, t.currency, t.section)
```

Amounts are `decimal.Decimal`. `parse_statement` raises `ParseError` on a wrong
password or a PDF that does not look like an Interbank statement.

## What gets extracted

Statements group movements into three tables, and each row keeps its origin in
the `section` field:

- `purchases`: the "TUS CONSUMOS" table, your actual spending.
- `payments`: the "PAGOS REALIZADOS" table, payments made to the card
  (amounts are negative, as printed).
- `charges`: the "OTROS COBROS" table, bank fees such as credit life
  insurance or interest.

Each statement row prints an S/ and a US$ column with the unused one at 0.00;
the parser keeps the one the charge was actually made in.

Transaction dates on the statement have no year. The parser reads the billing
period from the first page and anchors each date to it, so a December purchase
on a January statement gets the previous year correctly.

## Limitations

- Built against 2024-2025 credit card statements. If Interbank changes the
  PDF layout, the parser may need updating.
- Installment plan detail tables are not parsed.
- Only tested with single-card statements.

This project is not affiliated with Interbank. Everything runs locally; your
statements never leave your machine.

## Development

```
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

## License

MIT
