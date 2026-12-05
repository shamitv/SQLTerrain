from contextlib import closing
import sqlite3
import unittest

from tools.expansion_schema import ROOT, TARGET, catalog_text, catalogs
from tools.reference_bundle import RowSpool
from tools.verify_expansion import KeyPrefixes, _check_protected_evidence, _migration
from tools.verify_reference import LOST, RECEIPT
from tools.warehouse_contract import load_catalog, render_row


class RecordFixture:
    def __init__(self, tables):
        self.tables = tables

    def records(self, name, pattern=None):
        for row in self.tables[name]:
            if pattern is None or pattern.search(render_row(row)):
                yield row


def migration_fixture():
    sales, tenders, taxes = [], [], []
    for trading, identity, net in (("2022-05-04", "a", 10), ("2022-05-18", "b", 20), ("2022-06-03", "c", 30)):
        receipt = dict(zip(RECEIPT, ("regional_pos", 3000, "03", trading, identity), strict=True))
        sales.append({**receipt, "line_no": 1, "local_item_code": "R00001", "quantity": 1,
                      "line_amount": f"{net}.00", "discount_amount": "0.00"})
        tenders.append({**receipt, "tender_no": 1, "settled_amount": f"{net + 4}.00", "change_amount": "2.00"})
        taxes.append({**receipt, "tax_no": 1, "tax_amount": "2.00"})
    rows = {
        "regional_pos_feed_file": [{"file_id": "file-1", "reporting_source_id": "regional_sales_batch",
                                    "loaded_at": "2022-05-30T07:00:00.000000Z"}],
        "regional_pos_stream_batch": [{"stream_batch_id": "batch-1", "reporting_source_id": "regional_sales_stream",
                                       "loaded_at": "2022-06-13T07:00:00.000000Z"}],
        "regional_pos_feed_file_line": [{"file_id": "file-1", "record_no": i, **item} for i, item in enumerate(sales[:2], 1)],
        "regional_pos_stream_line": [{"stream_batch_id": "batch-1", "stream_offset": i, **item} for i, item in enumerate(sales[1:], 1)],
    }
    return RecordFixture({"store_sale_line": sales, "store_receipt_tender": tenders, "store_receipt_tax": taxes}), rows


class WarehouseExpansionTest(unittest.TestCase):
    def test_catalog_preserves_history_and_has_200_business_tables(self):
        old, expanded, processes = catalogs()
        self.assertEqual(expanded["tables"][:38], old["tables"])
        self.assertEqual(len(processes), 163)
        self.assertEqual(sum(TARGET.values()), 200)
        path = ROOT / "v1.2/analyst/catalog.json"
        self.assertEqual(len(load_catalog(path)), 201)
        self.assertEqual(path.read_text(encoding="utf-8"), catalog_text(expanded))

    def test_spool_prefix_bounds_and_numeric_keys(self):
        source = load_catalog(ROOT / "v1.1/analyst/catalog.json")
        with closing(sqlite3.connect(":memory:")) as database:
            spool = RowSpool(database, {"store_inventory_daily": source["store_inventory_daily"]})
            for store in (20, 2, 3):
                for day in ("2022-05-05", "2022-05-02", "2022-05-03"):
                    spool.add("store_inventory_daily", store, "A", day, 4)
            selected = spool.records("store_inventory_daily", (2, "A"), start="2022-05-02", through="2022-05-03")
            self.assertEqual([r["trading_date"] for r in selected], ["2022-05-02", "2022-05-03"])
            limited = spool.records("store_inventory_daily", (), start=2, through=3, limit=4)
            self.assertEqual([r["store_id"] for r in limited], [2, 2, 2, 3])

    def test_migration_reconciles_once_against_tax_adjusted_tenders(self):
        bundle, tables = migration_fixture()
        report = _migration(bundle, tables)
        self.assertEqual((report["file_only_lines"], report["overlap_lines"], report["stream_only_lines"]), (1, 1, 1))
        self.assertEqual((report["deduplicated_net"], report["append_net"], report["appended_overstatement"]),
                         ("60.00", "80.00", "20.00"))
        bundle.tables["store_receipt_tender"][1]["change_amount"] = "3.00"
        with self.assertRaisesRegex(ValueError, "independently settled receipt"):
            _migration(bundle, tables)

    def test_evidence_prefix_requires_a_field_boundary(self):
        prefixes = KeyPrefixes(("store_id",), ((3,), (1000,)))
        self.assertTrue(prefixes.search(b'{"store_id":3,"receipt_no":"A"}\n'))
        self.assertTrue(prefixes.search(b'{"store_id":1000}\n'))
        self.assertFalse(prefixes.search(b'{"store_id":3000,"receipt_no":"A"}\n'))

    def test_migration_rejects_a_duplicate_issuing_line_with_a_new_load_key(self):
        bundle, tables = migration_fixture()
        rows = tables["regional_pos_feed_file_line"]
        rows.append({**rows[0], "record_no": 3})
        with self.assertRaisesRegex(ValueError, "duplicate evidence"):
            _migration(bundle, tables)

    def test_additional_joins_cannot_expose_the_lost_discount_or_open_order(self):
        report = {"sales": {"lost_basket_merchandise": "85.00", "possible_line_amounts": [["50.00", "35.00"], ["55.00", "30.00"]]}}
        scope = {"sales_campaign": []}
        _check_protected_evidence(scope, report)
        cases = ((dict(zip(RECEIPT, LOST, strict=True)), "new business-key path"),
                 ({"order_id": "PO-2107-05"}, "additional evidence on the open order"))
        for unsafe, message in cases:
            with self.subTest(unsafe=unsafe), self.assertRaisesRegex(ValueError, message):
                _check_protected_evidence({**scope, "extra_detail": [unsafe]}, report)
