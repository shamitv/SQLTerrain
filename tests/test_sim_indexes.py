"""Check the physical index contract independently of the loader's DDL generator."""

from contextlib import closing
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from tools import load_warehouse as loader
from tools.reference_bundle import publish
from tools.simulation.config import resolve
from tools.warehouse_contract import ContractError


EXPECTED = {
    "idx_outbound_shipment_line_web_order_id_order_line_no":
        ("outbound_shipment_line", ("web_order_id", "order_line_no")),
    "idx_goods_receipt_line_order_id_order_line_no": ("goods_receipt_line", ("order_id", "order_line_no")),
    "idx_web_order_placed_at_web_order_id": ("web_order", ("placed_at", "web_order_id")),
    "idx_store_sale_line_trading_date": ("store_sale_line", ("trading_date",)),
    "idx_store_sale_receipt_trading_date": ("store_sale_receipt", ("trading_date",)),
    "idx_store_inventory_daily_store_id_trading_date": ("store_inventory_daily", ("store_id", "trading_date")),
}


class SimulationIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(TemporaryDirectory()))
        contract = Path(__file__).resolve().parents[1] / "contract"
        cls.bundles = {}
        # Use both complete catalogs with empty tables. The indexes must exist even without sales.
        for folder, version in (("v1.2", "1.2.0"), ("v2", "2.0.0")):
            build = {"catalog_version": version, "generator_version": "test", "profile": "small",
                     "variant": "v01", "seed": 2002, "coverage": {"from": "2002-01-01", "through": "2025-12-31"}}
            if version == "2.0.0":
                build.update(generator_version="simulation-2.0.0", simulation=resolve("small", "pilot"))
            publish(cls.root / folder, contract / folder / "analyst", build, lambda spool: [])
            cls.bundles[version] = loader.Bundle(cls.root / folder)

    def check_drift(self, db, bundle, schema):
        prefix = f'"{schema}".' if schema else ""
        name = "idx_web_order_placed_at_web_order_id"
        drop = f"DROP INDEX {prefix}{name}"
        create = f"CREATE INDEX {name} ON {prefix}web_order"
        if bundle.manifest["catalog_version"] == "1.2.0":
            # Even an approved 2.0 definition is an extra object on the older schema.
            changes = [(f"{create} (placed_at, web_order_id)",)]
        else:
            changes = [
                (drop,),
                (f"CREATE INDEX extra_idx ON {prefix}web_order (placed_at)",),
                (drop, f"{create} (web_order_id, placed_at)"),
                (drop, f"{create} (placed_at, source_id)"),
                (drop, f"{create} (placed_at DESC, web_order_id)"),
                (drop, f"{create} (placed_at, web_order_id) WHERE placed_at IS NOT NULL"),
                (drop, f"CREATE UNIQUE INDEX {name} ON {prefix}web_order (placed_at, web_order_id)"),
                (f"DROP INDEX {prefix}idx_store_sale_line_trading_date",
                 f"CREATE INDEX idx_store_sale_line_trading_date ON {prefix}store_sale_receipt (trading_date)"),
            ]
        for statements in changes:
            with self.subTest(statements=statements):
                db.execute("SAVEPOINT change_index")
                try:
                    for statement in statements:
                        db.execute(statement)
                    with self.assertRaises(ContractError):
                        loader.inspect_database(db, bundle, schema)
                finally:
                    db.execute("ROLLBACK TO SAVEPOINT change_index")
                    db.execute("RELEASE SAVEPOINT change_index")

    def test_sqlite_indexes(self):
        for version, bundle in self.bundles.items():
            path = self.root / f"{version}.sqlite"
            with self.subTest(version=version):
                report = loader.load_sqlite(bundle, path, loader.inspect_database, lambda _: None)
                self.assertEqual(report, loader.verify_database(bundle, path, "", "", loader.inspect_database))
                with closing(sqlite3.connect(path)) as db:
                    observed = {}
                    indexes = db.execute("""
                        SELECT i.name, t.name, i."unique", i.partial
                        FROM sqlite_schema AS t JOIN pragma_index_list(t.name) AS i
                        WHERE t.type='table' AND i.origin='c'""")
                    for name, table, unique, partial in indexes:
                        self.assertEqual((unique, partial), (0, 0))
                        fields = db.execute("SELECT name FROM pragma_index_info(?) ORDER BY seqno", (name,))
                        observed[name] = (table, tuple(row[0] for row in fields))
                    self.assertEqual(observed, EXPECTED if version == "2.0.0" else {})
                    self.check_drift(db, bundle, None)

    @unittest.skipUnless(os.getenv("WAREHOUSE_TEST_POSTGRES") == "1", "requires a PostgreSQL test database")
    def test_postgres_indexes(self):
        for version, bundle in self.bundles.items():
            schema = "indexes_" + uuid4().hex
            with self.subTest(version=version):
                try:
                    report = loader.load_postgres(bundle, "", schema, loader.inspect_database, lambda _: None)
                    self.assertEqual(report, loader.verify_database(bundle, None, "", schema, loader.inspect_database))
                    with loader._postgres("") as db:
                        loader._postgres_session(db)
                        rows = db.execute("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname=%s", (schema,))
                        observed = {name: ddl for name, ddl in rows if ddl.startswith("CREATE INDEX ")}
                        expected = {
                            name: f"CREATE INDEX {name} ON {schema}.{table} USING btree ({', '.join(fields)})"
                            for name, (table, fields) in EXPECTED.items()
                        }
                        self.assertEqual(observed, expected if version == "2.0.0" else {})
                        self.check_drift(db, bundle, schema)
                finally:
                    with loader._postgres("") as db:
                        db.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
