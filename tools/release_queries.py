"""Read-only SQL observations for the maintained Alder House cases."""

from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path

CONTRACT = Path(__file__).resolve().parents[1] / "contract/v1.2"
RECEIPT = ("source_id", "store_id", "till_no", "trading_date", "receipt_no")
LINE = (*RECEIPT, "line_no")
SALE_FIELDS = tuple("sale_" + name for name in RECEIPT)
MAY = ("alder_pos", 17, "02", "2016-05-31", "1049")
LOST = ("alder_pos", 17, "01", "2015-10-15", "1021")
MIGRATION = """
    source_id = 'regional_pos' AND store_id = 3000 AND till_no = '03'
    AND trading_date BETWEEN '2022-05-02' AND '2022-06-12'
"""


def _qualified(fields, alias):
    return ", ".join(f"{alias}.{field}" for field in fields)


class Queries:
    def __init__(self, connection, postgres):
        self.connection = connection
        self.placeholder = "%s" if postgres else "?"
        self.factor = 100 if postgres else 1

    def rows(self, statement, params=()):
        with closing(self.connection.cursor()) as cursor:
            cursor.execute(statement, params)
            return [[_portable(value) for value in row]
                    for row in cursor.fetchall()]

    def match(self, fields, alias):
        return " AND ".join(f"{alias}.{field} = {self.placeholder}" for field in fields)

    def cents(self, expression):
        return f"CAST(({expression}) * {self.factor} AS BIGINT)"

    def settlement(self, receipts):
        return f"""
            WITH receipts AS ({receipts}),
            tender AS (
                SELECT {_qualified(RECEIPT, 't')}, SUM(t.settled_amount - t.change_amount) AS tender
                FROM receipts JOIN store_receipt_tender AS t USING ({', '.join(RECEIPT)})
                GROUP BY {_qualified(RECEIPT, 't')}
            ), tax AS (
                SELECT {_qualified(RECEIPT, 'x')}, SUM(x.tax_amount) AS tax
                FROM receipts JOIN store_receipt_tax AS x USING ({', '.join(RECEIPT)})
                GROUP BY {_qualified(RECEIPT, 'x')}
            )
            SELECT {_qualified(RECEIPT, 'r')}, {self.cents('tender - COALESCE(tax, 0)')}
            FROM receipts AS r JOIN tender USING ({', '.join(RECEIPT)})
            LEFT JOIN tax USING ({', '.join(RECEIPT)})
            ORDER BY {_qualified(RECEIPT, 'r')}
        """


def _portable(value):
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    return value.isoformat() if isinstance(value, date) else value


def shipments(sql):
    return {
        "updates": sql.rows("""
            SELECT source_id, message_id, order_id, order_line_no, update_no,
                   CASE WHEN reported_at >= '2021-07-01' AND reported_at < '2021-08-01'
                        THEN 1 ELSE 0 END, reported_qty
            FROM supplier_shipment_update ORDER BY source_id, order_id, order_line_no, update_no
        """),
        "receipts": sql.rows("""
            WITH lines AS (SELECT DISTINCT order_id, order_line_no FROM supplier_shipment_update)
            SELECT p.order_id, p.line_no, p.ordered_qty, p.line_status,
                   r.receiving_id, r.line_no, r.received_qty,
                   CASE WHEN g.location_id = o.destination_id THEN 1 ELSE 0 END,
                   CASE WHEN g.received_at < '2021-08-01' THEN 1 ELSE 0 END
            FROM lines JOIN purchase_order_line AS p
              ON p.order_id = lines.order_id AND p.line_no = lines.order_line_no
            JOIN purchase_order AS o ON o.order_id = p.order_id
            LEFT JOIN goods_receipt_line AS r ON r.order_id = p.order_id AND r.order_line_no = p.line_no
            LEFT JOIN goods_receipt AS g ON r.receiving_id = g.receiving_id
            ORDER BY p.order_id, p.line_no, r.receiving_id, r.line_no
        """),
        "direct_join": sql.rows("""
            SELECT u.source_id, u.order_id, u.order_line_no, COUNT(*), CAST(SUM(r.received_qty) AS BIGINT)
            FROM supplier_shipment_update AS u JOIN goods_receipt_line AS r
              ON r.order_id = u.order_id AND r.order_line_no = u.order_line_no
            GROUP BY u.source_id, u.order_id, u.order_line_no ORDER BY 1, 2, 3
        """),
        "arrivals": sql.rows("""
            SELECT a.arrival_id, u.message_id, u.update_no, u.reported_qty
            FROM supplier_shipment_update_arrival AS a JOIN supplier_shipment_update AS u
              USING (source_id, message_id)
            WHERE u.source_id = 'north_freight' AND u.order_id = 'PO-2107-01' AND u.order_line_no = 1
            ORDER BY a.arrived_at, a.arrival_id
        """),
    }


def _receipt_scope(alias):
    return f"""
        ({alias}.source_id = 'alder_pos' AND {alias}.store_id = 17 AND (
            ({alias}.till_no = '02' AND {alias}.trading_date = '2016-05-31' AND {alias}.receipt_no = '1049')
         OR ({alias}.till_no = '02' AND {alias}.trading_date = '2016-06-01' AND {alias}.receipt_no = '1008')
         OR ({alias}.till_no = '01' AND {alias}.trading_date = '2015-10-15' AND {alias}.receipt_no = '1021')))
        OR ({alias}.source_id = 'regional_pos' AND {alias}.receipt_no IN ('1303', '1304', '1341', '1342'))
    """


def lost_basket_references(sql, catalog):
    pending = [("store_sale_receipt", RECEIPT, LOST)]
    seen = set()
    while pending:
        target = pending.pop()
        if target in seen:
            continue
        seen.add(target)
        parent, key, values = target
        for table in catalog.values():
            for fk in table["foreign_keys"]:
                if fk["table"] == parent and tuple(fk["references"]) == key:
                    fields = tuple(table["primary_key"])
                    name = table["name"]
                    rows = sql.rows(f"SELECT {_qualified(fields, 'c')} FROM {name} AS c "
                                    f"WHERE {sql.match(fk['columns'], 'c')}", values)
                    pending.extend((name, fields, tuple(row)) for row in rows)
    return sorted({name for name, _, _ in seen})


def store_cases(sql, catalog):
    tutorial = (CONTRACT / "tutorial/kettle.sql").read_text()
    return {
        "tutorial": sql.rows(f"SELECT trading_date, {sql.cents('line_amount')}, "
                             f"{sql.cents('discount_amount')}, {sql.cents('merchandise_net')} "
                             f"FROM ({tutorial.strip().removesuffix(';')}) AS kettle ORDER BY trading_date"),
        "tiers": sql.rows("""
            SELECT r.trading_date, t.tier_name, t.valid_from
            FROM store_sale_receipt AS r JOIN customer_tier_history AS t
              ON t.source_id = r.customer_source_id AND t.customer_no = r.customer_no
             AND t.valid_from <= r.sold_at AND (t.valid_to IS NULL OR r.sold_at < t.valid_to)
            WHERE r.source_id = 'alder_pos' AND r.store_id = 17 AND r.till_no = '02'
              AND ((r.trading_date = '2016-05-31' AND r.receipt_no = '1049')
                OR (r.trading_date = '2016-06-01' AND r.receipt_no = '1008'))
            ORDER BY r.trading_date
        """),
        "accounts": sql.rows("""
            SELECT DISTINCT source_id, customer_id FROM customer_account_mapping
            WHERE customer_no = '4817' ORDER BY 1, 2
        """),
        "stock": sql.rows("""
            SELECT trading_date, on_hand_qty FROM store_inventory_daily
            WHERE store_id = 17 AND sku = 'KTL-100' AND trading_date BETWEEN '2016-06-01' AND '2016-06-04'
            ORDER BY trading_date
        """),
        "lines": sql.rows(f"""
            SELECT {_qualified(LINE, 'l')}, {sql.cents('l.line_amount')}, {sql.cents('l.discount_amount')}
            FROM store_sale_line AS l WHERE {_receipt_scope('l')}
            ORDER BY {_qualified(LINE, 'l')}
        """),
        "settled": sql.rows(sql.settlement(
            f"SELECT {_qualified(RECEIPT, 'r')} FROM store_sale_receipt AS r WHERE {_receipt_scope('r')}"
        )),
        "lost_basket_references": lost_basket_references(sql, catalog),
    }


def migration(sql):
    tables = ("regional_pos_feed_file_line", "regional_pos_stream_line", "store_sale_line")
    fields = ", ".join((*LINE, "local_item_code", "quantity", sql.cents("line_amount"),
                        sql.cents("discount_amount")))
    result = {table: sql.rows(f"SELECT {fields} FROM {table} WHERE {MIGRATION} ORDER BY {', '.join(LINE)}")
              for table in tables}
    result["settled"] = sql.rows(sql.settlement(
        f"SELECT {', '.join(RECEIPT)} FROM store_sale_receipt WHERE {MIGRATION}"
    ))
    return result


def fulfillment(sql):
    return {
        "refund": sql.rows(f"""
            WITH sale_period AS MATERIALIZED (
                SELECT sale.period_id, period.closed_at
                FROM ledger_entry AS sale JOIN accounting_period AS period USING (period_id)
                WHERE {sql.match(SALE_FIELDS, 'sale')}
            ), matching_refunds AS MATERIALIZED (
                SELECT f.refund_id, f.refunded_at, f.refund_amount, r.returned_qty
                FROM return_line AS r JOIN refund AS f USING (return_id)
                WHERE {sql.match(SALE_FIELDS, 'r')}
            ), posting AS MATERIALIZED (
                SELECT e.entry_id, e.period_id, e.posting_date, f.*
                FROM matching_refunds AS f JOIN ledger_entry AS e USING (refund_id)
            )
            SELECT sale.period_id, posting.period_id, posting.posting_date, posting.returned_qty,
                   {sql.cents('posting.refund_amount')}, {sql.cents('SUM(j.debit_amount)')},
                   {sql.cents('SUM(j.credit_amount)')},
                   CASE WHEN sale.closed_at < posting.refunded_at THEN 1 ELSE 0 END
            FROM sale_period AS sale CROSS JOIN posting JOIN ledger_line AS j USING (entry_id)
            GROUP BY sale.period_id, posting.period_id, posting.posting_date, posting.returned_qty,
                     posting.refund_amount, sale.closed_at, posting.refunded_at
        """, (*MAY, *MAY)),
        "web": sql.rows(f"""
            WITH allocation AS (
                SELECT l.web_order_id, l.order_line_no, CAST(SUM(l.shipped_qty) AS BIGINT) AS shipped,
                       COUNT(DISTINCT s.ship_from_location_id) AS locations
                FROM outbound_shipment_line AS l JOIN outbound_shipment AS s USING (shipment_id)
                WHERE l.web_order_id IN ('WB-210402-01', 'WB-210402-02')
                GROUP BY l.web_order_id, l.order_line_no
            ), raw AS (
                SELECT w.web_order_id, w.line_no, SUM(w.net_merchandise_amount) AS multiplied
                FROM web_order_line AS w JOIN outbound_shipment_line AS l
                  ON l.web_order_id = w.web_order_id AND l.order_line_no = w.line_no
                WHERE w.web_order_id IN ('WB-210402-01', 'WB-210402-02')
                GROUP BY w.web_order_id, w.line_no
            )
            SELECT w.web_order_id, w.line_no, w.ordered_qty, a.shipped, a.locations,
                   {sql.cents('w.net_merchandise_amount')}, {sql.cents('raw.multiplied')}
            FROM web_order_line AS w JOIN allocation AS a
              ON a.web_order_id = w.web_order_id AND a.order_line_no = w.line_no
            JOIN raw ON raw.web_order_id = w.web_order_id AND raw.line_no = w.line_no
            ORDER BY 1, 2
        """),
    }
