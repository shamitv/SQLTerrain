from contextlib import closing
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest

from tools import warehouse_contract as contract


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "contract/v1/maintainer/fixtures/encoding"
CATALOG = FIXTURE / "catalog.json"
RECEIPT_HASH = "97623ada5dde84c2a8459c4a08c51d34f3f1a5c1b7cd9113c0698caeb4ba6d82"


class WarehouseContractTest(unittest.TestCase):
    def test_reference_catalog_and_example_bundle(self):
        tables = contract.load_catalog(ROOT / "contract/v1/analyst/catalog.json")
        self.assertIn("supplier_shipment_update", tables)
        self.assertEqual(contract.validate_bundle(CATALOG, FIXTURE / "valid/manifest.json"), (3, 6))
        self.assertEqual(contract.validate_bundle(CATALOG, FIXTURE / "valid/manifest.json", disk_backed=True), (3, 6))

    def test_canonical_round_trip(self):
        table = contract.load_catalog(CATALOG)["receipt_line"]
        raw = (FIXTURE / "valid/tables/receipt_line.jsonl").read_bytes()
        lines = raw.splitlines(keepends=True)
        first, second = (contract.decode_row(table, line) for line in lines)
        self.assertEqual(first["line_amount"], "100.00")
        self.assertIsNone(first["discount_amount"])
        self.assertEqual(first["trading_date"], "2016-05-31")
        self.assertEqual(first["sold_at"], "2016-06-01T01:30:00.000000Z")
        self.assertEqual(first["item_text"], 'Café "kettle"\n')
        self.assertEqual((second["line_amount"], second["discount_amount"], second["item_text"]), ("0.00", "0.00", ""))
        self.assertEqual(contract.encode_row(table, dict(reversed(list(first.items())))), lines[0])
        regenerated = b"".join(contract.encode_row(table, row) for row in (first, second))
        self.assertEqual(regenerated, raw)
        self.assertEqual(hashlib.sha256(regenerated).hexdigest(), RECEIPT_HASH)

    def test_source_qualified_key(self):
        table = contract.load_catalog(CATALOG)["customer_account"]
        raw = (FIXTURE / "valid/tables/customer_account.jsonl").read_bytes()
        rows = [contract.decode_row(table, line) for line in raw.splitlines(keepends=True)]
        self.assertEqual([row["customer_no"] for row in rows], ["4817", "4817"])
        self.assertEqual(len({contract.primary_key(table, row) for row in rows}), 2)

    def test_sqlite_fixture_readback_reproduces_digest(self):
        table = contract.load_catalog(CATALOG)["receipt_line"]
        raw = (FIXTURE / "valid/tables/receipt_line.jsonl").read_bytes()
        rows = [contract.decode_row(table, line) for line in raw.splitlines(keepends=True)]
        amounts = ("line_amount", "discount_amount")
        with closing(sqlite3.connect(":memory:")) as database:
            database.row_factory = sqlite3.Row
            database.execute("""CREATE TABLE receipt_line (
                sale_id TEXT, line_no INTEGER, trading_date TEXT, sold_at TEXT,
                line_amount INTEGER, discount_amount INTEGER, item_text TEXT,
                PRIMARY KEY (sale_id, line_no)
            )""")
            for row in rows:
                physical = dict(row)
                for field in amounts:
                    if row[field] is not None:
                        physical[field] = int(Decimal(row[field]).scaleb(2))
                database.execute("INSERT INTO receipt_line VALUES (:sale_id, :line_no, :trading_date, :sold_at, "
                                 ":line_amount, :discount_amount, :item_text)", physical)
            queried = [dict(row) for row in database.execute("SELECT * FROM receipt_line ORDER BY line_no DESC")]
        for row in queried:
            for field in amounts:
                if row[field] is not None:
                    row[field] = format(Decimal(row[field]).scaleb(-2), ".2f")
        ordered = sorted(queried, key=lambda row: contract.primary_key(table, row))
        readback = b"".join(contract.encode_row(table, row) for row in ordered)
        self.assertEqual(readback, raw)
        self.assertEqual(hashlib.sha256(readback).hexdigest(), RECEIPT_HASH)

    def test_invalid_catalog_type(self):
        with self.assertRaisesRegex(contract.ContractError, "unsupported column type 'float'"):
            contract.load_catalog(FIXTURE / "invalid/unsupported-type.json")

    def test_invalid_row_files(self):
        cases = (
            ("customer_account", "duplicate-key", "duplicate qualified key"),
            ("customer_account", "missing-reference", "missing reference"),
            ("receipt_line", "decimal-scale", "line_amount: invalid decimal"),
            ("receipt_line", "local-date", "trading_date: invalid date"),
            ("receipt_line", "unknown-discount", "discount_amount: invalid decimal"),
        )
        for table, name, error in cases:
            with self.subTest(name=name):
                raw = (FIXTURE / f"invalid/{name}.jsonl").read_bytes()
                self.assert_invalid_file(table, raw, error)

    def test_noncanonical_and_reversed_keys(self):
        raw = (FIXTURE / "valid/tables/receipt_line.jsonl").read_bytes()
        lines = raw.splitlines(keepends=True)
        self.assert_invalid_file("receipt_line", b"".join(reversed(lines)), "out of order")
        self.assert_invalid_file("receipt_line", raw.replace(b"\n", b"\r\n"), "canonical JSONL")
        self.assert_invalid_file("receipt_line", raw.rstrip(b"\n"), "canonical JSONL")
        self.assert_invalid_file("receipt_line", raw.replace(b'"line_no":2', b'"line_no":2,"line_no":2'), "duplicate JSON field")

    def test_digest_mismatch(self):
        raw = (FIXTURE / "valid/tables/receipt_line.jsonl").read_bytes().replace(b'"100.00"', b'"101.00"')
        self.assert_invalid_file("receipt_line", raw, "SHA-256 mismatch", update_digest=False)

    def assert_invalid_file(self, table, raw, expected, update_digest=True):
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary) / "bundle"
            shutil.copytree(FIXTURE / "valid", bundle)
            manifest_path = bundle / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            entry = next(item for item in manifest["tables"] if item["table"] == table)
            (bundle / entry["path"]).write_bytes(raw)
            entry["row_count"] = len(raw.splitlines())
            if update_digest:
                entry["sha256"] = hashlib.sha256(raw).hexdigest()
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            for disk_backed in (False, True):
                with self.subTest(disk_backed=disk_backed), self.assertRaisesRegex(contract.ContractError, expected):
                    contract.validate_bundle(CATALOG, manifest_path, disk_backed=disk_backed)
