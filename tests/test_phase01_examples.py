from collections import defaultdict
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from tools import warehouse_contract as contract


ROOT = Path(__file__).resolve().parents[1] / "contract/v1"
ANALYST = ROOT / "analyst"
MAINTAINER = ROOT / "maintainer"
FIXTURES = MAINTAINER / "fixtures/discovery"
RECEIPT_KEY = ("source_id", "store_id", "till_no", "trading_date", "receipt_no")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def key(row, fields):
    return tuple(row[field] for field in fields)


def group(rows, fields):
    groups = defaultdict(list)
    for row in rows:
        groups[key(row, fields)].append(row)
    return groups


def money(rows, field):
    return sum(Decimal(row[field]) for row in rows)


def create_bundle(root, tables, rows, profile, variant):
    table_dir = root / "tables"
    table_dir.mkdir(parents=True)
    entries = []
    for name, table in sorted(tables.items()):
        ordered = sorted(rows[name], key=lambda row: contract.primary_key(table, row))
        contents = b"".join(contract.encode_row(table, row) for row in ordered)
        path = table_dir / f"{name}.jsonl"
        path.write_bytes(contents)
        entries.append({"table": name, "path": path.relative_to(root).as_posix(),
                        "row_count": len(ordered), "sha256": hashlib.sha256(contents).hexdigest()})
    manifest = {"catalog_version": profile["catalog_version"], "generator_version": "phase01-fixture-1",
                "profile": "small", "seed": profile["reference_seed"], "variant": variant,
                "coverage": profile["coverage"], "tables": entries}
    path = root / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return path


class Phase01ExamplesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = contract.load_catalog(ANALYST / "catalog.json")
        cls.profiles = read_json(MAINTAINER / "profiles.json")
        cls.shared = read_json(FIXTURES / "common-rows.json")
        cls.updates = read_json(FIXTURES / "shipment-updates.json")

    def test_publish_both_contract_examples(self):
        self.assertEqual(set(self.updates), set(self.profiles["variants"]))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            packages = []
            counts = []
            for variant, updates in self.updates.items():
                destination = root / variant
                rows = {**self.shared, "supplier_shipment_update": updates}
                manifest = create_bundle(destination / "maintainer", self.tables, rows, self.profiles, variant)
                repeat = create_bundle(root / "repeat" / variant, self.tables, rows, self.profiles, variant)
                self.assertEqual(manifest.read_bytes(), repeat.read_bytes())
                public_dir = shutil.copytree(ANALYST, destination / "analyst")
                packages.append({path.relative_to(public_dir).as_posix(): path.read_bytes()
                                 for path in public_dir.rglob("*") if path.is_file()})
                result = contract.validate_bundle(public_dir / "catalog.json", manifest)
                self.assertEqual(result, (33, 168))
                counts.append({entry["table"]: entry["sha256"] for entry in read_json(manifest)["tables"]})
            self.assertEqual(packages[0], packages[1])
            self.assertEqual(set(packages[0]), {"catalog.json", "README.md"})
            changed = {name for name, digest in counts[0].items() if digest != counts[1][name]}
            self.assertEqual(changed, {"supplier_shipment_update"})
            for contents in packages[0].values():
                for disclosure in (b"event_quantity", b"running_quantity", b"open_dispatches", b"PO-2107-05",
                                   b"MSG-2107-05", b"1021", b"4817", b"v01", b"v02", b"maintainer/"):
                    self.assertNotIn(disclosure, contents)

    def test_completed_lines_support_opposite_rules(self):
        scope = self.profiles["shipment_scope"]
        order_lines = {key(row, ("order_id", "line_no")): row for row in self.shared["purchase_order_line"]}
        receipts = group(self.shared["goods_receipt_line"], ("order_id", "order_line_no"))
        orders = {row["order_id"]: row for row in self.shared["purchase_order"]}
        receiving = {row["receiving_id"]: row for row in self.shared["goods_receipt"]}
        open_sequences = []
        answers = []
        both_readings = []
        for variant, updates in sorted(self.updates.items()):
            source_groups = group(updates, ("source_id", "order_id", "order_line_no"))
            split_deltas = []
            singles = 0
            unaffected = []
            open_lines = []
            for (source, order, line), messages in sorted(source_groups.items()):
                ordered = sorted(messages, key=lambda row: row["update_no"])
                quantities = [row["reported_qty"] for row in ordered]
                self.assertTrue(all(scope["from"] <= row["reported_at"][:10] <= scope["through"] for row in ordered))
                line_record = order_lines[order, line]
                received = receipts.get((order, line), [])
                if line_record["line_status"] == "open":
                    self.assertEqual(source, scope["source_id"])
                    self.assertGreaterEqual(line_record["ordered_qty"], sum(quantities))
                    self.assertEqual(received, [])
                    open_lines.append(quantities)
                    continue
                self.assertEqual(line_record["line_status"], "closed")
                self.assertTrue(all(receiving[item["receiving_id"]]["location_id"] == orders[order]["destination_id"]
                                    and receiving[item["receiving_id"]]["received_at"][:10] <= scope["through"]
                                    for item in received))
                delivered = sum(item["received_qty"] for item in received)
                self.assertEqual(delivered, line_record["ordered_qty"])
                deltas = (sum(quantities) - delivered, quantities[-1] - delivered)
                if source != scope["source_id"]:
                    unaffected.append(deltas)
                elif len(quantities) == 1:
                    singles += 1
                    self.assertEqual(deltas, (0, 0))
                else:
                    self.assertGreater(len(received), 1)
                    split_deltas.append(deltas)

            minimum = self.profiles["required_examples_per_profile"]
            self.assertGreaterEqual(singles, minimum["completed_single_partner_lines"])
            self.assertGreaterEqual(len(split_deltas), minimum["completed_split_partner_lines"])
            self.assertGreaterEqual(len(unaffected), minimum["unaffected_partner_lines"])
            self.assertEqual(unaffected, [(0, -1)])
            self.assertEqual(len(open_lines), 1)
            quantities = open_lines[0]
            open_sequences.append(quantities)
            supported = [index for index in range(2) if all(delta[index] == 0 for delta in split_deltas)]
            self.assertEqual(len(supported), 1)
            answer = (sum(quantities), quantities[-1])[supported[0]]
            self.assertEqual(answer, sum(self.profiles["variants"][variant]["open_dispatches"]))
            answers.append(answer)
            both_readings.append(split_deltas)
        self.assertEqual(open_sequences, [[2, 3], [2, 3]])
        self.assertEqual(answers, [5, 3])
        self.assertEqual(both_readings, [[(0, -3), (0, -2)], [(3, 0), (2, 0)]])

    def test_fixed_tutorial_and_stock_ledger_trace(self):
        receipts = group(self.shared["store_sale_receipt"], RECEIPT_KEY)
        lines = group(self.shared["store_sale_line"], RECEIPT_KEY)
        movements = group(self.shared["stock_movement"], ("lot_id",))
        ledger = group(self.shared["ledger_line"], ("entry_id",))
        tiers = self.shared["customer_tier_history"]
        may_key = ("alder_pos", 17, "02", "2016-05-31", "1049")
        june_key = ("alder_pos", 17, "02", "2016-06-01", "1008")
        for sale_key, expected, gross in ((may_key, "Silver", True), (june_key, "Gold", False)):
            receipt, = receipts[sale_key]
            line, = lines[sale_key]
            amount = Decimal(line["line_amount"])
            discount = Decimal(line["discount_amount"])
            self.assertEqual(discount, Decimal("10.00"))
            self.assertEqual(amount - discount if gross else amount, Decimal("90.00"))
            applicable = [row["tier_name"] for row in tiers if
                          (row["source_id"], row["customer_no"]) == (receipt["customer_source_id"], receipt["customer_no"])
                          and row["valid_from"] <= receipt["sold_at"]
                          and (row["valid_to"] is None or receipt["sold_at"] < row["valid_to"])]
            self.assertEqual(applicable, [expected])
        alder = [row for row in tiers if row["source_id"] == "alder_loyalty"]
        self.assertEqual(alder[0]["valid_to"], alder[1]["valid_from"])
        self.assertEqual(alder[1]["valid_from"], "2016-06-01T04:00:00.000000Z")
        balances = {row["trading_date"]: row["on_hand_qty"] for row in self.shared["store_inventory_daily"]
                    if (row["store_id"], row["sku"]) == (17, "KTL-100")}
        self.assertIn("2016-06-01", balances)
        self.assertIn("2016-06-03", balances)
        self.assertNotIn("2016-06-02", balances)
        self.assertEqual(balances["2016-06-04"], 0)
        received, = [row for row in self.shared["goods_receipt_line"] if row["order_id"] == "PO-160527-01"]
        lot_movements = sorted(movements[received["lot_id"],], key=lambda row: row["occurred_at"])
        self.assertEqual([row["quantity_delta"] for row in lot_movements], [2, -1, -1, 1])
        self.assertEqual(lot_movements[0]["receiving_id"], received["receiving_id"])
        original_fields = ("sale_source_id", "sale_store_id", "sale_till_no", "sale_trading_date", "sale_receipt_no")
        self.assertEqual(key(lot_movements[1], original_fields), may_key)
        returned, = self.shared["return_line"]
        self.assertEqual(key(returned, original_fields), may_key)
        self.assertEqual(returned["return_id"], lot_movements[-1]["return_id"])
        refund, = self.shared["refund"]
        self.assertEqual(refund["return_id"], returned["return_id"])
        entry, = [row for row in self.shared["ledger_entry"] if row["refund_id"] == refund["refund_id"]]
        sale_entry, = [row for row in self.shared["ledger_entry"] if key(row, original_fields) == may_key]
        self.assertEqual((sale_entry["period_id"], entry["period_id"]), ("2016-05", "2016-06"))
        sale_period, = [row for row in self.shared["accounting_period"] if row["period_id"] == sale_entry["period_id"]]
        self.assertLess(sale_period["closed_at"], refund["refunded_at"])
        postings = ledger[entry["entry_id"],]
        self.assertEqual(money(postings, "debit_amount"), money(postings, "credit_amount"))
        self.assertEqual(money(postings, "debit_amount"), Decimal(refund["refund_amount"]))

    def test_discount_readings_and_lost_allocation(self):
        lines = group(self.shared["store_sale_line"], RECEIPT_KEY)
        tax = group(self.shared["store_receipt_tax"], RECEIPT_KEY)
        tenders = group(self.shared["store_receipt_tender"], RECEIPT_KEY)
        regional_controls = [0, 0]
        for receipt, items in lines.items():
            if receipt[0] != "regional_pos":
                continue
            merchandise = money(tenders[receipt], "settled_amount") - money(tenders[receipt], "change_amount") - money(tax[receipt], "tax_amount")
            recorded = money(items, "line_amount")
            discount = money(items, "discount_amount")
            self.assertEqual(recorded, merchandise)
            if discount:
                self.assertNotEqual(recorded - discount, merchandise)
                regional_controls[0] += 1
            else:
                self.assertEqual(recorded - discount, merchandise)
                regional_controls[1] += 1
        self.assertEqual(regional_controls, [2, 2])

        lost = ("alder_pos", 17, "01", "2015-10-15", "1021")
        self.assertEqual([row["discount_amount"] for row in lines[lost]], [None, None])
        gross = [Decimal(row["line_amount"]) for row in lines[lost]]
        observed = money(tenders[lost], "settled_amount") - money(tenders[lost], "change_amount")
        basket_tax = money(tax[lost], "tax_amount")
        examples = [(Decimal(10), Decimal(5)), (Decimal(5), Decimal(10))]
        first_nets = []
        for allocation in examples:
            self.assertTrue(all(0 <= discount <= price for price, discount in zip(gross, allocation, strict=True)))
            net = [price - discount for price, discount in zip(gross, allocation, strict=True)]
            self.assertEqual(sum(net) + basket_tax, observed)
            first_nets.append(net[0])
        self.assertEqual(observed - basket_tax, Decimal("85.00"))
        self.assertEqual(first_nets, [Decimal("50.00"), Decimal("55.00")])

        related = {"store_sale_receipt"}
        pending = [("store_sale_receipt", RECEIPT_KEY, lost)]
        visited = set()
        while pending:
            record = pending.pop()
            if record in visited:
                continue
            visited.add(record)
            target, fields, target_key = record
            for name, table in self.tables.items():
                for relation in table["foreign_keys"]:
                    if relation["table"] != target or tuple(relation["references"]) != fields:
                        continue
                    for row in self.shared.get(name, []):
                        if key(row, relation["columns"]) == target_key:
                            related.add(name)
                            pending.append((name, tuple(table["primary_key"]), contract.primary_key(table, row)))
        self.assertEqual(related, {"store_sale_receipt", "store_sale_line", "store_receipt_tender", "store_receipt_tax"})

    def test_split_web_shipments_preserve_order_grain(self):
        shipments = group(self.shared["outbound_shipment_line"], ("web_order_id", "order_line_no"))
        for order_line in self.shared["web_order_line"]:
            allocations = shipments[key(order_line, ("web_order_id", "line_no"))]
            self.assertEqual(sum(row["shipped_qty"] for row in allocations), order_line["ordered_qty"])
            original = Decimal(order_line["net_merchandise_amount"])
            naive = sum(original for _ in allocations)
            if order_line["ordered_qty"] > 1:
                self.assertEqual((naive, original), (Decimal("300.00"), Decimal("150.00")))
            else:
                self.assertEqual(naive, original)
