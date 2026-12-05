"""Verify the expanded coverage and business joins in the published 1.2 bundles."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from graphlib import TopologicalSorter
import json
from pathlib import Path
import sys

from .expansion_rows import RECEIPT_KEY, SALE_LINE_KEY, key
from .expansion_sales import BATCH_SOURCE, BATCH_THROUGH, MIGRATION_FROM, MIGRATION_THROUGH, REGIONAL_ISSUER, REGIONAL_STORE, STREAM_FROM, STREAM_SOURCE
from .expansion_schema import TARGET, catalogs
from .generate_warehouse import V1_1, V1_2, read_json
from .verify_history import verify_history
from .verify_reference import Bundle, LOST, amount, check_repeat, grouped, require
from .warehouse_contract import load_catalog, render_row


ZERO = Decimal(0)
SPLIT_PURCHASE = "PO-210809-D06"
SPLIT_WEB = "WB-210402-01"
SINGLE_WEB = "WB-210402-02"


class KeyPrefixes:
    def __init__(self, fields, values):
        self.by_size = defaultdict(set)
        for value in values:
            prefix = render_row(dict(zip(fields, value, strict=True)))[:-2]
            self.by_size[len(prefix)].add(prefix)
        require(self.by_size, f"expected evidence keys for {fields}")

    def search(self, raw):
        return any(raw[size:size + 1] in (b",", b"}") and raw[:size] in keys for size, keys in self.by_size.items())


def _lookup(bundle, name, fields, values):
    return list(bundle.records(name, KeyPrefixes(fields, values)))


def _index(rows, fields):
    by_key = {}
    for row in rows:
        identity = key(row, fields)
        require(identity not in by_key, f"duplicate evidence at {identity}")
        by_key[identity] = row
    return by_key


def _money(value):
    return f"{value:.2f}"


def _net_settlement(tenders, taxes):
    return amount(tenders, "settled_amount") - amount(tenders, "change_amount") - amount(taxes, "tax_amount")


def _covers(record, day):
    return record["valid_from"] <= day and (record["valid_to"] is None or day < record["valid_to"])


def baseline_evidence(expanded, history):
    require(history.manifest["catalog_version"] == "1.1.0", "expected a 1.1.0 history baseline")
    for field in ("profile", "variant", "seed", "coverage"):
        require(expanded.manifest[field] == history.manifest[field], f"baseline {field} differs")
    differ = sorted(name for name in history.tables if history.tables[name] != expanded.tables[name])
    require(differ == ["source_system"], f"regenerated historical table digests differ: {differ}")
    original = _index(history.records("source_system"), ("source_id",))
    observed = _index(expanded.records("source_system"), ("source_id",))
    require(all(observed[identity] == row for identity, row in original.items())
            and observed.keys() - original.keys() == {(BATCH_SOURCE,), (STREAM_SOURCE,)},
            "historical source rows changed")
    require(expanded.dispatches() == history.dispatches(), "raw historical dispatch observations changed")
    return {"historical_manifest_sha256": history.manifest_digest(),
            "regenerated_table_digests_matched": len(history.tables) - 1, "added_source_rows": 2}


def _coverage(bundle, catalog, previous, processes):
    business = {name: table["domain"] for name, table in catalog.items() if table["domain"] != "reference"}
    counts = Counter(domain for name, domain in business.items() if bundle.tables[name]["row_count"])
    require(counts == TARGET, f"populated business coverage differs: {dict(counts)}")
    require(set(bundle.tables) == catalog.keys(), "manifest and catalog table sets differ")
    expected_fields = {table["name"]: table for table in previous["tables"]}
    require(all(catalog[name] == table for name, table in expected_fields.items()), "a historical table definition changed")
    dependencies = {name: {relation["table"] for relation in table["foreign_keys"]} for name, table in catalog.items()}
    load_order = list(TopologicalSorter(dependencies).static_order())
    added = {}
    process_counts = Counter()
    for name, process in processes.items():
        table = catalog[name]
        rows = list(bundle.records(name))
        require(len(rows) == bundle.tables[name]["row_count"] > 0, f"empty or miscounted expansion relation {name}")
        temporal = [column["name"] for column in table["columns"] if column["type"] in ("date", "timestamp")]
        for row in rows:
            for field in temporal:
                day = row[field][:10]
                require(table["coverage"]["from"] <= day <= table["coverage"]["through"],
                        f"out-of-era {name}.{field} for key {key(row, table['primary_key'])}")
        added[name] = rows
        process_counts[process] += len(rows)
    return added, {"populated_business_tables": sum(counts.values()), "business_tables_by_domain": dict(sorted(counts.items())),
                   "reference_tables": len(catalog) - len(business), "expansion_rows_by_process": dict(sorted(process_counts.items())),
                   "parent_first_table_count": len(load_order),
                   "declared_foreign_keys": sum(len(table["foreign_keys"]) for table in catalog.values())}


def _supply(bundle, rows):
    invoice_lines = rows["supplier_invoice_line"]
    invoices = _index(rows["supplier_invoice"], ("invoice_id",))
    matches = grouped(rows["supplier_invoice_receipt_match"], ("invoice_id", "invoice_line_no"))
    order_keys = [key(line, ("order_id", "order_line_no")) for line in invoice_lines]
    orders = _index(_lookup(bundle, "purchase_order_line", ("order_id", "line_no"), order_keys), ("order_id", "line_no"))
    receipt_keys = [key(match, ("receiving_id", "receipt_line_no")) for group in matches.values() for match in group]
    receipts = _index(_lookup(bundle, "goods_receipt_line", ("receiving_id", "line_no"), receipt_keys), ("receiving_id", "line_no"))
    headers = _index(_lookup(bundle, "goods_receipt", ("receiving_id",), [(row["receiving_id"],) for row in receipts.values()]), ("receiving_id",))
    move_ids = [(f'MV-{row["lot_id"]}',) for row in receipts.values()]
    moves = _index(_lookup(bundle, "stock_movement", ("movement_id",), move_ids), ("movement_id",))
    putaways = _index(rows["stock_putaway"], ("lot_id",))
    signed = None
    for line in invoice_lines:
        po_key = key(line, ("order_id", "order_line_no"))
        order = orders[po_key]
        invoice = invoices[(line["invoice_id"],)]
        require(invoice["currency"] == "USD" and line["unit_cost"] == order["unit_cost"],
                f"invoice contractual cost differs for {po_key}")
        require(Decimal(line["line_amount"]) == Decimal(line["unit_cost"]) * line["billed_qty"], f"incorrect invoice amount {po_key}")
        actual = []
        for match in matches[(line["invoice_id"], line["line_no"])]:
            receipt = receipts[key(match, ("receiving_id", "receipt_line_no"))]
            header = headers[(receipt["receiving_id"],)]
            movement = moves[(f'MV-{receipt["lot_id"]}',)]
            require(key(receipt, ("order_id", "order_line_no")) == po_key and match["matched_qty"] == receipt["received_qty"],
                    f"invoice matched a different receipt grain {po_key}")
            require(key(movement, ("receiving_id", "receiving_line_no", "location_id", "quantity_delta")) ==
                    (receipt["receiving_id"], receipt["line_no"], header["location_id"], receipt["received_qty"]),
                    f"stock movement differs from signed receipt {po_key}")
            require(putaways[(receipt["lot_id"],)]["units"] == receipt["received_qty"], f"putaway quantity differs for {po_key}")
            actual.append((header["received_at"], receipt["received_qty"]))
        total = sum(qty for _, qty in actual)
        require(total == order["ordered_qty"] == line["billed_qty"], f"closed purchase line does not reconcile {po_key}")
        if po_key == (SPLIT_PURCHASE, 1):
            cutoff = "2021-08-12T23:59:59.999999Z"
            so_far = sum(qty for date, qty in actual if date <= cutoff)
            require(len(actual) == 2 and 0 < so_far < total, "split line has no partly open checkpoint")
            signed = {"order_id": SPLIT_PURCHASE, "cutoff": cutoff, "ordered": order["ordered_qty"],
                      "signed_receipts": sorted(actual), "received_by_cutoff": so_far, "open_by_cutoff": total - so_far,
                      "final_received": total, "invoice_amount": line["line_amount"]}
    require(signed is not None, "split purchase witness is absent")
    if bundle.manifest["seed"] == 2002:
        require((signed["ordered"], signed["received_by_cutoff"], signed["open_by_cutoff"], signed["invoice_amount"]) ==
                (11, 7, 4, "220.00"), "fixed-seed split purchase amounts differ")
    corrected = _index(rows["stock_count_adjustment"], ("observation_id",))
    observations = _index(rows["stock_count_observation"], ("observation_id",))
    recounts = _index(rows["stock_count_recount"], ("recount_id",))
    require(all(row["corrected_units"] == recounts[(row["recount_id"],)]["recounted_units"]
                == observations[identity]["counted_units"] + 1 for identity, row in corrected.items()),
            "approved count correction did not retain the independent recount")
    return {**signed, "invoice_lines_checked": len(invoice_lines), "count_corrections_checked": len(corrected)}


def _migration(bundle, rows):
    batch = _index(rows["regional_pos_feed_file_line"], SALE_LINE_KEY)
    stream = _index(rows["regional_pos_stream_line"], SALE_LINE_KEY)
    b_headers = _index(rows["regional_pos_feed_file"], ("file_id",))
    s_headers = _index(rows["regional_pos_stream_batch"], ("stream_batch_id",))
    all_values = ("local_item_code", "quantity", "line_amount", "discount_amount")
    shared_keys = batch.keys() & stream.keys()
    require(all(key(batch[i], all_values) == key(stream[i], all_values) for i in shared_keys),
            "the parallel feeds disagree on a qualified sale line")
    union = {**batch, **stream}
    scope = (REGIONAL_ISSUER, REGIONAL_STORE, "03")
    candidates = bundle.records("store_sale_line", KeyPrefixes(RECEIPT_KEY[:3], (scope,)))
    original = {key(row, SALE_LINE_KEY): row for row in candidates if MIGRATION_FROM <= row["trading_date"] <= MIGRATION_THROUGH}
    require(union.keys() == original.keys(), "the deduplicated regional feeds do not cover the original period")
    require(batch.keys() == {k for k in original if k[3] <= BATCH_THROUGH}
            and stream.keys() == {k for k in original if k[3] >= STREAM_FROM}, "regional coverage by source or week differs")
    require(all(key(row, all_values) == key(original[k], all_values) for k, row in union.items()),
            "reported regional line data differs from the issuing till")
    require(all(b_headers[(r["file_id"],)]["reporting_source_id"] == BATCH_SOURCE for r in batch.values())
            and all(s_headers[(r["stream_batch_id"],)]["reporting_source_id"] == STREAM_SOURCE for r in stream.values()),
            "a regional extract misidentifies its reporting source")
    require(all(h["loaded_at"][:10] <= "2022-05-30" for h in b_headers.values())
            and all(h["loaded_at"][:10] <= "2022-06-13" for h in s_headers.values()), "a regional feed loaded outside its source window")

    receipts = grouped(union.values(), RECEIPT_KEY)
    tenders = grouped(_lookup(bundle, "store_receipt_tender", RECEIPT_KEY, receipts), RECEIPT_KEY)
    taxes = grouped(_lookup(bundle, "store_receipt_tax", RECEIPT_KEY, receipts), RECEIPT_KEY)
    for identity, items in receipts.items():
        require(amount(items, "line_amount") == _net_settlement(tenders[identity], taxes[identity]),
                f"deduplicated regional sale disagrees with independently settled receipt {identity}")
    exclusive_batch = batch.keys() - stream.keys()
    exclusive_stream = stream.keys() - batch.keys()
    require(exclusive_batch and exclusive_stream and shared_keys, "regional migration lacks exclusive or overlap controls")
    net = {identity: Decimal(row["line_amount"]) for identity, row in union.items()}
    totals = {name: sum((net[identity] for identity in group), ZERO) for name, group in (
        ("file_only", exclusive_batch), ("overlap", shared_keys), ("stream_only", exclusive_stream),
    )}
    return {"file_only_lines": len(exclusive_batch), "overlap_lines": len(shared_keys), "stream_only_lines": len(exclusive_stream),
            "file_misses_net": _money(totals["stream_only"]), "stream_misses_net": _money(totals["file_only"]),
            "appended_overstatement": _money(totals["overlap"]), "receipt_count": len(receipts),
            "deduplicated_net": _money(sum(totals.values(), ZERO)),
            "append_net": _money(amount(batch.values(), "line_amount") + amount(stream.values(), "line_amount"))}


def _selling_context(bundle, rows):
    links = rows["store_sale_line_price"]
    line_keys = [key(row, SALE_LINE_KEY) for row in links]
    sale_keys = {identity[:-1] for identity in line_keys}
    sold = _index(_lookup(bundle, "store_sale_line", SALE_LINE_KEY, line_keys), SALE_LINE_KEY)
    headers = _index(_lookup(bundle, "store_sale_receipt", RECEIPT_KEY, sale_keys), RECEIPT_KEY)
    mappings = grouped(bundle.records("product_mapping"), ("source_id", "local_item_code"))
    books = _index(rows["price_book"], ("price_book_id",))
    versions = _index(rows["price_book_version"], ("version_id",))
    prices = _index(rows["price_book_item"], ("version_id", "sku"))
    for linked in links:
        identity = key(linked, SALE_LINE_KEY)
        item, receipt = sold[identity], headers[identity[:-1]]
        source, day = receipt["source_id"], receipt["trading_date"]
        match = [row["sku"] for row in mappings[(source, item["local_item_code"])] if _covers(row, day)]
        version = versions[(linked["version_id"],)]
        book = books[(version["price_book_id"],)]
        price = prices[key(linked, ("version_id", "sku"))]
        amount_paid = Decimal(item["line_amount"])
        is_gross = source == "alder_pos" and day < "2016-06-01"
        gross = amount_paid if is_gross else amount_paid + Decimal(item["discount_amount"])
        require(match == [linked["sku"]] and version["effective_from"] <= day < version["effective_to"]
                and book["location_id"] == receipt["store_id"] and book["currency"] == receipt["currency"]
                and linked["unit_price"] == price["list_price"] and Decimal(linked["unit_price"]) * item["quantity"] == gross,
                f"an ordinary line lacks its effective SKU or price context {identity}")
    awards = rows["loyalty_points_award"]
    account_sales = _index(_lookup(bundle, "store_sale_receipt", RECEIPT_KEY, [key(row, RECEIPT_KEY) for row in awards]), RECEIPT_KEY)
    tiers = grouped(bundle.records("customer_tier_history"), ("source_id", "customer_no"))
    people = grouped(bundle.records("customer_account_mapping"), ("source_id", "customer_no"))
    assessments = _index(rows["loyalty_tier_assessment"], ("assessment_id",))
    seen_people = set()
    for award in awards:
        identity = key(award, RECEIPT_KEY)
        sale = account_sales[identity]
        account = key(award, ("account_source_id", "customer_no"))
        require(account == key(sale, ("customer_source_id", "customer_no")), "loyalty award has the wrong qualified account")
        person = [row["customer_id"] for row in people[account] if _covers(row, sale["sold_at"])]
        tier = [row["tier_name"] for row in tiers[account] if _covers(row, sale["sold_at"])]
        assessment = assessments[(award["award_id"].replace("AW-", "TA-", 1),)]
        require(len(person) == 1 and tier == [assessment["observed_tier"]] and assessment["assessed_at"] == sale["sold_at"]
                and key(assessment, ("source_id", "customer_no")) == account, "loyalty assessment disagrees with the sale-time tier")
        seen_people.add(person[0])
    return {"priced_lines_checked": len(links), "qualified_awards_checked": len(awards),
            "distinct_identified_customers": len(seen_people),
            "priced_lines_by_source": dict(sorted(Counter(row["source_id"] for row in links).items()))}


def _fulfillment(bundle, rows):
    allocations = rows["fulfillment_allocation"]
    ship_keys = [key(row, ("shipment_id", "shipment_line_no")) for row in allocations]
    shipment = _index(_lookup(bundle, "outbound_shipment_line", ("shipment_id", "line_no"), ship_keys),
                      ("shipment_id", "line_no"))
    packages = grouped(rows["shipment_package_item"], ("shipment_id", "shipment_line_no"))
    tasks = _index(rows["warehouse_pick_task"], ("shipment_id", "shipment_line_no"))
    picked = _index(rows["warehouse_pick_confirmation"], ("task_id",))
    order_lines = _index(_lookup(bundle, "web_order_line", ("web_order_id", "line_no"),
                                 [key(row, ("web_order_id", "order_line_no")) for row in allocations]),
                         ("web_order_id", "line_no"))
    for row in allocations:
        identity = key(row, ("shipment_id", "shipment_line_no"))
        actual = shipment[identity]
        require(row["allocated_qty"] == actual["shipped_qty"] == sum(item["packed_qty"] for item in packages[identity])
                == picked[(tasks[identity]["task_id"],)]["picked_units"]
                and key(row, ("web_order_id", "order_line_no")) == key(actual, ("web_order_id", "order_line_no")),
                f"pack, pick and shipment quantities differ for {identity}")
    grouped_lines = grouped(allocations, ("web_order_id", "order_line_no"))
    for identity, matches in grouped_lines.items():
        require(sum(row["allocated_qty"] for row in matches) == order_lines[identity]["ordered_qty"],
                f"shipment allocation differs from order quantity for {identity}")
    split, single = grouped_lines[(SPLIT_WEB, 1)], grouped_lines[(SINGLE_WEB, 1)]
    revenue = Decimal(order_lines[(SPLIT_WEB, 1)]["net_merchandise_amount"])
    naive = sum((revenue for _ in split), ZERO)
    require(len(split) == 2 and len(single) == 1 and naive == 300 and revenue == 150,
            "split shipment join fails to reproduce the duplicate sales amount")

    links = _index(rows["refund_journal_link"], ("refund_id",))
    refund_ids = list(links)
    refunds = _index(_lookup(bundle, "refund", ("refund_id",), refund_ids), ("refund_id",))
    entries = _index(_lookup(bundle, "ledger_entry", ("entry_id",), [(row["entry_id"],) for row in links.values()]), ("entry_id",))
    instructions = _index(rows["refund_payment_instruction"], ("refund_id",))
    settlements = _index(rows["refund_settlement"], ("instruction_id",))
    for identity, link in links.items():
        posting, instruction = entries[(link["entry_id"],)], instructions[identity]
        settled = settlements[(instruction["instruction_id"],)]
        require(posting["refund_id"] == identity[0] and link["reconciled_amount"] == refunds[identity]["refund_amount"]
                == instruction["payment_amount"] == settled["settled_amount"], "refund settlement disagrees with its posting")
    old = links[("RF-160610-01",)]
    require(old["reconciled_amount"] == "97.20" and entries[(old["entry_id"],)]["period_id"] == "2016-06",
            "fixed refund lost its June accounting period")

    bank = _index(rows["bank_statement_line"], ("statement_line_id",))
    tender_key = (*RECEIPT_KEY, "tender_no")
    settlement_items = rows["tender_settlement_item"]
    originals = _index(_lookup(bundle, "store_receipt_tender", tender_key, [key(item, tender_key) for item in settlement_items]), tender_key)
    for item in settlement_items:
        tender = originals[key(item, tender_key)]
        require(Decimal(item["cleared_amount"]) == Decimal(tender["settled_amount"]) - Decimal(tender["change_amount"]),
                "processor clearing disagrees with the point-of-sale tender")
    tender_items = grouped(settlement_items, ("batch_id",))
    for clearing in rows["cash_reconciliation"]:
        statement = bank[(clearing["statement_line_id"],)]
        require(statement["batch_id"] == clearing["batch_id"]
                and amount(tender_items[(clearing["batch_id"],)], "cleared_amount") == Decimal(statement["cleared_amount"])
                and clearing["variance"] == "0.00", "tender clearing differs from the statement")
    account_codes = {row["account_code"] for row in bundle.records("ledger_line")}
    require(account_codes == {row["account_code"] for row in rows["ledger_account"]},
            "existing journal account codes do not resolve uniquely to the expanded chart")
    return {"allocations_checked": len(allocations), "raw_join_revenue": _money(naive), "order_line_revenue": _money(revenue),
            "refund_amount": old["reconciled_amount"], "refund_period": "2016-06",
            "tender_batches_reconciled": len(tender_items), "ledger_account_codes_matched": len(account_codes)}


def _check_protected_evidence(rows, history):
    for name, records in rows.items():
        for row in records:
            if set(RECEIPT_KEY) <= row.keys():
                require(key(row, RECEIPT_KEY) != LOST, f"{name} exposes a new business-key path to the lost discount")
            require(row.get("order_id") != "PO-2107-05", f"{name} exposes additional evidence on the open order")
    require(all(row["location_id"] != LOST[1] or not row["starts_on"] <= LOST[3] < row["ends_on"]
                for row in rows["sales_campaign"]), "new promotion eligibility would constrain the historic allocation")
    require(history["sales"]["lost_basket_merchandise"] == "85.00" and history["sales"]["possible_line_amounts"] ==
            [["50.00", "35.00"], ["55.00", "30.00"]], "the two historical discount allocations no longer fit all evidence")


def verify_expansion(event, running, *, history_root=None):
    require(event.manifest["catalog_version"] == running.manifest["catalog_version"] == "1.2.0", "expected expanded bundles")
    previous, _, processes = catalogs()
    history = verify_history(event, running, read_json(V1_1 / "maintainer/scenarios.json"), catalog_home=V1_2)
    # History verification compares every common file digest and separately checks the two logical shipment reports.
    rows, coverage = _coverage(event, load_catalog(event.analyst / "catalog.json"), previous, processes)
    _check_protected_evidence(rows, history)
    report = {**history, **coverage, "merchandise_and_supply": _supply(event, rows),
              "selling_context": _selling_context(event, rows), "regional_reporting": _migration(event, rows),
              "fulfillment_and_finance": _fulfillment(event, rows)}
    if history_root is not None:
        report["regenerated_history"] = {name: baseline_evidence(bundle, Bundle(history_root / bundle.manifest["profile"] / name))
                                         for name, bundle in (("v01", event), ("v02", running))}
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", required=True, type=Path)
    parser.add_argument("--running", required=True, type=Path)
    parser.add_argument("--repeat-event", type=Path)
    parser.add_argument("--repeat-running", type=Path)
    parser.add_argument("--history-root", type=Path)
    args = parser.parse_args(argv)
    try:
        event, running = Bundle(args.event), Bundle(args.running)
        for original, repeat in ((event, args.repeat_event), (running, args.repeat_running)):
            if repeat:
                check_repeat(original, Bundle(repeat))
        report = verify_expansion(event, running, history_root=args.history_root)
    except (OSError, ValueError, KeyError) as error:
        print(f"Expansion verification failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
