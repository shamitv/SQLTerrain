"""Replay all published SQL examples on an existing SQLite/PostgreSQL pair."""

import argparse
from contextlib import closing
from datetime import UTC, date, datetime
from decimal import Decimal
from hashlib import sha256
from itertools import zip_longest
import json
from pathlib import Path
import re
import sqlite3

from ..load_warehouse import _postgres, _postgres_session
from ..warehouse_sql import quote

DIRECTORY = Path(__file__).resolve().parents[2] / "docs" / "examples"

# Each name is an output column, including aggregates and derived expressions.
# Quantities, prices in points and percentages are deliberately absent.
MONEY = frozenset("""
total_refunded unit_cost due_amount unit_price list_price settled_amount change_amount
debits credits net_debit period_credits three_period_credits lowest_amount highest_amount
merchandise_value cumulative_amount total_amount ordered_cost quoted_cost unpaid_amount
original_value joined_value difference net_difference absolute_difference collected_before_tax
till_total processed_total deposited processor_gap bank_gap sale_basis posting_basis period_shift
refund_total
""".split())
FRACTIONS = {"average_units", "card_pct", "order_pct", "returned_percent"}


def queries():
    for level in range(1, 11):
        path = DIRECTORY / f"difficulty_{level}.md"
        text = path.read_text(encoding="utf-8")
        blocks = re.findall(r"^```sql\n(.*?)\n```$", text, re.MULTILINE | re.DOTALL)
        if len(blocks) != 10:
            raise ValueError(f"{path}: expected ten SQL blocks, found {len(blocks)}")
        for number, block in enumerate(blocks, 1):
            statement = block.strip().removesuffix(";")
            if not statement.startswith(("SELECT ", "WITH ")) or ";" in statement:
                raise ValueError(f"{path} query {number}: expected a single read-only statement")
            yield f"{level}.{number}", statement


def _normalize(columns, row, postgres):
    values = []
    for name, value in zip(columns, row, strict=True):
        if isinstance(value, datetime):
            value = value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
        elif isinstance(value, date):
            value = value.isoformat()
        elif value is not None and name in FRACTIONS:
            # SQLite computes these measures using doubles while PostgreSQL uses numeric.
            value = str(Decimal(str(value)).quantize(Decimal("0.00000001")))
        elif postgres and value is not None and name in MONEY:
            value *= 100
        if isinstance(value, Decimal):
            if int(value) != value:
                raise ValueError(f"unexpected fractional result for {name}: {value}")
            value = int(value)
        values.append(value)
    return values


def _compare(local, remote, statement):
    local.execute(statement)
    remote.execute(statement)
    columns = [field[0] for field in local.description]
    if columns != [field[0] for field in remote.description]:
        raise ValueError("column names differ")
    digest = sha256()
    count = 0
    for count, (left, right) in enumerate(zip_longest(local, remote), 1):
        if left is None or right is None:
            missing = "SQLite" if left is None else "PostgreSQL"
            raise ValueError(f"extra row on the other engine at row {count}, missing from {missing}")
        a = _normalize(columns, left, False)
        b = _normalize(columns, right, True)
        if a != b:
            i = next(i for i in range(len(a)) if a[i] != b[i])
            raise ValueError(f"row {count} {columns[i]}: SQLite {a[i]!r}, PostgreSQL {b[i]!r}")
        digest.update((json.dumps(a, separators=(",", ":")) + "\n").encode())
    return {"rows": count, "columns": columns, "sha256": digest.hexdigest()}


def verify_examples(sqlite_path, postgres_connection, schema="warehouse"):
    """Compare every ordered row, streaming in one read-only snapshot per engine.

    Pass an idle psycopg connection. An empty answer on both engines (for example,
    no unclassified tea towels) is reported separately from a parity failure.
    """
    report = {"count": 0, "matched": 0, "empty": [], "errors": [], "examples": {}}
    uri = Path(sqlite_path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db, postgres_connection.transaction():
        db.execute("PRAGMA query_only = ON")
        db.execute("BEGIN")
        postgres_connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        _postgres_session(postgres_connection)
        postgres_connection.execute(f"SET LOCAL search_path = {quote(schema)}")
        # Every row is compared. Optimize for completing the entire cursor.
        postgres_connection.execute("SET LOCAL cursor_tuple_fraction = 1")
        for label, statement in queries():
            report["count"] += 1
            try:
                # A query error rolls back its savepoint. Keep diagnostics for later queries.
                with postgres_connection.transaction(), closing(db.cursor()) as local, \
                        postgres_connection.cursor("worked_example") as remote:
                    remote.itersize = 2048
                    result = _compare(local, remote, statement)
            except Exception as exc:
                report["errors"].append({"example": label, "error": str(exc)})
                continue
            report["examples"][label] = result
            report["matched"] += 1
            if not result["rows"]:
                report["empty"].append(label)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sqlite", required=True, type=Path)
    parser.add_argument("--postgres-dsn", default="", help="defaults to libpq environment settings")
    parser.add_argument("--schema", default="warehouse")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with _postgres(args.postgres_dsn) as connection:
        report = verify_examples(args.sqlite, connection, args.schema)
    output = json.dumps(report, indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(output)
    else:
        print(output, end="")
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
