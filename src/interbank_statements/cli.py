import argparse
import csv
import os
import sys
from getpass import getpass

from interbank_statements.parser import ParseError, Statement, parse_statement

CSV_FIELDS = ["date", "description", "amount", "currency", "section"]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="interbank-statements",
        description="Extract transactions from an Interbank credit card statement PDF as CSV.",
    )
    parser.add_argument("pdf", help="path to the statement PDF")
    parser.add_argument(
        "-p", "--password",
        help="PDF password; defaults to $INTERBANK_PDF_PASSWORD, then an interactive prompt",
    )
    parser.add_argument("-o", "--output", help="write the CSV to this file instead of stdout")
    args = parser.parse_args(argv)

    password = args.password or os.environ.get("INTERBANK_PDF_PASSWORD") or getpass("PDF password: ")

    try:
        statement = parse_statement(args.pdf, password)
    except (ParseError, FileNotFoundError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    if args.output:
        with open(args.output, "w", newline="", encoding="utf-8") as handle:
            _write_csv(statement, handle)
        print(f"wrote {len(statement.transactions)} transactions to {args.output}", file=sys.stderr)
    else:
        _write_csv(statement, sys.stdout)
    return 0


def _write_csv(statement: Statement, handle) -> None:
    writer = csv.writer(handle)
    writer.writerow(CSV_FIELDS)
    for t in statement.transactions:
        writer.writerow([t.date.isoformat(), t.description, t.amount, t.currency, t.section])
