"""Check the published Phase 3 pairs and test the exact exception controls."""

import argparse
from collections import defaultdict
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from .generate_warehouse import V1_1, read_json
from .history_audit import match_observations, observation, registered_observations, verify_common_history
from .verify_reference import Bundle, amount, check_repeat, columns, grouped, require, verify_pair
from .warehouse_contract import encode_row, load_catalog, primary_key, validate_bundle


ARRIVALS = "supplier_shipment_update_arrival"
REPLAY_ID = "AR-210712-1730"


def observe_arrivals(bundle):
    messages = {columns(row, ("source_id", "message_id")): row for row in bundle.records("supplier_shipment_update")}
    arrivals = grouped(bundle.records(ARRIVALS), ("source_id", "message_id"))
    require(arrivals.keys() == messages.keys(), "each logical shipment message must have an arrival")
    findings = set()
    for key, rows in arrivals.items():
        rows.sort(key=lambda row: (row["arrived_at"], row["arrival_id"]))
        require(rows[0]["arrived_at"] >= messages[key]["reported_at"], f"shipment arrived before its report {key}")
        for repeat in rows[1:]:
            findings.add(observation("repeated_shipment_arrival", key[0], repeat["arrived_at"][:10], key[1], repeat["arrival_id"]))
    return findings, messages, arrivals


def _replay_reconciliation(bundle, supported, messages, arrivals):
    order = "PO-2107-01"
    message_keys = [key for key, row in messages.items() if
                    (row["source_id"], row["order_id"], row["order_line_no"]) == ("north_freight", order, 1)]
    canonical = sorted((messages[key] for key in message_keys), key=lambda row: row["update_no"])
    received = [row["received_qty"] for row in bundle.matching("goods_receipt_line", "order_id", (order,)) if row["order_line_no"] == 1]
    physical_units = sum(received)
    raw = [(row["arrived_at"], row["arrival_id"], messages[key]["reported_qty"]) for key in message_keys for row in arrivals[key]]
    logical_sum = sum(message["reported_qty"] for message in canonical)
    logical_latest = canonical[-1]["reported_qty"]
    supported_amount = logical_sum if supported == "sum" else logical_latest
    raw_sum = sum(copy[2] for copy in raw)
    raw_last = max(raw)
    require(len(canonical) == 2 and len(raw) == 3 and received == [3, 5] and supported_amount == physical_units == 8,
            "replay peer does not reconcile once per qualified message")
    require(raw_sum - logical_sum == 3 and raw_last[1:] == (REPLAY_ID, 3) and logical_latest != raw_last[2],
            "raw arrivals do not demonstrate the replay and incorrect latest reading")
    return {"logical_messages": 2, "raw_arrivals": 3, "raw_sum": raw_sum, "logical_sum": logical_sum,
            "logical_latest": logical_latest, "raw_latest": raw_last[2], "physical_receipts": physical_units}


def _pickup_reconciliation(bundle):
    reservations = {row["reservation_id"]: row for row in bundle.records("web_order_reservation")}
    pickups = defaultdict(list)
    for row in bundle.records("web_order_pickup"):
        pickups[row["reservation_id"]].append(row)
    order_ids = {row["web_order_id"] for row in reservations.values()}
    headers = {row["web_order_id"]: row for row in bundle.matching("web_order", "web_order_id", order_ids)}
    orders = {columns(row, ("web_order_id", "line_no")): row for row in bundle.matching("web_order_line", "web_order_id", order_ids)}
    require(not bundle.matching("outbound_shipment_line", "web_order_id", order_ids), "a store collection was also shipped")
    move_ids = {row["stock_movement_id"] for group in pickups.values() for row in group}
    moves = {row["movement_id"]: row for row in bundle.matching("stock_movement", "movement_id", move_ids)}
    lots = {row["lot_id"]: row["sku"] for row in bundle.matching("stock_lot", "lot_id", {move["lot_id"] for move in moves.values()})}
    places = {row["location_id"]: row for row in bundle.records("location")}
    counts = {}
    for identity, reservation in reservations.items():
        order_key = columns(reservation, ("web_order_id", "order_line_no"))
        order = orders[order_key]
        header = headers[order_key[0]]
        store = places[reservation["location_id"]]
        picked = 0
        require(store["location_type"] == "store" and header["source_id"] == "web_shop"
                and "2020-01-01" <= header["placed_at"] <= reservation["reserved_at"]
                and store["opened_on"] <= reservation["reserved_at"][:10], "reservation outside store collection coverage")
        for pickup in pickups[identity]:
            move = moves[pickup["stock_movement_id"]]
            quantity = pickup["picked_up_qty"]
            require(pickup["picked_up_at"] >= reservation["reserved_at"] and quantity > 0
                    and (move["location_id"], move["occurred_at"], move["quantity_delta"], lots[move["lot_id"]]) ==
                    (reservation["location_id"], pickup["picked_up_at"], -quantity, order["sku"]), "collection does not match a physical stock issue")
            picked += quantity
        require(picked <= reservation["reserved_qty"] == order["ordered_qty"], "reservation or pickup differs from ordered quantity")
        counts[order_key[0]] = picked
    require(counts == {"WB-220414-18": 2, "WB-220415-22": 1, "WB-220416-04": 0}, "pickup and uncollected controls differ")
    lot, = lots
    received, = bundle.matching("goods_receipt_line", "lot_id", (lot,))
    receipt, = bundle.matching("goods_receipt", "receiving_id", (received["receiving_id"],))
    stock_moves = bundle.matching("stock_movement", "lot_id", (lot,))
    initial, = [row for row in stock_moves if row["receiving_id"] == receipt["receiving_id"]]
    require(initial["location_id"] == receipt["location_id"] == 3000 and initial["quantity_delta"] == received["received_qty"] == 6
            and all(initial["occurred_at"] < move["occurred_at"] for move in moves.values()), "pickup lot is unavailable at collection")

    ref = "RT-220420-08"
    header, = bundle.matching("return_header", "return_id", (ref,))
    line, = bundle.matching("return_line", "return_id", (ref,))
    returned_move, = [move for move in stock_moves if move["return_id"] == ref]
    original, = [key for key in orders if key == columns(line, ("web_order_id", "web_order_line_no"))]
    web_sale = orders[original]
    require(all(line[field] is None for field in line if field.startswith("sale_")), "web return also references a store sale")
    require(original == ("WB-220414-18", 1) and line["returned_qty"] == returned_move["quantity_delta"] == 1
            and returned_move["location_id"] == header["location_id"] == 1000 and header["source_id"] == "alder_pos"
            and header["returned_at"] == returned_move["occurred_at"] > max(row["occurred_at"] for row in moves.values()),
            "store counter return does not trace the collected web order")
    require(sum(row["quantity_delta"] for row in stock_moves if row["location_id"] == 3000) == 3,
            "the uncollected reservation changed on-hand stock")
    refund, = bundle.matching("refund", "return_id", (ref,))
    journal, = bundle.matching("ledger_entry", "refund_id", (refund["refund_id"],))
    posting = bundle.matching("ledger_line", "entry_id", (journal["entry_id"],))
    expected = Decimal(web_sale["net_merchandise_amount"]) * line["returned_qty"] / web_sale["ordered_qty"]
    require(expected == Decimal(refund["refund_amount"]) == amount(posting, "debit_amount") == amount(posting, "credit_amount") == Decimal(40)
            and {row["account_code"] for row in posting} == {"sales_returns", "web_receivable"}
            and journal["period_id"] == "2022-04" and refund["refunded_at"] >= header["returned_at"], "web refund or ledger amount does not reconcile")
    return {"picked_up_quantities": counts, "remaining_store_stock": 3, "web_partial_refund": refund["refund_amount"],
            "counter_location": header["location_id"], "refund_period": journal["period_id"]}


def _may_merchandise_adjustment(bundle):
    store_sale = [row for row in bundle.matching("store_sale_line", "receipt_no", ("1049",)) if
                  (row["source_id"], row["store_id"], row["till_no"], row["trading_date"]) == ("alder_pos", 17, "02", "2016-05-31")]
    revised = amount(store_sale, "line_amount") - amount(store_sale, "discount_amount")
    posts = bundle.matching("ledger_line", "entry_id", ("JE-160610-01",))
    returned_merchandise = amount((row for row in posts if row["account_code"] == "sales_returns"), "debit_amount")
    require(revised == returned_merchandise == Decimal(90), "original sale period merchandise adjustment differs")
    return {"may_merchandise_before_return": str(revised), "may_merchandise_after_return": str(revised - returned_merchandise),
            "may_merchandise_change": str(-returned_merchandise)}


def verify_history(event, running, register, *, catalog_home=V1_1):
    version = read_json(catalog_home / "analyst/catalog.json")["catalog_version"]
    require(event.manifest["catalog_version"] == running.manifest["catalog_version"] == version
            and register["catalog_version"] == "1.1.0", f"historical verification requires catalog {version} and the Phase 3 register")
    report = verify_pair(event, running, catalog_home=catalog_home)
    forbidden = (b"R70108", b"AR-210712-1730", b"WB-220414-18", b"4817", b"unresolved_item_import", b"repeated_shipment_arrival")
    require(all(token not in data for data in event.analyst_bytes().values() for token in forbidden), "history scenario disclosed in analyst materials")
    # The base comparison establishes identical bytes for every table except logical shipment messages.
    findings, common = verify_common_history(event)
    expected = registered_observations(register)
    for variant, bundle in (("v01", event), ("v02", running)):
        observed_replays, messages, arrivals = observe_arrivals(bundle)
        match_observations(findings | observed_replays, expected)
        shipment = report["shipment_evidence"][variant]
        shipment["replay_reconciliation"] = _replay_reconciliation(bundle, shipment["supported_reading"], messages, arrivals)
    report["historical_checks"] = {**common, **_may_merchandise_adjustment(event), **_pickup_reconciliation(event),
                                   "matched_exceptions": register["expected_exceptions"]}
    return report


def _rewrite_arrivals(bundle, rows):
    path = bundle.maintainer / "manifest.json"
    catalog = load_catalog(bundle.analyst / "catalog.json")
    table = catalog[ARRIVALS]
    raw = b"".join(encode_row(table, row) for row in sorted(rows, key=lambda row: primary_key(table, row)))
    entry = bundle.tables[ARRIVALS]
    data = bundle.maintainer / entry["path"]
    replacement = data.with_suffix(".new")
    replacement.write_bytes(raw)
    replacement.replace(data)
    entry.update(row_count=len(rows), sha256=sha256(raw).hexdigest())
    manifest = path.with_suffix(".new")
    manifest.write_text(json.dumps(bundle.manifest, indent=2) + "\n", encoding="utf-8")
    manifest.replace(path)


def exercise_controls(bundle, register):
    expected = {item for item in registered_observations(register) if item[0] == "repeated_shipment_arrival"}
    base_rows = list(bundle.records(ARRIVALS))
    extra = {"source_id": "north_freight", "arrival_id": "AR-210714-1015", "message_id": "MSG-2107-03-1",
             "arrived_at": "2021-07-14T10:15:00.000000Z"}
    mutations = (("missing", [row for row in base_rows if row["arrival_id"] != REPLAY_ID]),
                 ("unexpected", [*base_rows, extra]))
    results = {}
    with TemporaryDirectory(prefix=".history-controls-", dir=bundle.root.parent) as temp:
        for label, rows in mutations:
            copy = Bundle(shutil.copytree(bundle.root, Path(temp) / label, copy_function=os.link))
            _rewrite_arrivals(copy, rows)
            validate_bundle(copy.analyst / "catalog.json", copy.maintainer / "manifest.json", disk_backed=True)
            observed, _, _ = observe_arrivals(copy)
            expected_missing, expected_excess = (1, 0) if label == "missing" else (0, 1)
            require((len(expected - observed), len(observed - expected)) == (expected_missing, expected_excess),
                    f"{label} exception control reported the wrong difference")
            try:
                match_observations(observed, expected)
            except ValueError as error:
                results[label] = str(error)
            else:
                raise ValueError(f"history audit accepted the {label} replay control")
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", required=True, type=Path)
    parser.add_argument("--running", required=True, type=Path)
    parser.add_argument("--repeat-event", type=Path)
    parser.add_argument("--repeat-running", type=Path)
    parser.add_argument("--exercise-controls", action="store_true")
    args = parser.parse_args(argv)
    try:
        register = read_json(V1_1 / "maintainer/scenarios.json")
        event, running = Bundle(args.event), Bundle(args.running)
        for original, repeat in ((event, args.repeat_event), (running, args.repeat_running)):
            if repeat:
                check_repeat(original, Bundle(repeat))
        report = verify_history(event, running, register)
        if args.exercise_controls:
            report["mutation_controls"] = exercise_controls(event, register)
    except (OSError, ValueError, KeyError) as error:
        print(f"History verification failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
