"""Integration checks at the grain of an order, physical lot and independent payment."""

from contextlib import closing
from datetime import date
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from tools import load_warehouse as loader
from tools.generate_warehouse import generate
from tools.reference_bundle import RowSpool
from tools.reference_population import Draws, local_instant
from tools.release_queries import Queries
from tools.simulation.audit import audit, cases, intervals, pilot_purchase, stock
from tools.simulation.config import resolve, validate_inputs
from tools.simulation.supply import Supply
from tools.simulation.trading import trading_hours
from tools.simulation.trial import trial
from tools.warehouse_contract import ContractError


def pilot(path, **kwargs):
    generate(path, 'small', catalog_version='2.0.0', preset='pilot', **kwargs)
    return loader.Bundle(path)


def check(connection, bundle, schema):
    loader.inspect_database(connection, bundle, schema)
    if schema:
        connection.execute(f'SET LOCAL search_path = "{schema}", pg_catalog')
    return audit(connection, schema is not None, bundle.manifest)


class PilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(cls.enterClassContext(TemporaryDirectory()))
        cls.bundle = pilot(cls.root / "base")
        cls.path = cls.root / "pilot.sqlite"
        cls.results = loader.load_sqlite(cls.bundle, cls.path, check, lambda _: None)

    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(self.path)))
        self.sql = Queries(self.db, False)
        self.db.execute("PRAGMA foreign_keys=ON")

    def test_archive_inputs_and_projection(self):
        self.assertEqual(len(self.bundle.tables), 209)
        sample = trial(self.root, 'small', 2002, 'pilot')
        self.assertEqual(sample['calibration'], self.results['calibration'])
        self.assertFalse(sample['calibration']['passed'])
        with self.assertRaises(ValueError):
            resolve('small', 'standard', 0)
        altered = resolve('small', 'pilot')
        altered['inputs']['v2/maintainer/market.csv'] = 'a' * 64
        with self.assertRaises(ContractError):
            validate_inputs(altered, 'small')
        with self.assertRaises(ValueError):
            generate(self.root / 'old', 'small', preset='smoke')

    def test_pilot_money_and_units(self):
        observed = self.results["purchase"]
        self.assertEqual(observed["issued"], [2, 2000, 1000, 2, 2, -2])
        self.assertEqual(observed["june_return"], [1001, 1, "2023-06", 1000, 1000, 1000])
        self.assertGreater(self.db.execute("SELECT count(*) FROM store_receipt_tender "
                                            "WHERE till_no='03' AND tender_type='cash'").fetchone()[0], 0)
        self.db.execute("""DELETE FROM refund_settlement WHERE instruction_id IN (
          SELECT i.instruction_id FROM refund_payment_instruction i JOIN refund f USING(refund_id)
          JOIN return_line r USING(return_id) WHERE r.web_order_id='WB-20230525-00000')""")
        after = pilot_purchase(self.sql)
        self.assertFalse(after["settlement_confirmed"])
        self.assertEqual(after["june_return"][:5], observed["june_return"][:5])
        with self.assertRaisesRegex(ContractError, "processor evidence"):
            audit(self.db, False, self.bundle.manifest)

    def test_independent_identical_build_after_interruption(self):
        def stop(stage):
            if stage == 'Writing portable tables':
                raise KeyboardInterrupt
        destination = self.root / 'retry'
        with self.assertRaises(KeyboardInterrupt):
            pilot(destination, progress=stop)
        self.assertFalse(destination.exists())
        with patch.object(RowSpool, 'batch_size', 7):
            rebuilt = pilot(destination)
        self.assertEqual(self.bundle.manifest, rebuilt.manifest)

    def test_variant_only_changes_partner_reports(self):
        other = pilot(self.root / "second", variant="v02")
        changed = [k for k, v in self.bundle.entries.items() if other.entries[k] != v]
        self.assertEqual(changed, ['supplier_shipment_update'])
        alternate = loader.load_sqlite(other, self.root / 'other.sqlite', check, lambda _: None)
        self.assertEqual(alternate['cases']['shipment']['open_line']['shipped'], 3)
        self.assertEqual(self.results['cases']['shipment']['open_line']['shipped'], 5)
        self.assertEqual(self.results['finance'], alternate['finance'])
        self.assertEqual(self.results['customers'], alternate['customers'])

    def test_primary_and_foreign_keys(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO web_order SELECT * FROM web_order LIMIT 1")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("UPDATE web_order_line SET sku='unknown'")

    def test_falsified_observations_fail(self):
        for change, regex in (
            ("INSERT INTO store_inventory_daily VALUES (17,'KTL-100','2016-06-02',0)", "observed-zero"),
            ("UPDATE store_sale_line SET discount_amount=500 WHERE store_id=17 AND receipt_no='1021' "
             "AND trading_date='2015-10-15'", "lost basket"),
            ("UPDATE goods_receipt_line SET received_qty=received_qty+1 WHERE order_id='PO-2107-01'",
             "receiving grain"),
        ):
            with self.subTest(change=change):
                self.db.execute(change)
                with self.assertRaisesRegex(ContractError, regex):
                    cases(self.sql, 'v01', True)
                self.db.rollback()
        self.db.execute("UPDATE customer_tier_history SET valid_to=NULL WHERE customer_no='4817'")
        with self.assertRaisesRegex(ContractError, "overlapping"):
            intervals(self.sql)
        self.db.rollback()
        self.db.execute("UPDATE store_inventory_monthly SET counted_qty=counted_qty+1 WHERE sku LIKE 'AH-%'")
        with self.assertRaisesRegex(ContractError, "physical stock"):
            stock(self.sql, False)

    def test_signed_receipts_require_an_invoice_match_and_correct_quantity(self):
        for change in (
            "UPDATE supplier_invoice_line SET billed_qty = billed_qty + 1",
            "DELETE FROM supplier_invoice_receipt_match",
        ):
            with self.subTest(change=change):
                self.assertGreater(self.db.execute(change).rowcount, 0)
                with self.assertRaisesRegex(ContractError, "invoice differs"):
                    stock(self.sql, False)
                self.db.rollback()

    @unittest.skipUnless(os.getenv("WAREHOUSE_TEST_POSTGRES") == "1", "requires a PostgreSQL test database")
    def test_pilot_postgres(self):
        schema = "pilot_" + uuid4().hex
        try:
            observed = loader.load_postgres(self.bundle, "", schema, check, lambda _: None)
            self.assertEqual(json.dumps(observed, sort_keys=True), json.dumps(self.results, sort_keys=True))
        finally:
            with loader._postgres("") as db:
                db.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


class CalendarAndSupplyTests(unittest.TestCase):
    def test_calendar(self):
        self.assertIsNone(trading_hours(date(2019, 12, 25)))
        self.assertIsNone(trading_hours(date(2020, 4, 1)))
        self.assertEqual(trading_hours(date(2024, 1, 2)), (10, 20))
        self.assertEqual(local_instant(date(2024, 3, 10), 0), "2024-03-10T05:00:00.000000Z")
        self.assertEqual(local_instant(date(2024, 3, 11), 0), "2024-03-11T04:00:00.000000Z")

    def test_delays_and_holds_change_allocations(self):
        from tools.simulation.supply import Delivery
        class Sink:
            def add(self, *args):
                pass
        due, late = date(2022, 3, 1), date(2022, 3, 8)
        supply = Supply(Sink(), Draws(2002), late)
        for site, day in ((1000, due), (1001, late)):
            supply.arrivals[day].append(Delivery(str(site), 1, site, "linen", 4, 41, 220, due))
            supply.inbound[site, "linen"] = 4
        supply.receive(due)
        supply.held[1000, "linen"] = 2
        self.assertEqual(list(supply.take(1000, "linen", 2)), [("LT-1000-1", 2)])
        for site in (1000, 1001):
            with self.assertRaisesRegex(ValueError, "reserved"):
                list(supply.take(site, "linen", 1))
        supply.receive(late)
        self.assertEqual(list(supply.take(1001, "linen", 4)), [("LT-1001-1", 4)])
        self.assertEqual(supply.stock.quantities[1000, "linen"], 2)
