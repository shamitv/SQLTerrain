"""Check Phase 2 reproducibility and business evidence from published records."""

import argparse
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zoneinfo import ZoneInfo

from .generate_warehouse import V1, read_json
from .warehouse_contract import load_catalog, render_row


RECEIPT = ("source_id", "store_id", "till_no", "trading_date", "receipt_no")
SALE_REFERENCE = ("sale_source_id", "sale_store_id", "sale_till_no", "sale_trading_date", "sale_receipt_no")
MAY = ("alder_pos", 17, "02", "2016-05-31", "1049")
JUNE = ("alder_pos", 17, "02", "2016-06-01", "1008")
LOST = ("alder_pos", 17, "01", "2015-10-15", "1021")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def columns(row, names):
    return tuple(row[name] for name in names)


def grouped(rows, names):
    groups = defaultdict(list)
    for row in rows:
        groups[columns(row, names)].append(row)
    return groups


def amount(rows, field):
    return sum((Decimal(row[field]) for row in rows), Decimal("0"))


def field_pattern(field, values):
    encoded = (json.dumps(value, ensure_ascii=False).encode() for value in values)
    choices = b"|".join(re.escape(value) for value in encoded)
    return re.compile(b'"' + field.encode() + b'":(?:' + choices + b")(?=[,}])")


class Bundle:
    def __init__(self, root):
        self.root = Path(root)
        self.maintainer = self.root / "maintainer"
        self.analyst = self.root / "analyst"
        self.manifest = read_json(self.maintainer / "manifest.json")
        self.tables = {entry["table"]: entry for entry in self.manifest["tables"]}

    def records(self, table, pattern=None):
        with (self.maintainer / self.tables[table]["path"]).open("rb") as stream:
            for raw in stream:
                if pattern is None or pattern.search(raw):
                    yield json.loads(raw)

    def matching(self, table, field, values):
        return list(self.records(table, field_pattern(field, values)))

    def analyst_bytes(self):
        return {path.relative_to(self.analyst): path.read_bytes()
                for path in self.analyst.rglob("*") if path.is_file()}

    def manifest_digest(self):
        return sha256((self.maintainer / "manifest.json").read_bytes()).hexdigest()

    def dispatches(self):
        return (self.maintainer / "dispatches.jsonl").read_bytes()


def check_repeat(original, repeated):
    require(original.manifest_digest() == repeated.manifest_digest(), "same-input manifests differ")
    require(original.analyst_bytes() == repeated.analyst_bytes(), "same-input analyst files differ")
    require(original.dispatches() == repeated.dispatches(), "same-input physical dispatch evidence differs")


def _verify_reservations(bundle, tables):
    examples = read_json(V1 / "maintainer/fixtures/discovery/common-rows.json")
    for name, rows in examples.items():
        names = [column["name"] for column in tables[name]["columns"]]
        key_end = max(names.index(field) for field in tables[name]["primary_key"]) + 1
        prefixes = []
        for row in rows:
            prefix = render_row({field: row[field] for field in names[:key_end]})
            prefixes.append(prefix if key_end == len(names) else prefix[:-2] + b",")
        pattern = re.compile(b"^(?:" + b"|".join(re.escape(prefix) for prefix in prefixes) + b")")
        order = lambda row: columns(row, tables[name]["primary_key"])
        require(sorted(bundle.records(name, pattern), key=order) == sorted(rows, key=order),
                f"reserved rows changed in {name}")


def _shipment_evidence(bundle, scope):
    groups = grouped(bundle.records("supplier_shipment_update"), ("source_id", "order_id", "order_line_no"))
    order_ids = {key[1] for key in groups}
    purchase_orders = {order["order_id"]: order for order in bundle.matching("purchase_order", "order_id", order_ids)}
    lines = {columns(row, ("order_id", "line_no")): row for row in bundle.matching("purchase_order_line", "order_id", order_ids)}
    arrivals = grouped(bundle.matching("goods_receipt_line", "order_id", order_ids), ("order_id", "order_line_no"))
    receiving_ids = {row["receiving_id"] for rows in arrivals.values() for row in rows}
    physical_receipts = {row["receiving_id"]: row for row in bundle.matching("goods_receipt", "receiving_id", receiving_ids)}
    split, single, unaffected, open_lines = [], [], [], []
    for (source, order, line), rows in sorted(groups.items()):
        events = sorted(rows, key=lambda row: row["update_no"])
        quantities = [event["reported_qty"] for event in events]
        received = arrivals.get((order, line), [])
        scoped = source == scope["source_id"] and all(scope["from"] <= row["reported_at"][:10] <= scope["through"] for row in events)
        order_line = lines[order, line]
        if order_line["line_status"] == "open":
            require(scoped and not received and order_line["ordered_qty"] >= sum(quantities), f"invalid open-line evidence for {order}")
            open_lines.append((order, line, quantities))
            continue
        require(order_line["line_status"] == "closed", f"unexpected line status on {order}")
        received_qty = sum(row["received_qty"] for row in received)
        require(received_qty == order_line["ordered_qty"], f"closed order {order} is short")
        for row in received:
            receipt = physical_receipts[row["receiving_id"]]
            require(receipt["location_id"] == purchase_orders[order]["destination_id"], f"wrong destination on {order}")
            if scoped:
                require(receipt["received_at"][:10] <= scope["through"], f"receipt follows cutoff on {order}")
        evidence = {"order": order, "line": line, "received": received_qty,
                    "sum_delta": sum(quantities) - received_qty, "latest_delta": quantities[-1] - received_qty,
                    "direct_join_received": len(events) * received_qty}
        if not scoped:
            unaffected.append(evidence)
        elif len(quantities) == 1:
            single.append(evidence)
        else:
            require(len(received) > 1, f"expected independent partial arrivals for {order}")
            split.append(evidence)

    require(len(split) >= 4 and len(single) >= 4 and len(unaffected) >= 3, "expected reserved and ordinary partner controls")
    require(all(row["sum_delta"] == row["latest_delta"] == 0 for row in single), "single-delivery control does not reconcile")
    require(all(row["sum_delta"] == 0 and row["latest_delta"] < 0 for row in unaffected), "convention leaked outside its scope")
    supported = [reading for reading in ("sum", "latest") if all(row[f"{reading}_delta"] == 0 for row in split)]
    require(len(supported) == 1, "completed split lines must support exactly one reading")
    other = "latest" if supported[0] == "sum" else "sum"
    require(all(row[f"{other}_delta"] for row in split), "incorrect interpretation agrees on a split line")
    require(open_lines == [("PO-2107-05", 1, [2, 3])], "wrong open-line observations")
    order, line, quantities = open_lines[0]
    answer = sum(quantities) if supported[0] == "sum" else quantities[-1]
    physical = [row for row in map(json.loads, bundle.dispatches().splitlines()) if (row["order_id"], row["line_no"]) == (order, line)]
    require(sum(row["physical_qty"] for row in physical) == answer, "inferred open quantity disagrees with physical dispatches")
    return {"supported_reading": supported[0], "open_line": {"order": order, "line": line, "reports": quantities, "shipped": answer},
            "split_lines": split, "single_controls": single, "outside_scope_controls": unaffected}


def _receipt_evidence(bundle):
    numbers = ("1049", "1008", "1021", "1341", "1342", "1303", "1304")
    receipts, lines, tenders, taxes = (grouped(bundle.matching(name, "receipt_no", numbers), RECEIPT)
                                     for name in ("store_sale_receipt", "store_sale_line", "store_receipt_tender", "store_receipt_tax"))

    def settlement(key):
        return amount(tenders[key], "settled_amount") - amount(tenders[key], "change_amount") - amount(taxes[key], "tax_amount")

    def tier(sale, account_history):
        return [row["tier_name"] for row in account_history if row["source_id"] == sale["customer_source_id"]
                and row["valid_from"] <= sale["sold_at"] and (row["valid_to"] is None or sale["sold_at"] < row["valid_to"])]

    account_history = bundle.matching("customer_tier_history", "customer_no", ("4817",))
    may_receipt, = receipts[MAY]
    june_receipt, = receipts[JUNE]
    require(tier(may_receipt, account_history) == ["Silver"] and tier(june_receipt, account_history) == ["Gold"],
            "effective tier evidence differs from the tutorial")
    may, = lines[MAY]
    june, = lines[JUNE]
    require((may["line_amount"], june["line_amount"], may["discount_amount"], june["discount_amount"]) ==
            ("100.00", "90.00", "10.00", "10.00"), "tutorial POS amounts differ")
    require(settlement(MAY) == settlement(JUNE) == Decimal("90.00"), "tutorial tenders do not reconcile")
    account_ids = bundle.matching("customer_account_mapping", "customer_no", ("4817",))
    require(len({row["customer_id"] for row in account_ids}) == 2, "customer number 4817 conflates two accounts")

    acquired = [key for key in receipts if key[0] == "regional_pos"]
    require(len(acquired) == 4, "missing acquired-store controls")
    gross_deltas = []
    for key in sorted(acquired):
        net = amount(lines[key], "line_amount")
        require(net == settlement(key), f"net reading fails for acquired receipt {key}")
        gross_deltas.append(net - amount(lines[key], "discount_amount") - settlement(key))
    require(sorted(gross_deltas) == [Decimal("-8"), Decimal("-7"), Decimal("0"), Decimal("0")],
            "acquired-store gross reading or controls differ")

    require(all(item["discount_amount"] is None for item in lines[LOST]), "lost basket has a recorded line discount")
    prices = [Decimal(row["line_amount"]) for row in sorted(lines[LOST], key=lambda row: row["line_no"])]
    alternatives = []
    for discounts in ((Decimal(10), Decimal(5)), (Decimal(5), Decimal(10))):
        require(all(0 <= discount <= price for price, discount in zip(prices, discounts, strict=True)), "illegal discount allocation")
        net = [price - discount for price, discount in zip(prices, discounts, strict=True)]
        require(sum(net) == settlement(LOST), "discount allocation conflicts with the settled basket")
        alternatives.append([str(value) for value in net])
    require(alternatives == [["50.00", "35.00"], ["55.00", "30.00"]], "lost-basket prices differ")
    return {"tutorial_merchandise": [str(settlement(MAY)), str(settlement(JUNE))], "tutorial_tiers": ["Silver", "Gold"],
            "acquired_gross_deltas": [str(delta) for delta in gross_deltas],
            "lost_basket_merchandise": str(settlement(LOST)), "possible_line_amounts": alternatives}


def _verify_lost_basket_references(bundle, tables):
    visiting = [("store_sale_receipt", RECEIPT, LOST)]
    visited = set()
    while visiting:
        target = visiting.pop()
        if target in visited:
            continue
        visited.add(target)
        parent_name, parent_fields, parent_key = target
        for table in tables.values():
            for relation in table["foreign_keys"]:
                if relation["table"] != parent_name or tuple(relation["references"]) != parent_fields:
                    continue
                foreign_fields = relation["columns"]
                selector = next((i for i, field in enumerate(foreign_fields) if field.endswith("receipt_no")), 0)
                for row in bundle.matching(table["name"], foreign_fields[selector], (parent_key[selector],)):
                    if columns(row, foreign_fields) == parent_key:
                        fields = tuple(table["primary_key"])
                        visiting.append((table["name"], fields, columns(row, fields)))
    require({name for name, _, _ in visited} == {"store_sale_receipt", "store_sale_line", "store_receipt_tender", "store_receipt_tax"},
            "an additional row references the lost basket and could expose the allocation")


def _stock_refund_and_web(bundle):
    lot = "LT-160530-01"
    received, = bundle.matching("goods_receipt_line", "lot_id", (lot,))
    purchase_line, = bundle.matching("purchase_order_line", "order_id", (received["order_id"],))
    require(purchase_line["ordered_qty"] == received["received_qty"] == 2, "tutorial purchasing quantity differs")
    movements = sorted(bundle.matching("stock_movement", "lot_id", (lot,)), key=lambda row: row["occurred_at"])
    require([row["quantity_delta"] for row in movements] == [2, -1, -1, 1], "kettle lot movements differ")
    require(movements[0]["receiving_id"] == received["receiving_id"] and columns(movements[1], SALE_REFERENCE) == MAY,
            "kettle lot does not trace from the receipt to the May sale")
    closes = {row["trading_date"]: row["on_hand_qty"] for row in bundle.matching("store_inventory_daily", "sku", ("KTL-100",))
              if row["store_id"] == 17}
    require({"2016-06-01", "2016-06-03"} <= closes.keys() and "2016-06-02" not in closes and closes["2016-06-04"] == 0,
            "missing and observed-zero stock controls differ")
    returned, = bundle.matching("return_line", "return_id", (movements[-1]["return_id"],))
    require(columns(returned, SALE_REFERENCE) == MAY and returned["returned_qty"] == 1, "return does not match the May item")
    refund, = bundle.matching("refund", "return_id", (returned["return_id"],))
    entry, = bundle.matching("ledger_entry", "refund_id", (refund["refund_id"],))
    sale_entry, = bundle.matching("ledger_entry", "sale_receipt_no", (MAY[-1],))
    may, = bundle.matching("accounting_period", "period_id", (sale_entry["period_id"],))
    posting = bundle.matching("ledger_line", "entry_id", (entry["entry_id"],))
    require(amount(posting, "debit_amount") == amount(posting, "credit_amount") == Decimal(refund["refund_amount"]) == Decimal("97.20"),
            "return settlement and journal do not reconcile")
    require((sale_entry["period_id"], entry["period_id"]) == ("2016-05", "2016-06") and may["closed_at"] < refund["refunded_at"],
            "return period and May close are inconsistent")

    web_ids = ("WB-210402-01", "WB-210402-02")
    fulfilled = grouped(bundle.matching("outbound_shipment_line", "web_order_id", web_ids), ("web_order_id", "order_line_no"))
    for web in bundle.matching("web_order_line", "web_order_id", web_ids):
        allocated = fulfilled[web["web_order_id"], web["line_no"]]
        require(sum(row["shipped_qty"] for row in allocated) == web["ordered_qty"], "web order allocation has wrong units")
        net = Decimal(web["net_merchandise_amount"])
        expected = (Decimal(150), Decimal(300)) if web["web_order_id"] == web_ids[0] else (Decimal(40), Decimal(40))
        require((net, net * len(allocated)) == expected, "web shipment multiplicity control differs")
    return {"missing_close": "2016-06-02", "observed_zero": "2016-06-04", "refund": refund["refund_amount"],
            "periods": [sale_entry["period_id"], entry["period_id"]], "web_join_revenue": "300.00", "web_line_revenue": "150.00"}


def _ordinary_stock_panel(bundle):
    store, = bundle.matching("location", "location_id", (17,))
    balances = grouped((row for row in bundle.matching("store_inventory_daily", "store_id", (17,))
                        if row["sku"].startswith("AH-")), ("sku",))
    require(len(balances) == {"small": 4, "full": 8}[bundle.manifest["profile"]], "store 17 panel size differs from the recipe")
    first_feed = date.fromisoformat(store["stock_feed_from"])
    last = date.fromisoformat(bundle.manifest["coverage"]["through"])
    expected_dates = {str(first_feed + timedelta(days=offset)) for offset in range((last - first_feed).days + 1)}
    expected_dates.remove("2016-06-02")
    require(all({row["trading_date"] for row in rows} == expected_dates for rows in balances.values()),
            "ordinary daily stock panel misses observations or precedes the feed")

    skus = {sku for sku, in balances}
    lots = {row["lot_id"]: row["sku"] for row in bundle.matching("stock_lot", "sku", skus)}
    zone = ZoneInfo(store["time_zone"])
    changes = defaultdict(int)
    for movement in bundle.records("stock_movement", field_pattern("location_id", (17,))):
        sku = lots.get(movement["lot_id"])
        if sku is not None:
            day = str(datetime.fromisoformat(movement["occurred_at"]).astimezone(zone).date())
            changes[sku, day] += movement["quantity_delta"]
    monthly = {(row["sku"], row["count_date"]): row["counted_qty"]
               for row in bundle.matching("store_inventory_monthly", "store_id", (17,)) if row["sku"] in skus}
    opening = date.fromisoformat(store["opened_on"])
    for (sku,), rows in balances.items():
        observed = {row["trading_date"]: row["on_hand_qty"] for row in rows}
        on_hand = 0
        for offset in range((last - opening).days + 1):
            day = opening + timedelta(days=offset)
            stamp = str(day)
            on_hand += changes[sku, stamp]
            require(on_hand >= 0, f"negative daily lot balance for {sku} on {day}")
            if stamp in expected_dates:
                require(observed[stamp] == on_hand, f"daily movement and close differ for {sku} on {day}")
            if day.month != (day + timedelta(days=1)).month:
                require(monthly.get((sku, stamp)) == on_hand, f"monthly movement and count differ for {sku} on {day}")
    return {"store_id": 17, "ordinary_panel_skus": len(balances), "daily_observations_per_sku": len(expected_dates)}


def verify_pair(event, running, different_seed=None, *, catalog_home=V1):
    recipe = read_json(V1 / "maintainer/profiles.json")
    packages = event.analyst_bytes()
    require(set(packages) == {Path("README.md"), Path("catalog.json")} and packages == running.analyst_bytes(),
            "analyst package includes extra material or differs across realizations")
    for name, data in packages.items():
        require(data == (catalog_home / "analyst" / name).read_bytes(), f"unexpected analyst material in {name}")
        require(all(token not in data for token in (b"PO-2107-05", b"event_quantity", b"running_quantity", b"open_dispatches", b"v01", b"v02")),
                f"scenario disclosure in {name}")
    manifest_inputs = ("profile", "seed", "coverage", "catalog_version", "generator_version")
    require(columns(event.manifest, manifest_inputs) == columns(running.manifest, manifest_inputs), "variant build input mismatch")
    require((event.manifest["variant"], running.manifest["variant"]) == ("v01", "v02"), "supply v01 and then v02")
    require(event.tables.keys() == running.tables.keys(), "table set differs across variants")
    require({name for name in event.tables if event.tables[name] != running.tables[name]} == {"supplier_shipment_update"},
            "variant changes outside supplier messages")
    names = load_catalog(event.analyst / "catalog.json")
    profile = recipe["profiles"][event.manifest["profile"]]
    counts = {name: entry["row_count"] for name, entry in event.tables.items()}
    require(all(counts.values()), "reference bundle has an empty table")
    require((counts["location"], counts["supplier"], counts["product"], counts["customer"]) ==
            (sum(profile["store_counts_by_cohort"]) + 1, profile["supplier_count"], profile["sku_count"], profile["customer_count"]),
            "profile dimension counts differ from the recipe")
    evidence = [_shipment_evidence(bundle, recipe["shipment_scope"]) for bundle in (event, running)]
    require([(item["supported_reading"], item["open_line"]["shipped"]) for item in evidence] == [("sum", 5), ("latest", 3)],
            "paired shipment result differs from the reserved finding")
    _verify_reservations(event, names)
    if different_seed:
        require(event.manifest["profile"] == different_seed.manifest["profile"] and event.manifest["seed"] != different_seed.manifest["seed"],
                "comparison must use the same profile and a different seed")
        require(all(event.tables[name]["sha256"] != different_seed.tables[name]["sha256"]
                    for name in ("store_sale_receipt", "product", "purchase_order")), "ordinary rows did not change with the seed")
        _verify_reservations(different_seed, names)
    _verify_lost_basket_references(event, names)
    return {"profile": event.manifest["profile"], "seed": event.manifest["seed"], "tables": len(counts), "rows": sum(counts.values()),
            "row_counts": counts, "manifest_sha256": {"v01": event.manifest_digest(), "v02": running.manifest_digest()},
            "shipment_evidence": dict(zip(("v01", "v02"), evidence, strict=True)), "sales": _receipt_evidence(event),
            "stock_and_finance": _stock_refund_and_web(event), "ordinary_stock_panel": _ordinary_stock_panel(event)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", required=True, type=Path)
    parser.add_argument("--running", required=True, type=Path)
    parser.add_argument("--repeat-event", type=Path)
    parser.add_argument("--repeat-running", type=Path)
    parser.add_argument("--different-seed", type=Path)
    args = parser.parse_args(argv)
    try:
        event, running = Bundle(args.event), Bundle(args.running)
        if args.repeat_event:
            check_repeat(event, Bundle(args.repeat_event))
        if args.repeat_running:
            check_repeat(running, Bundle(args.repeat_running))
        report = verify_pair(event, running, Bundle(args.different_seed) if args.different_seed else None)
    except (OSError, ValueError, KeyError) as error:
        print(f"Reference verification failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
