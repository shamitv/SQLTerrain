"""Independent observations on loaded warehouses, kept outside analyst packages."""

from datetime import datetime

from ..reference_population import ZONE
from ..release_queries import Queries, fulfillment, migration, shipments, store_cases
from ..verify_release_cases import migration_results, shipment_results, stores
from ..warehouse_contract import _require, load_catalog
from .calibration import measure, observed_inventory
from .coverage import coverage
from .customer_checks import check as check_customers
from .diagnostics import summarize
from .financial_checks import check as check_finance
from .market import ROOT


def none(sql, query, problem):
    # A passing audit has to exhaust the join. LIMIT 1 makes PostgreSQL
    # favor a quick first row and rescan every invoice for each receipt.
    rows = sql.rows(f"SELECT count(*) FROM ({query}) AS failures")
    _require(rows == [[0]], problem)


def cases(sql, variant, pilot=False):
    supplier = shipment_results(shipments(sql))
    _require(supplier["open_line"]["shipped"] == {"v01": 5, "v02": 3}[variant]
             and supplier["wrong_reading_affected_lines"] == 4
             and supplier["wrong_reading_discrepancy"] == {"v01": -9, "v02": 9}[variant]
             and supplier["replay_reconciliation"]["raw_arrivals"] == 3, "shipment evidence differs")
    store = stores(store_cases(sql, load_catalog(ROOT / "analyst/catalog.json")))
    _require(store["lost_basket_merchandise"] == "85.00"
             and store["tutorial_tiers"] == ["Silver", "Gold"]
             and store["acquired_gross_deltas"] == ["-7.00", "-8.00", "0.00", "0.00"],
             "historical receipts differ")
    none(sql, """SELECT * FROM store_inventory_daily WHERE store_id=17 AND trading_date='2016-06-02'""",
         "unobserved nightly feed was backfilled")
    evidence = fulfillment(sql)
    _require(evidence["refund"] == [["2016-05", "2016-06", "2016-06-10", 1, 9720, 9720, 9720, 1]]
             and evidence["web"] == [["WB-210402-01", 1, 5, 5, 2, 15000, 30000],
                                     ["WB-210402-02", 1, 1, 1, 1, 4000, 4000]], "return or split grain differs")
    codes = sql.rows(f"""
        SELECT p.promotion_code, {sql.cents('l.discount_amount')} FROM store_sale_line l
        JOIN store_sale_line_promotion p USING (source_id,store_id,till_no,trading_date,receipt_no,line_no)
        WHERE l.source_id='alder_pos' AND l.store_id=1000 AND l.till_no='04'
          AND l.trading_date BETWEEN '2011-05-09' AND '2011-05-14' ORDER BY l.trading_date""")
    _require(codes == [["", 500], ["", 500], ["", 0], ["NONE", 0], ["NONE", 0], ["SAVE5", 500]],
             "legacy promotion evidence differs")
    mapping = sql.rows("""
        SELECT l.receipt_no,m.sku FROM store_sale_line l LEFT JOIN product_mapping m
          ON m.source_id=l.source_id AND m.local_item_code=l.local_item_code
         AND l.trading_date>=m.valid_from AND (m.valid_to IS NULL OR l.trading_date<m.valid_to)
        WHERE l.source_id='regional_pos' AND l.store_id=3000 AND l.till_no='04'
          AND l.local_item_code='R70108' ORDER BY l.receipt_no""")
    _require(mapping == [["1962", None], ["2051", None], ["2096", "APR-040"]], "late mapping differs")
    pickup = sql.rows("""
        SELECT r.web_order_id,r.reserved_qty,p.picked_up_qty,m.quantity_delta
        FROM web_order_reservation r LEFT JOIN web_order_pickup p USING (reservation_id)
        LEFT JOIN stock_movement m ON m.movement_id=p.stock_movement_id
        WHERE r.web_order_id IN ('WB-220414-18','WB-220415-22','WB-220416-04') ORDER BY 1""")
    _require(pickup == [["WB-220414-18", 2, 2, -2], ["WB-220415-22", 1, 1, -1],
                        ["WB-220416-04", 2, None, None]], "holding stock incorrectly changed possession")
    original = sql.rows(f"""
        SELECT r.web_order_id,h.location_id,m.quantity_delta,{sql.cents("f.refund_amount")}
        FROM return_line r JOIN return_header h USING(return_id) JOIN refund f USING(return_id)
        JOIN stock_movement m ON m.return_id=r.return_id AND m.return_line_no=r.line_no
        WHERE r.return_id='RT-220420-08'""")
    _require(original == [["WB-220414-18", 1000, 1, 4000]], "cross-channel return differs")
    overlap = migration_results(migration(sql))
    if not pilot:
        _require(all(overlap[k] for k in ("file_only_lines", "stream_only_lines", "overlap_lines")),
                 "regional records must include both controls and overlap")
    return {"shipment": supplier, "store": store, "migration": overlap, "fulfillment": evidence,
            "promotions": codes, "late_mapping": mapping, "pickup": pickup, "return": original}


def pilot_purchase(sql):
    """Report the merchandise and processor confirmation separately."""
    order = 'WB-20230525-00000'
    purchase = sql.rows(f"""
        SELECT l.ordered_qty,{sql.cents("l.net_merchandise_amount")},r.location_id,r.reserved_qty,
               CAST(sum(p.picked_up_qty) AS BIGINT),CAST(sum(m.quantity_delta) AS BIGINT)
        FROM web_order_line l JOIN web_order_reservation r ON r.web_order_id=l.web_order_id
         AND r.order_line_no=l.line_no JOIN web_order_pickup p USING (reservation_id)
        JOIN stock_movement m ON m.movement_id=p.stock_movement_id
        WHERE l.web_order_id='{order}' AND l.sku='AH-00001' AND p.picked_up_at < '2023-06-01'
        GROUP BY 1,2,3,4""")
    _require(purchase == [[2, 2000, 1000, 2, 2, -2]], "pilot quantity differs")
    journal = sql.rows(f"""
        SELECT e.period_id,{sql.cents("sum(j.credit_amount)")}, {sql.cents("sum(j.debit_amount)")}
        FROM ledger_entry e JOIN ledger_line j USING (entry_id)
        WHERE e.entry_id='JE-2023-05-26-web_shop' GROUP BY 1""")
    _require(journal == [["2023-05", 2000, 2000]], "pilot sale missing from May web posting")
    reversal = sql.rows(f"""
        SELECT h.location_id,m.quantity_delta,e.period_id,{sql.cents('j.debit_amount')},
               {sql.cents('f.refund_amount')},{sql.cents('s.settled_amount')}
        FROM return_line r JOIN return_header h USING (return_id) JOIN refund f USING (return_id)
        JOIN ledger_entry e USING (refund_id) JOIN ledger_line j USING (entry_id)
        JOIN stock_movement m ON m.return_id=r.return_id AND m.return_line_no=r.line_no
        JOIN refund_payment_instruction i ON i.refund_id=f.refund_id
        LEFT JOIN refund_settlement s USING (instruction_id)
        JOIN accounting_period a ON a.period_id='2023-05' AND a.closed_at<h.returned_at
        WHERE r.web_order_id='{order}' AND j.account_code='sales_returns'""")
    _require(len(reversal) == 1 and reversal[0][:5] == [1001, 1, "2023-06", 1000, 1000],
             "pilot reversal or restock differs")
    return {"issued": purchase[0], "may_posting": journal[0], "june_return": reversal[0],
            "settlement_confirmed": reversal[0][-1] == 1000}


def intervals(sql):
    for table, grain, start, end in (
        ("product_mapping", "source_id, local_item_code", "valid_from", "valid_to"),
        ("customer_account_mapping", "source_id, customer_no", "valid_from", "valid_to"),
        ("customer_tier_history", "source_id, customer_no", "valid_from", "valid_to"),
        ("price_book_version", "price_book_id", "effective_from", "effective_to"),
    ):
        none(sql, f"""
            SELECT * FROM (SELECT {start} AS a, {end} AS b,
              lead({start}) OVER (PARTITION BY {grain} ORDER BY {start}) AS next_start FROM {table}) t
            WHERE a>=b OR (next_start IS NOT NULL AND (b IS NULL OR b>next_start))""",
            f"{table} has overlapping or reversed versions")
    none(sql, """
        SELECT r.receipt_no FROM store_sale_receipt r LEFT JOIN store_calendar c USING(store_id,trading_date)
        WHERE r.till_no='03' AND (c.opens_at IS NULL OR r.sold_at<c.opens_at OR r.sold_at>=c.closes_at)
        """, "a receipt falls outside trading hours")
    none(sql, """
        SELECT l.receipt_no FROM store_sale_line l
        LEFT JOIN store_sale_line_price p USING(source_id,store_id,till_no,trading_date,receipt_no,line_no)
        LEFT JOIN price_book_item i USING(version_id,sku) LEFT JOIN price_book_version v USING(version_id)
        LEFT JOIN product_mapping m ON m.source_id=l.source_id AND m.local_item_code=l.local_item_code
          AND l.trading_date>=m.valid_from AND (m.valid_to IS NULL OR l.trading_date<m.valid_to)
        WHERE l.till_no='03' AND (m.sku IS NULL OR m.sku<>p.sku OR p.sku IS NULL OR p.unit_price<>i.list_price
          OR l.trading_date<v.effective_from OR l.trading_date>=v.effective_to
          OR i.list_price*l.quantity<>l.line_amount+CASE WHEN l.source_id='alder_pos'
             AND l.trading_date<'2016-06-01' THEN 0 ELSE l.discount_amount END)
        """, "mapping or price at time of sale differs")


def stock(sql, postgres):
    none(sql, """
        SELECT * FROM (
            SELECT sum(m.quantity_delta) OVER (PARTITION BY m.location_id,m.lot_id ORDER BY m.occurred_at)
              AS available FROM stock_movement m JOIN stock_lot l USING(lot_id) WHERE substr(l.sku,1,3)='AH-'
        ) balances WHERE available<0""", "negative lot balance")
    none(sql, """
        WITH received AS (
           SELECT order_id,order_line_no,sum(received_qty) AS units FROM goods_receipt_line GROUP BY 1,2
        )
        SELECT * FROM purchase_order_line p LEFT JOIN received r
          ON p.order_id=r.order_id AND p.line_no=r.order_line_no
        WHERE substr(p.sku,1,3)='AH-' AND (coalesce(r.units,0)>p.ordered_qty OR
           (p.line_status='closed' AND coalesce(r.units,0)<>p.ordered_qty))""", "PO receipt total differs")
    # The source keys matches by invoice. Materializing only the needed
    # columns lets SQLite index the reverse lookup by receipt without
    # changing the warehouse schema or hiding duplicate matches.
    none(sql, """
        WITH matches AS MATERIALIZED (
            SELECT receiving_id,receipt_line_no,invoice_id,invoice_line_no,matched_qty
            FROM supplier_invoice_receipt_match
        )
        SELECT g.receiving_id FROM goods_receipt_line g
        JOIN purchase_order_line p ON p.order_id=g.order_id AND p.line_no=g.order_line_no
        JOIN purchase_order o ON o.order_id=g.order_id JOIN goods_receipt d USING(receiving_id)
        JOIN stock_lot l USING(lot_id)
        LEFT JOIN matches r ON g.receiving_id=r.receiving_id AND g.line_no=r.receipt_line_no
        LEFT JOIN supplier_invoice_line i ON r.invoice_id=i.invoice_id AND r.invoice_line_no=i.line_no
        WHERE substr(p.sku,1,3)='AH-' AND (p.sku<>l.sku OR o.destination_id<>d.location_id OR r.invoice_id IS NULL
          OR r.matched_qty<>g.received_qty OR i.billed_qty<>r.matched_qty OR i.unit_cost<>p.unit_cost
          OR i.line_amount<>p.unit_cost*i.billed_qty OR i.order_id<>p.order_id OR i.order_line_no<>p.line_no)
        """, "invoice differs from signed receipt or PO")
    none(sql, """
        WITH issued AS (
            SELECT i.shipment_id,i.line_no,sum(-m.quantity_delta) AS units
            FROM shipment_stock_issue i JOIN stock_movement m USING(movement_id) GROUP BY 1,2
        )
        SELECT l.shipment_id FROM outbound_shipment_line l JOIN web_order_line w
          ON w.web_order_id=l.web_order_id AND w.line_no=l.order_line_no
        LEFT JOIN issued i ON i.shipment_id=l.shipment_id AND i.line_no=l.line_no
        WHERE substr(w.sku,1,3)='AH-' AND (i.units IS NULL OR i.units<>l.shipped_qty)
        """, "shipment lacks corresponding physical issues")
    day = "CAST(m.occurred_at AT TIME ZONE 'America/New_York' AS DATE)" if postgres else "local_day(m.occurred_at)"
    if not postgres:
        sql.connection.create_function("local_day", 1, lambda value:
            datetime.fromisoformat(value).astimezone(ZONE).date().isoformat(), deterministic=True)
    try:
        none(sql, f"""
            WITH events AS (
              SELECT m.location_id AS store_id,l.sku,{day} AS d,m.quantity_delta AS delta,NULL AS balance
              FROM stock_movement m JOIN stock_lot l USING(lot_id) WHERE substr(l.sku,1,3)='AH-'
              UNION ALL SELECT store_id,sku,count_date,0,counted_qty FROM store_inventory_monthly WHERE substr(sku,1,3)='AH-'
              UNION ALL SELECT store_id,sku,trading_date,0,on_hand_qty FROM store_inventory_daily WHERE substr(sku,1,3)='AH-'
            ), closing AS (
              SELECT balance,sum(delta) OVER (PARTITION BY store_id,sku ORDER BY d) AS expected FROM events
            ) SELECT * FROM closing WHERE balance<>expected""", "physical stock disagrees with a recorded close")
    finally:
        if not postgres:
            sql.connection.create_function("local_day", 1, None)


def audit(connection, postgres, manifest):
    """Common checks apply to previews too. Sample sufficiency is a separate release gate."""
    sql = Queries(connection, postgres)
    pilot = manifest["simulation"]["preset"] == "pilot"
    result = {"cases": cases(sql, manifest["variant"], pilot)}
    coverage(connection)
    intervals(sql)
    stock(sql, postgres)
    if pilot:
        result["purchase"] = pilot_purchase(sql)
        _require(result["purchase"]["settlement_confirmed"], "pilot processor evidence missing")
    result["customers"] = check_customers(connection, postgres)
    result["finance"] = check_finance(connection, postgres)
    result["inventory"] = observed_inventory(connection, postgres)
    result["distributions"] = summarize(connection, postgres)
    result["calibration"] = measure(connection, postgres)
    return result


def main():
    """Audit any individual simulation, including an alternate traffic level or seed."""
    import argparse
    import json
    from pathlib import Path

    from ..load_warehouse import Bundle, inspect_database, verify_database
    from ..warehouse_sql import quote

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    engine = parser.add_mutually_exclusive_group(required=True)
    engine.add_argument("--sqlite", type=Path)
    engine.add_argument("--postgres", action="store_true")
    parser.add_argument("--schema", default="warehouse")
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    bundle = Bundle(args.bundle)
    _require(bundle.manifest["catalog_version"] == "2.0.0", "audit requires a simulated warehouse")

    def inspect(connection, bundle, schema):
        report = inspect_database(connection, bundle, schema)
        if schema:
            connection.execute(f"SET LOCAL search_path = {quote(schema)}, pg_catalog")
        return {"manifest_sha256": report["manifest_sha256"], "engine": report["engine"],
                "audit": audit(connection, bool(schema), bundle.manifest)}

    evidence = verify_database(bundle, args.sqlite, "", args.schema, inspect)
    with args.report.open("x", encoding="utf-8") as stream:
        json.dump(evidence, stream, indent=2, allow_nan=False)
        stream.write("\n")
    calibration = evidence["audit"]["calibration"]
    print("Record checks passed. Historical targets", "passed" if calibration["passed"] else "not established.")
    print("Period failures", calibration["diagnostics"]["failed_points"])


if __name__ == "__main__":
    main()
