"""Operational evidence at shipment, tender, return and period boundaries."""

from contextlib import closing
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from tools.generate_warehouse import generate
from tools.load_warehouse import Bundle, load_sqlite
from tools.reference_bundle import RowSpool
from tools.reference_population import Draws, ZONE, local_instant
from tools.simulation.financial_checks import check
from tools.simulation.market import END, ROOT
from tools.simulation.operations import Operations
from tools.warehouse_contract import encode_row, load_catalog


class OperationsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_catalog(ROOT / "analyst/catalog.json")

    def setUp(self):
        db = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.spool = RowSpool(db, self.tables)
        self.ops = Operations(self.spool, Draws(2002), END)

    def rows(self, table, *key):
        result = list(self.spool.records(table, key))
        for row in result:
            encode_row(self.tables[table], row)
        return result

    def test_split_shipment_issues_and_web_charge(self):
        at = local_instant(date(2023, 4, 4), 16)
        self.ops.dispatch("WEB", "A", 101, at, [(1, 1, "A", 2, 250), (2, 2, "B", 1, 500)], 2)
        self.ops.dispatch("WEB", "B", 17, at, [(1, 1, "A", 1, 250)], 3)
        self.ops.charge("WEB", at, 5089)
        self.assertEqual([a["allocated_qty"] for a in self.rows("fulfillment_allocation")], [2, 1, 1])
        self.assertEqual([a["packed_qty"] for a in self.rows("shipment_package_item")], [2, 1, 1])
        self.assertEqual([a["picked_units"] for a in self.rows("warehouse_pick_confirmation")], [2, 1, 1])
        self.assertGreater(self.rows("package_weight_observation")[0]["gross_g"], 1000)
        wave = self.rows("warehouse_pick_wave")[0]
        picked = self.rows("warehouse_pick_confirmation")[0]
        package = self.rows("shipment_package")[0]
        self.assertLess(wave["wave_at"], picked["confirmed_at"])
        self.assertLess(picked["confirmed_at"], package["packed_at"])
        self.assertLess(package["packed_at"], at)
        charge, = self.rows("web_payment_charge")
        cleared, = self.rows("web_payment_settlement")
        self.assertEqual((charge["charged_amount"], cleared["settled_amount"]), ("50.89", "50.89"))
        self.assertEqual(charge["charge_id"], cleared["charge_id"])
        self.assertGreater(cleared["settled_at"], charge["charged_at"])

    def test_carrier_promises_retries_and_missing_signatures(self):
        day = date(2023, 3, 11)
        at = local_instant(day, 17)
        elapsed = {}
        for i in range(100):
            delivered = self.ops.dispatch(str(i), str(i), 101, at, [(1, 1, "A", 1, 500)], 2)
            elapsed[f"PA-{i}"] = (datetime.fromisoformat(delivered).astimezone(ZONE).date() - day).days
            scans = self.rows("parcel_tracking_event", f"PA-{i}")
            self.assertEqual((scans[0]["scanned_at"], scans[-1]["scanned_at"]), (at, delivered))
            stamps = [s["scanned_at"] for s in scans]
            self.assertEqual(stamps, sorted(set(stamps)))
        attempts = self.rows("parcel_delivery_attempt")
        delivered = {a["attempt_id"] for a in attempts if a["outcome"] == "delivered"}
        proofs = {p["attempt_id"] for p in self.rows("parcel_delivery_proof")}
        self.assertGreater(len(attempts), len(delivered))
        self.assertEqual(len(delivered), 100)
        self.assertTrue(proofs and proofs < delivered)
        self.assertEqual({s["promised_days"] for s in self.rows("parcel_service")}, {2})
        self.assertTrue(min(elapsed.values()) < 2 < max(elapsed.values()))
        reviews = {r["parcel_id"]: r["elapsed_days"] for r in self.rows("carrier_performance_review")}
        self.assertEqual(elapsed, reviews)

    def test_pickup_and_disposition(self):
        at = local_instant(date(2022, 4, 14), 11)
        self.ops.reservation("R", at)
        self.assertFalse(self.rows("pickup_counter_check"))
        self.ops.pickup("P", local_instant(date(2022, 4, 16), 14))
        notice, = self.rows("pickup_notification")
        counter, = self.rows("pickup_counter_check")
        self.assertLess(notice["sent_at"], counter["checked_at"])
        self.assertFalse(self.rows("parcel_label"))
        self.ops.returned("old", "M1", local_instant(date(2018, 1, 1), 14), "fit")
        self.ops.returned("current", "M2", at, "fit")
        self.ops.returned("open", None, at, "damage")
        self.assertEqual({r["disposition_code"] for r in self.rows("return_disposition")}, {"hold", "restock"})
        restocked, = self.rows("return_restock_confirmation")
        self.assertEqual(restocked["movement_id"], "M2")

    def test_hold_deadline_preserves_local_hour_across_clock_change(self):
        self.ops.reservation("DST", local_instant(date(2024, 3, 8), 14))
        slot, = self.rows("pickup_hold_slot")
        self.assertEqual(slot["expires_at"], local_instant(date(2024, 3, 13), 14))

    def test_daily_tenders_use_the_whole_key_and_split_routes(self):
        friday = date(2025, 1, 3)
        stamp = local_instant(friday, 20)
        self.assertNotEqual(stamp[:10], str(friday))  # UTC date differs from trading date.
        for till, part, kind, net in (("01", 1, "cash", 500), ("01", 2, "card", 825), ("02", 1, "card", 1235)):
            self.ops.tender(("pos", 17, till, str(friday), "1"), stamp, part, net, kind)
        self.ops.finish()
        self.assertEqual(len(self.rows("tender_settlement_item")), 3)
        deposits = self.rows("bank_statement_line")
        self.assertEqual(sorted(r["cleared_amount"] for r in deposits), ["20.60", "5.00"])
        self.assertTrue(all(r["posted_on"] >= "2025-01-06" for r in deposits))
        self.assertEqual(sum(Decimal(r["variance"]) for r in self.rows("cash_reconciliation")), 0)

    def test_cutoff_separates_promises_postings_and_settlements(self):
        old, now = local_instant(date(2025, 6, 5), 10), local_instant(END, 16)
        self.spool.add("accounting_period", "2025-05", "2025-05-01", "2025-06-01", old)
        self.spool.add("accounting_period", "2025-12", "2025-12-01", "2026-01-01", None)
        self.ops.refund("R1", "J1", old, 1000, posted_at=old)
        self.ops.refund("R2", "J2", now, 1000, posted_at=now)
        self.ops.charge("O", now, 2000)
        self.ops.reservation("H", now)
        self.ops.tender(("pos", 17, "01", str(END), "1"), now, 1, 1234, "cash")
        self.assertIsNone(self.ops.dispatch("O", "A", 101, now, [(1, 1, "A", 2, 250)], 2))
        self.ops.finish()
        self.assertEqual(len(self.rows("refund_journal_link")), 2)
        paid, = self.rows("refund_settlement")
        self.assertEqual((paid["instruction_id"], paid["settled_amount"]), ("PY-R1", "10.00"))
        close, = self.rows("accounting_close_event")
        self.assertEqual(close["period_id"], "2025-05")
        self.assertGreater(self.rows("pickup_hold_slot")[0]["expires_at"], now)
        for table in ("web_payment_settlement", "parcel_delivery_attempt", "carrier_performance_review",
                      "tender_settlement_batch", "bank_statement_line"):
            self.assertFalse(self.rows(table))


class FinancialChecksTest(unittest.TestCase):
    def test_reconciliation_detects_individual_document_changes(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        generate(root / "input", "small", 2002, "v01", "2.0.0", preset="pilot")
        path = root / "warehouse.sqlite"
        load_sqlite(Bundle(root / "input"), path, lambda *args: None, lambda stage: None)
        db = self.enterContext(closing(sqlite3.connect(path)))
        result = check(db, False)
        self.assertGreater(result["pending_tenders"], 0)
        self.assertGreater(result["split_tenders"], 0)
        self.assertEqual(result["deposited_cents"] + result["pending_tender_cents"], result["tender_cents"])
        self.assertEqual(result["debit_cents"], result["credit_cents"])
        self.assertEqual(result["posted_refunds"], result["refunds"])
        self.assertEqual(result["pending_refunds"] + result["settled_refunds"], result["refunds"])
        edits = (
            ("receipt tender", "UPDATE store_receipt_tax SET tax_amount=tax_amount+1 WHERE till_no='03'"),
            ("individual cleared tender", "UPDATE tender_settlement_item SET cleared_amount=cleared_amount-1"),
            ("bank deposit", "DELETE FROM cash_reconciliation"),
            ("journal balance", "UPDATE ledger_line SET debit_amount=debit_amount+1 WHERE account_code='sales_returns'"),
            ("refund authorization", "UPDATE refund_settlement SET settled_amount=settled_amount+1"),
            ("returned quantity", "UPDATE return_line SET returned_qty=99"),
            ("web order fulfillment", "UPDATE web_payment_charge SET charged_amount=charged_amount+1"),
            ("daily web journal", "UPDATE ledger_entry SET posting_date='2023-05-27' WHERE entry_id='JE-2023-05-26-web_shop'"),
        )
        for reason, statement in edits:
            with self.subTest(change=reason):
                self.assertGreater(db.execute(statement).rowcount, 0)
                with self.assertRaisesRegex(ValueError, reason):
                    check(db, False)
                db.rollback()
