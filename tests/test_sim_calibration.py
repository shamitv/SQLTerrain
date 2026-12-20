"""Independent observations for cohort, matched price, fulfillment and refund boundaries."""

from contextlib import closing
from datetime import date
from decimal import Decimal
import json
import os
import sqlite3
import unittest

from tools.reference_population import dates
from tools.simulation.calibration import _point, measure, observed_inventory
from tools.simulation.market import ROOT
from tools.warehouse_contract import load_catalog
from tools.warehouse_sql import logical_value, table_ddl


class CalibrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tables = load_catalog(ROOT / "analyst/catalog.json")
        # Isolate the audit streams and retain their physical keys and money types.
        names = """
            location store_calendar store_register store_sale_receipt store_receipt_tax store_receipt_tender
            store_sale_line product_mapping price_book price_book_version price_book_item
            product_lifecycle_event store_inventory_daily ledger_entry ledger_line refund
            return_line web_order_line outbound_shipment outbound_shipment_line
            web_order_reservation web_order_pickup
        """
        cls.tables = {name: dict(tables[name], foreign_keys=[]) for name in names.split()}

    def setUp(self):
        db = self.db = self.enterContext(closing(sqlite3.connect(":memory:")))
        for table in self.tables.values():
            db.execute(table_ddl(table, "sqlite"))
        add = self.add
        day = "2012-03-31"
        stamp = "2012-04-01T03:59:59.000000Z"  # Still March in New York.
        april = "2012-04-01T04:00:00.000000Z"
        for store, year, amount in ((1, 2012, 10000), (1, 2013, 12000), (2, 2013, 24000)):
            if year == 2013:
                add("location", store, f"Shop {store}", "store", "America/New_York",
                    f"{2011 + store}-01-01", "2014-01-01", None)
                add("price_book", str(store), store, "USD", "Retail")
            for d in dates(date(year, 1, 1), date(year, 12, 31)):
                add("store_calendar", store, str(d), None, None, "closed")
            version = f"{year}-{store}"
            add("price_book_version", version, str(store), f"{year}-01-01", f"{year+1}-01-01")
            add("price_book_item", version, "A", 1000 if year == 2012 else 1050)
            add("price_book_item", version, "B", 400)
            scope = "alder_pos", store, "1", f"{year}-03-31", "12"
            sold = stamp.replace("2012", str(year))
            add("store_sale_receipt", *scope, sold, None, None, "USD")
            add("store_receipt_tender", *scope, 1, "cash", sold, amount, 100)
            add("store_receipt_tender", *scope, 2, "card", sold, 900, 0)
            add("store_receipt_tax", *scope, 1, 500)
            add("store_receipt_tax", *scope, 2, 300)
            add("store_sale_line", *scope, 1, "X", 8, amount * 8 // 10, 0)
            add("store_sale_line", *scope, 2, "Y", 5, amount * 2 // 10, 0)
        add("product_mapping", "alder_pos", "X", "2012-01-01", None, "A")
        add("product_mapping", "alder_pos", "Y", "2012-01-01", None, "B")
        add("product_lifecycle_event", "B1", "B", "2013-12-15", "retired")
        add("store_inventory_daily", 1, "A", day, 10)
        add("store_inventory_daily", 1, "B", day, 0)
        add("store_inventory_daily", 1, "A", "2012-04-02", 2)
        # One multi-quarter order, one two-lot pickup, and an uncollected order.
        add("web_order_line", "W", 1, "A", 2, 2001)
        add("web_order_line", "P", 1, "A", 2, 2000)
        add("web_order_line", "U", 1, "A", 1, 1000)
        for label, at in (("S1", stamp), ("S2", april)):
            add("outbound_shipment", label, 1, at)
            add("outbound_shipment_line", label, 1, "W", 1, 1)
        add("web_order_reservation", "P1", "P", 1, 1, stamp, 2)
        add("web_order_reservation", "U1", "U", 1, 1, stamp, 1)
        for i in (1, 2):
            add("web_order_pickup", f"PU{i}", "P1", stamp, 1, f"M{i}")
        # One web return via the store and one two-line store refund containing tax.
        add("return_line", "R1", 1, 1, *([None] * 6), "P", 1)
        for i in (1, 2):
            add("return_line", "R2", i, 1, "alder_pos", 1, "1", day, "12", i, None, None)
        for ref, merch, tax in (("R1", 1000, 0), ("R2", 400, 32)):
            add("refund", ref, ref, stamp, merch + tax, "USD")
            add("ledger_entry", ref, "2012-03", day, stamp, "alder_finance", "USD", ref, *([None] * 5))
            add("ledger_line", ref, 1, "sales_returns", merch, 0)
            add("ledger_line", ref, 2, "tax_payable", tax, 0)

    def add(self, name, *values):
        self.db.execute(f"INSERT INTO {name} VALUES ({','.join('?' for _ in values)})", values)

    def test_sales_cohorts_and_minima(self):
        report = measure(self.db, False)
        json.dumps(report, allow_nan=False)
        self.assertFalse(report["passed"])
        self.assertFalse(report["diagnostics"]["incomplete_store_years"])
        metrics = report["metrics"]
        growth = metrics["comparable_store_growth"]["2013"]
        self.assertEqual(growth["stores"], 1)
        self.assertEqual((growth["prior_net_cents"], growth["net_cents"]), (9600, 12000))
        self.assertEqual(growth["observed_pct"], 25)
        self.assertFalse(growth["sufficient"])
        self.assertEqual(metrics["monthly_share"]["2013-03"]["observed_pct"], 100)
        self.assertEqual(len(metrics["monthly_share"]), 276)
        self.assertEqual(metrics["web_share"]["2013-Q1"]["store_net_cents"], 36000)
        self.assertEqual(len(metrics["web_share"]), 56)
        self.assertNotIn("2011-Q4", metrics["web_share"])

    def test_order_grain_and_local_boundaries(self):
        metrics = measure(self.db, False)["metrics"]["web_share"]
        march, april = metrics["2012-Q1"], metrics["2012-Q2"]
        self.assertEqual((march["web_net_cents"], april["web_net_cents"]), (2000, 1001))
        self.assertEqual((march["purchases"], april["purchases"]), (3, 0))
        self.assertEqual(march["store_net_cents"], 9600)

    def test_growth_bridge_reconciles_openings_acquisitions_and_exits(self):
        report = measure(self.db, False)["diagnostics"]["growth_bridge"]
        a, b = report["2013"], report["2014"]
        self.assertEqual(a["prior_total_cents"], 9600 + 3001)
        self.assertEqual(a["total_cents"], 36000)
        self.assertEqual(a["contributions_cents"], {"comparable": 2400, "new": 24000,
                         "acquired": 0, "exit_or_partial": 0, "web": -3001})
        self.assertEqual(b["contributions_cents"]["exit_or_partial"], -36000)
        self.assertTrue(all(row["residual_cents"] == 0 for row in report.values()))
        self.add("store_register", "R", 2, "regional_pos", "1")
        adjusted = measure(self.db, False)["diagnostics"]["growth_bridge"]["2013"]
        self.assertEqual(adjusted["contributions_cents"]["acquired"], 24000)
        self.assertEqual(adjusted["contributions_cents"]["new"], 0)
        self.assertEqual(adjusted["total_cents"], a["total_cents"])

    def test_coverage_and_ambiguous_observations(self):
        basket = measure(self.db, False)["metrics"]["fixed_basket_cpi"]["2013"]
        self.assertEqual((basket["matched_skus"], basket["coverage_pct"]), (1, 80))
        self.assertTrue(basket["sufficient"])
        self.assertEqual(basket["observed_pct"], 5)
        self.db.execute("UPDATE price_book_item SET list_price = 1200 WHERE version_id = '2013-2' AND sku = 'A'")
        self.db.execute("DELETE FROM ledger_line WHERE entry_id = 'R2' AND line_no = 1")
        report = measure(self.db, False)
        self.assertEqual(report["diagnostics"]["ambiguous_december_prices"], 1)
        self.assertEqual(report["diagnostics"]["unallocated_refunds"], 1)
        self.assertFalse(report["metrics"]["fixed_basket_cpi"]["2013"]["sufficient"])

    def test_observed_inventory_only(self):
        inventory = observed_inventory(self.db, False)["2012"]
        self.assertEqual((inventory["store_days"], inventory["sku_days"]), (2, 3))
        self.assertEqual(inventory["units_per_observed_store_day"], 6)
        self.assertEqual(inventory["units_per_observed_sku_day"], 4)

    def test_unrounded_gate(self):
        self.assertTrue(_point(Decimal(5), Decimal("3.5"), 1.5, True)["passed"])
        self.assertFalse(_point(Decimal("5.00000001"), Decimal("3.5"), 1.5, True)["passed"])
        self.assertFalse(_point(Decimal(5), Decimal(5), 1, False)["passed"])

    @unittest.skipUnless(os.getenv("WAREHOUSE_TEST_POSTGRES") == "1", "requires a disposable PostgreSQL database")
    def test_postgres_parity(self):
        from tools.load_warehouse import _postgres, _postgres_session
        with _postgres("") as pg:
            _postgres_session(pg)
            for name, table in self.tables.items():
                pg.execute(table_ddl(table, "postgresql").replace("CREATE TABLE", "CREATE TEMP TABLE"))
                with pg.cursor() as cursor, cursor.copy(f"COPY {name} FROM STDIN") as stream:
                    for row in self.db.execute(f"SELECT * FROM {name}"):
                        stream.write_row([logical_value(c, v, "sqlite")
                                          for c, v in zip(table["columns"], row, strict=True)])
            self.assertEqual(measure(self.db, False), measure(pg, True))
            self.assertEqual(observed_inventory(self.db, False), observed_inventory(pg, True))
