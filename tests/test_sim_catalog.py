"""The approved content can change copy, but it cannot change accounting or case rows."""

from contextlib import closing
from copy import deepcopy
import csv
from datetime import date
import json
import sqlite3
import unittest

from tools.reference_bundle import RowSpool
from tools.reference_population import DAY, Draws, money
from tools.simulation.catalog import build_catalog, campaign_name, street_names, supplier_terms
from tools.simulation.content import CONTENT, Family, approved_content, families, validate_content
from tools.simulation.market import END, ROOT, START
from tools.warehouse_contract import encode_row, load_catalog


class ContentTest(unittest.TestCase):
    def test_validate_drafts(self):
        self.assertEqual(len(set(street_names())), 128)
        self.assertEqual(len({campaign_name(i) for i in range(1, 13)}), 12)
        for key, index, phrase in (("collections", 1, "Harbor Stripe"), ("streets", 0, "Missing Suffix"),
                                   ("copy", "TEA", "Certified organic."),
                                   ("copy", "BATH", "Check the tutorial."),
                                   ("copy", "POT", "Download our app."),
                                   ("copy", "MUG", "Buy for $25.")):
            with self.subTest(phrase=phrase), self.assertRaises(ValueError):
                draft = deepcopy(approved_content())
                draft[key][index] = phrase
                validate_content(draft)
        with self.assertRaises(ValueError):
            validate_content(dict(approved_content(), prices={}))
        draft = deepcopy(approved_content())
        draft["copy"].pop("TEA")
        with self.assertRaises(ValueError):
            validate_content(draft)

    def test_family_rules(self):
        with (CONTENT / "families-1.csv").open(encoding="utf-8") as stream:
            towel = next(csv.DictReader(stream))
        self.assertEqual(Family.parse(towel).family, "tea towels")
        for patch in ({"materials": "STONEWARE:100"}, {"materials": "COTTON:99"},
                      {"finish_group": "hardware"}, {"case_units": "0"}, {"case_mm": "210x120"},
                      {"low_cents": "9000"}, {"first_year": "1990"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                Family.parse(dict(towel, **patch))


class CatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_catalog(ROOT / "analyst/catalog.json")
        cls.reserved = json.loads((ROOT.parent / "v1/maintainer/fixtures/discovery/common-rows.json").read_bytes())

    def build(self, count=51, suppliers=8, seed=2002):
        spool = RowSpool(self.enterContext(closing(sqlite3.connect(":memory:"))), self.tables)
        for table in ("supplier", "product", "source_item", "product_mapping"):
            for row in self.reserved[table]:
                spool.add_row(table, row)
        products = build_catalog(spool, Draws(seed), count, suppliers, self.reserved)
        return products, spool

    def test_catalog_grain_and_history(self):
        products, spool = self.build()
        for table in spool.pending:
            for row in spool.records(table):
                encode_row(self.tables[table], row)
        self.assertEqual(len(list(spool.records("supplier"))), 8)
        for table in ("product", "product_variant", "product_pack", "product_catalog_listing"):
            self.assertEqual(len(list(spool.records(table))), 51)
        self.assertEqual(len(products), 48)
        self.assertEqual(len(set(p.name for p in products.values())), 48)
        self.assertEqual(sum(p.sku.startswith("AH-") for p in products.values()), 48)
        self.assertFalse(list(spool.records("source_item_import", ("regional_pos", "R70108"))))
        self.assertFalse(list(spool.records("source_item_import", ("regional_pos", "R202"))))
        for row in spool.records("product_mapping"):
            if row["sku"] not in products:
                self.assertIn(row, self.reserved["product_mapping"])
                continue
            product = products[row["sku"]]
            region = row["source_id"] == "regional_pos"
            self.assertEqual(row["local_item_code"], ("R" if region else "A") + product.sku[3:])
            self.assertEqual(row["valid_from"], str(max(date(2018, 1, 1) if region else START, product.start)))
            self.assertEqual(row["valid_to"], str(product.end) if product.end <= END else None)

    def test_coverage_turnover_and_replay(self):
        products, spool = self.build(180, 24)
        self.assertEqual(set(p.family for p in products.values()), {r.family for r in families()})
        self.assertTrue(any(p.end <= END for p in products.values()))
        self.assertTrue(any(p.start > START for p in products.values()))
        for day in {START, END, *(p.end for p in products.values() if p.end <= END)}:
            active = [p for p in products.values() if p.start <= day < p.supply_end]
            self.assertGreater(len(active), .4 * len(products))
            self.assertEqual(len({p.department for p in active}), 5)
        for row in spool.records("product_substitute"):
            left, right = (products[row[k]] for k in ("sku", "substitute_sku"))
            self.assertNotEqual(left, right)
            self.assertEqual(left.family, right.family)
            self.assertTrue(max(left.start, right.start) <= date.fromisoformat(row["approved_on"])
                            < min(left.end, right.end))
        smaller, _ = self.build()
        self.assertEqual(smaller, self.build()[0])
        self.assertNotEqual(smaller, self.build(seed=2003)[0])

    def test_rebid_quotes_pack_and_sell_through(self):
        products, spool = self.build()
        a, b = products["AH-00001"], products["AH-00002"]
        self.assertIn("Harbor Stripe Cotton Tea Towel, Indigo", a.name)
        self.assertIn("Sage", b.name)
        self.assertEqual((a.cents, a.start, a.end), (b.cents, START, END + DAY))
        self.assertNotEqual(a.supplier_on(a.switch - DAY), a.supplier_on(a.switch))
        day = a.switch
        article = f"SI-{a.supplier_on(day)}-{a.sku}"
        quote, = [r for r in spool.records("supplier_item_quote")
                  if r["supplier_item_id"] == article and r["effective_from"] == str(day)]
        self.assertEqual(quote["unit_cost"], money(a.cost_on(day)))
        bulk, = spool.records("supplier_cost_break", (quote["quote_id"],))
        self.assertEqual(bulk["unit_cost"], money(a.cost_on(day, bulk["threshold_units"])))
        self.assertLess(a.cost_on(day, bulk["threshold_units"]), a.cost_on(day))
        term, = spool.records("supplier_agreement_term", (f"AGR-{a.supplier_on(day)}",))
        self.assertEqual(term["days"], supplier_terms(a.supplier_on(day)))
        retired = next(p for p in products.values() if p.end <= END)
        self.assertEqual(retired.end - retired.supply_end, 30 * DAY)
        with self.assertRaises(ValueError):
            retired.cost_on(retired.supply_end)
