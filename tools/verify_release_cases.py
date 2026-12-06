"""Run and reconcile independent SQL on one loaded Alder House warehouse."""

import argparse
from collections import defaultdict
from contextlib import closing
from decimal import Decimal
import json
from pathlib import Path
import sqlite3

from tools.load_warehouse import _postgres, _postgres_session
from tools.release_queries import CONTRACT, LOST, Queries, fulfillment, migration, shipments, store_cases
from tools.warehouse_contract import _require, load_catalog


def grouped(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    return groups


def shipment_results(rows):
    updates = rows["updates"]
    receipts = grouped(rows["receipts"], lambda row: tuple(row[:2]))
    joins = {tuple(row[:3]): row[3:] for row in rows["direct_join"]}
    _require(len({tuple(row[:2]) for row in updates}) == len(updates), "logical message key is ambiguous")
    split, single, outside = [], [], []
    open_line = None
    for (source, order, line), events in grouped(updates, lambda row: (row[0], *row[2:4])).items():
        deliveries = receipts[order, line]
        _, _, ordered, status, *_ = deliveries[0]
        reports = [row[-1] for row in events]
        _require(len({row[4] for row in events}) == len(events), f"{order}: ambiguous sequence within order line")
        scoped = source == "north_freight" and all(row[5] for row in events)
        if status == "open":
            _require(scoped and deliveries[0][4] is None and ordered >= sum(reports) and open_line is None,
                     "open shipment evidence differs")
            open_line = {"order": order, "line": line, "reports": reports}
            continue
        _require(status == "closed" and all(row[7] and (not scoped or row[8]) for row in deliveries),
                 f"{order}: receiving scope differs")
        received = sum(row[6] for row in deliveries)
        added_rows, multiplied = joins[source, order, line]
        _require(received == ordered and len({tuple(row[4:6]) for row in deliveries}) == len(deliveries)
                 and added_rows == len(events) * len(deliveries) and multiplied == len(events) * received,
                 f"{order}: receiving grain differs")
        target = outside if not scoped else single if len(events) == 1 else split
        if target is split:
            _require(len(deliveries) > 1, "split message has no independent partial deliveries")
        target.append({"order": order, "line": line, "received": received, "sum_delta": sum(reports) - received,
                       "latest_delta": reports[-1] - received, "direct_join_received": multiplied})
    _require(bool(split) and open_line is not None, "no split or open shipment witness")
    supported = [method for method in ("sum", "latest") if all(row[f"{method}_delta"] == 0 for row in split)]
    _require(len(supported) == 1, "completed shipments do not establish one interpretation")
    method, = supported
    wrong = "latest" if method == "sum" else "sum"
    reports = open_line["reports"]
    open_line["shipped"] = sum(reports) if method == "sum" else reports[-1]
    replay = rows["arrivals"]
    by_message = {row[1]: row[2:] for row in replay}
    amounts = [qty for _, qty in sorted(by_message.values())]
    replay_result = {"logical_messages": len(amounts), "raw_arrivals": len(replay),
                     "raw_sum": sum(row[3] for row in replay), "logical_sum": sum(amounts),
                     "logical_latest": amounts[-1], "raw_latest": replay[-1][3],
                     "physical_receipts": next(row["received"] for row in split if row["order"] == "PO-2107-01")}
    return {"supported_reading": method, "open_line": open_line, "split_lines": split,
            "single_controls": single, "outside_scope_controls": outside, "replay_reconciliation": replay_result,
            "wrong_reading_discrepancy": sum(row[f"{wrong}_delta"] for row in split),
            "wrong_reading_affected_lines": sum(row[f"{wrong}_delta"] != 0 for row in split)}


def money(cents):
    return f"{Decimal(cents) / 100:.2f}"


def stores(rows):
    _require(rows["tutorial"] == [["2016-05-31", 10000, 1000, 9000], ["2016-06-01", 9000, 1000, 9000]],
             "tutorial amount or discount differs")
    _require(rows["tiers"][-1] == ["2016-06-01", "Gold", "2016-06-01T04:00:00.000000Z"],
             "Gold effective boundary differs")
    _require([date for date, _ in rows["stock"]] == ["2016-06-01", "2016-06-03", "2016-06-04"]
             and rows["stock"][-1][1] == 0, "missing and observed-zero stock checks differ")
    _require([source for source, _ in rows["accounts"]] == ["alder_loyalty", "regional_loyalty"]
             and len({account for _, account in rows["accounts"]}) == 2, "source-qualified accounts are conflated")
    settlements = {tuple(row[:5]): row[5] for row in rows["settled"]}
    lines = grouped(rows["lines"], lambda row: tuple(row[:5]))
    gross_deltas = []
    for identity, items in lines.items():
        if identity[0] == "regional_pos":
            _require(sum(row[-2] for row in items) == settlements[identity], "acquired net reading misses settlement")
            gross_deltas.append(money(sum(row[-2] - row[-1] for row in items) - settlements[identity]))
    lost = lines[LOST]
    _require(len(lost) == 2 and all(row[-1] is None for row in lost)
             and set(rows["lost_basket_references"]) == {"store_receipt_tax", "store_receipt_tender",
                                                        "store_sale_line", "store_sale_receipt"},
             "lost basket has new allocation evidence")
    for row in rows["tutorial"]:
        tender, = [net for k, net in settlements.items() if k[0] == "alder_pos" and k[3] == row[0]]
        _require(tender == row[-1], "tutorial sales differ from settled tenders")
    alternatives = [[item[-2] - discount for item, discount in zip(lost, scenario, strict=True)]
                    for scenario in ((1000, 500), (500, 1000))]
    _require(all(min(values) >= 0 and sum(values) == settlements[LOST] for values in alternatives),
             "possible discount splits do not reconcile")
    return {"tutorial_merchandise": [money(row[-1]) for row in rows["tutorial"]],
            "tutorial_tiers": [row[1] for row in rows["tiers"]],
            "acquired_gross_deltas": gross_deltas, "lost_basket_merchandise": money(settlements[LOST]),
            "possible_line_amounts": [[money(value) for value in values] for values in alternatives]}


def migration_results(rows):
    def index(name):
        values = rows[name]
        indexed = {tuple(row[:6]): row[6:] for row in values}
        _require(len(values) == len(indexed), f"{name}: duplicate issuing line")
        return indexed

    batch, stream, issued = map(index, ("regional_pos_feed_file_line", "regional_pos_stream_line", "store_sale_line"))
    shared = batch.keys() & stream.keys()
    union = batch | stream
    _require(union == issued and all(batch[key] == stream[key] for key in shared), "feed overlap loses issuing evidence")
    by_receipt = defaultdict(int)
    for key, values in union.items():
        by_receipt[key[:5]] += values[-2]
    _require(by_receipt == {tuple(row[:5]): row[5] for row in rows["settled"]}, "regional receipts do not reconcile")
    file_only, stream_only = batch.keys() - stream.keys(), stream.keys() - batch.keys()
    def total(keys):
        return sum(union[key][-2] for key in keys)
    return {"file_only_lines": len(file_only), "overlap_lines": len(shared), "stream_only_lines": len(stream_only),
            "file_misses_net": money(total(stream_only)), "stream_misses_net": money(total(file_only)),
            "appended_overstatement": money(total(shared)), "receipt_count": len(by_receipt),
            "deduplicated_net": money(total(union)), "append_net": money(total(batch) + total(stream))}


def observe(connection, postgres):
    sql = Queries(connection, postgres)
    catalog = load_catalog(CONTRACT / "analyst/catalog.json")
    return {"shipments": shipments(sql), "stores": store_cases(sql, catalog),
            "migration": migration(sql), "fulfillment": fulfillment(sql)}


def compare(observed, expected, variant):
    shipment = shipment_results(observed["shipments"])
    matched_shipment = {key: val for key, val in shipment.items() if not key.startswith("wrong_reading_")}
    _require(matched_shipment == expected["shipment_evidence"][variant]
             and shipment["wrong_reading_affected_lines"] == 4
             and shipment["wrong_reading_discrepancy"] == {"v01": -9, "v02": 9}[variant],
             "shipment evidence differs")
    store = stores(observed["stores"])
    _require(store == expected["sales"], "store sales evidence differs")
    regional = migration_results(observed["migration"])
    _require(regional == expected["regional_reporting"], "regional feed evidence differs")
    refund = observed["fulfillment"]["refund"]
    web = observed["fulfillment"]["web"]
    _require(refund == [["2016-05", "2016-06", "2016-06-10", 1, 9720, 9720, 9720, 1]]
             and web == [["WB-210402-01", 1, 5, 5, 2, 15000, 30000], ["WB-210402-02", 1, 1, 1, 1, 4000, 4000]],
             "refund or split-order evidence differs")
    return {"shipment": shipment, "store": store, "migration": regional, "fulfillment": observed["fulfillment"]}


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--sqlite", type=Path)
    target.add_argument("--postgres", action="store_true")
    parser.add_argument("--expected", type=Path, required=True)
    parser.add_argument("--variant", choices=("v01", "v02"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.postgres:
        with _postgres("") as connection:
            connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            _postgres_session(connection)
            connection.execute("SET LOCAL search_path = pg_catalog, warehouse")
            result = observe(connection, True)
    else:
        uri = args.sqlite.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            connection.execute("BEGIN")
            result = observe(connection, False)
    write(args.output.with_suffix(".observed.json"), result)
    expected = json.loads(args.expected.read_text())
    write(args.output, compare(result, expected, args.variant))


if __name__ == "__main__":
    main()
