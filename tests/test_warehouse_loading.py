import json
import os
import signal
import sqlite3
import unittest
from contextlib import closing, redirect_stderr
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from tools import load_warehouse as loader
from tools.warehouse_contract import ContractError, encode_row
from tools.warehouse_metadata import inspect_database


def boundary_bundle(root):
    def column(name, kind, **options):
        return {"name": name, "type": kind, "nullable": name == "value", **options}

    coverage = {"from": "0001-01-01", "through": "9999-12-31"}
    table = {
        "name": "sample", "domain": "reference", "description": "Sample records.",
        "grain": "One row per key.", "coverage": coverage,
        "primary_key": ["number", "label", "instant"], "unique_keys": [], "foreign_keys": [],
        "columns": [
            column("number", "integer"), column("label", "text"), column("day", "date"),
            column("instant", "timestamp"), column("value", "text"), column("flag", "boolean"),
            column("narrow", "decimal", precision=18, scale=2),
            column("wide", "decimal", precision=19, scale=0),
            column("fraction", "decimal", precision=38, scale=38),
        ],
    }
    samples = [
        (-(2**63), "", "0001-01-01", "0001-01-02T00:00:00.000001Z", None, False,
         "-9999999999999999.99", "-9999999999999999999", "-0." + "9" * 38),
        (2, "e\u0301", "2016-05-31", "2016-06-01T00:00:00.000001Z", "", True,
         "0.00", "0", "0." + "0" * 38),
        (2, "é", "2016-05-31", "2016-06-01T00:00:00.000002Z", "\\N\t\r\n\x01", False,
         "9999999999999999.99", "9999999999999999999", "0." + "9" * 38),
        (2, "😀", "2016-05-31", "2016-06-01T00:00:00.000002Z", "\u2028", True,
         "0.00", "0", "0." + "0" * 38),
        (10, "a", "9999-12-30", "9999-12-31T23:59:59.999999Z", "", False,
         "0.00", "0", "0." + "0" * 38),
        (2**63 - 1, "a", "9999-12-30", "9999-12-31T23:59:59.999999Z", "", True,
         "0.00", "0", "0." + "0" * 38),
    ]
    names = [field["name"] for field in table["columns"]]
    data = b"".join(encode_row(table, dict(zip(names, sample))) for sample in samples)
    (root / "analyst").mkdir()
    (root / "maintainer/tables").mkdir(parents=True)
    (root / "analyst/catalog.json").write_text(json.dumps({"catalog_version": "1.2.0", "tables": [table]}))
    (root / "maintainer/tables/sample.jsonl").write_bytes(data)
    (root / "maintainer/manifest.json").write_text(json.dumps({
        "catalog_version": "1.2.0", "generator_version": "test", "profile": "small", "seed": 1,
        "variant": "fixture", "coverage": coverage,
        "tables": [{"table": "sample", "path": "tables/sample.jsonl", "row_count": len(samples),
                    "sha256": sha256(data).hexdigest()}],
    }))
    return loader.Bundle(root)


class WarehouseLoadingTests(unittest.TestCase):
    def setUp(self):
        scratch = self.enterContext(TemporaryDirectory())
        self.root = Path(scratch)
        self.bundle = boundary_bundle(self.root)
        self.sqlite = self.root / "warehouse.sqlite"

    def exercise_interruption(self, target):
        options = ["load", "--bundle", str(self.root), *target]
        rows = loader.Bundle.rows

        def interrupt_after_first_row(bundle, name):
            with closing(rows(bundle, name)) as stream:
                yield next(stream)
                signal.raise_signal(signal.SIGTERM)

        log = StringIO()
        old_handler = signal.getsignal(signal.SIGTERM)
        try:
            with patch.object(loader, "BATCH_SIZE", 1), patch.object(loader.Bundle, "rows", interrupt_after_first_row):
                with redirect_stderr(log):
                    self.assertEqual(loader.main(options), 130)
        finally:
            signal.signal(signal.SIGTERM, old_handler)
        self.assertIn("Warehouse operation interrupted", log.getvalue())

    def exercise_corruption(self, load):
        path = self.bundle.path("sample")
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        with self.assertRaisesRegex(ContractError, "sample.jsonl: SHA-256 mismatch"):
            load()
        path.write_bytes(original)

    def test_sqlite_recovery_and_readback(self):
        self.exercise_interruption(["--sqlite", str(self.sqlite)])
        self.assertFalse(self.sqlite.exists())
        self.assertEqual(list(self.root.glob(".warehouse.sqlite.*")), [])

        def load():
            return loader.load_sqlite(self.bundle, self.sqlite, inspect_database, lambda _: None)

        self.exercise_corruption(load)
        expected = load()
        self.assertEqual(expected["tables"][0]["row_count"], 6)
        with self.assertRaisesRegex(ContractError, "destination already exists"):
            load()
        self.assertEqual(loader.verify_database(self.bundle, self.sqlite, "", "", inspect_database), expected)
        with closing(sqlite3.connect(self.sqlite)) as connection, connection:
            connection.execute("UPDATE sample SET value = 'changed' WHERE number = 2 AND label = 'é'")
        with self.assertRaisesRegex(ContractError, "sample: readback differs at changed key .*é"):
            loader.verify_database(self.bundle, self.sqlite, "", "", inspect_database)

    @unittest.skipUnless(os.getenv("WAREHOUSE_TEST_POSTGRES") == "1", "requires a disposable PostgreSQL database")
    def test_postgres_recovery_and_readback(self):
        schema = "control_" + uuid4().hex
        self.exercise_interruption(["--postgres", "--schema", schema])

        def load():
            return loader.load_postgres(self.bundle, "", schema, inspect_database, lambda _: None)

        self.exercise_corruption(load)
        expected = load()
        try:
            self.assertEqual(expected["tables"][0]["row_count"], 6)
            with self.assertRaisesRegex(ContractError, "destination schema already exists"):
                load()
            self.assertEqual(loader.verify_database(self.bundle, None, "", schema, inspect_database), expected)
            with loader._postgres("") as connection:
                connection.execute(f"""UPDATE "{schema}".sample SET value = 'changed'
                                    WHERE number = 2 AND label = 'é'""")
            with self.assertRaisesRegex(ContractError, "sample: readback differs at changed key .*é"):
                loader.verify_database(self.bundle, None, "", schema, inspect_database)
        finally:
            with loader._postgres("") as connection:
                connection.execute(f'DROP SCHEMA "{schema}" CASCADE')
