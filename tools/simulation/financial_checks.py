"""Reconcile separate documents at their issuing grain in a read-only snapshot."""

from datetime import date, timedelta

from ..reference_population import local_instant

RECEIPT = "source_id, store_id, till_no, trading_date, receipt_no"


def _pending(cutoff, days):
    """First possible trading date still awaiting a weekday clearing cycle."""
    while cutoff.weekday() >= 5:
        cutoff -= timedelta(days=1)
    for _ in range(days - 1):
        cutoff -= timedelta(days=1)
        while cutoff.weekday() >= 5:
            cutoff -= timedelta(days=1)
    return cutoff


def check(connection, postgres):
    """Return exact cents and counts. Missing statements at the horizon can be valid."""
    result = {}
    unit = 100 if postgres else 1
    end = date.fromisoformat(str(connection.execute("SELECT MAX(trading_date) FROM store_calendar").fetchone()[0]))
    horizon = local_instant(end + timedelta(days=1), 0)
    pending = _pending(end, 2)
    web_open = local_instant(pending, 0)
    refund_open = local_instant(_pending(end, 4), 0)

    def measure(label, sql):
        cursor = connection.execute(sql)
        for field, value in zip(cursor.description, cursor.fetchone(), strict=True):
            name = field[0]
            if name == "errors":
                if value:
                    raise ValueError(f"{label}: {value} reconciliation failures")
            else:
                result[name] = int((value or 0) * (unit if name.endswith("_cents") else 1))

    # The old tills include separate discovery records with lost discount
    # allocations. Till 03 has the continuous sales, price and settlement feed.
    key = RECEIPT
    due = f"""
        WITH lines AS (
            SELECT {key}, SUM(CASE WHEN source_id='alder_pos' AND trading_date<'2016-06-01'
                   THEN line_amount-discount_amount ELSE line_amount END) AS net,
                   COUNT(*)-COUNT(discount_amount) AS missing
            FROM store_sale_line WHERE till_no='03' GROUP BY {key}
        ), taxes AS (
            SELECT {key}, SUM(tax_amount) AS tax FROM store_receipt_tax
            WHERE till_no='03' GROUP BY {key}
        ), tenders AS (
            SELECT {key}, SUM(settled_amount-change_amount) AS paid, COUNT(*) AS parts
            FROM store_receipt_tender WHERE till_no='03' GROUP BY {key}
        ), receipts AS (
            SELECT r.trading_date, sold_at, net, missing, tax, paid, parts
            FROM store_sale_receipt r LEFT JOIN lines USING ({key})
            LEFT JOIN taxes USING ({key}) LEFT JOIN tenders USING ({key}) WHERE r.till_no='03'
        )
    """
    measure("receipt tender, tax or sale", due + f"""
        SELECT COUNT(*) AS receipts, SUM(net) AS store_net_cents, SUM(tax) AS store_tax_cents,
               SUM(paid) AS tender_cents, COUNT(*) FILTER (WHERE parts>1) AS split_tenders,
               COUNT(*) FILTER (WHERE paid IS NULL OR tax IS NULL OR net IS NULL OR missing<>0
                   OR net<=0 OR paid<>net+tax OR sold_at>='{horizon}'
                   OR (tax*100-net*8)*{unit} NOT BETWEEN -49 AND 50) AS errors
        FROM receipts""")
    measure("daily register journal", due + """
        , sales AS (SELECT trading_date AS posting_date, SUM(net) AS revenue, SUM(tax) AS taxes
                    FROM receipts GROUP BY trading_date),
        books AS (
            SELECT posting_date, SUM(CASE WHEN account_code='merchandise_sales' THEN credit_amount ELSE 0 END) AS revenue,
                   SUM(CASE WHEN account_code='tax_payable' THEN credit_amount ELSE 0 END) AS taxes
            FROM ledger_entry JOIN ledger_line USING(entry_id)
            WHERE sale_source_id IS NULL AND refund_id IS NULL AND entry_id IN (
                SELECT entry_id FROM ledger_line WHERE account_code='tender_clearing')
            GROUP BY posting_date
        ), differences AS (
            SELECT * FROM (SELECT * FROM sales EXCEPT SELECT * FROM books) a UNION ALL
            SELECT * FROM (SELECT * FROM books EXCEPT SELECT * FROM sales) b
        )
        SELECT COUNT(*) AS errors FROM differences""")
    measure("individual cleared tender", f"""
        WITH items AS (
            SELECT {key}, tender_no, COUNT(*) AS n, SUM(cleared_amount) AS paid,
                   MIN(location_id) AS location_id, MIN(processor_id) AS processor_id, MIN(settled_on) AS bank_day
            FROM tender_settlement_item JOIN tender_settlement_batch USING(batch_id)
            GROUP BY {key}, tender_no
        )
        SELECT COUNT(*) FILTER (WHERE n IS NULL) AS pending_tenders,
               SUM(settled_amount-change_amount) FILTER (WHERE n IS NULL) AS pending_tender_cents,
               COUNT(*) FILTER (WHERE (n IS NULL AND trading_date<'{pending}') OR n<>1
                  OR settled_amount-change_amount<>paid OR store_id<>location_id
                  OR UPPER(tender_type)<>processor_id OR bank_day<=trading_date OR bank_day>'{end}') AS errors
        FROM store_receipt_tender LEFT JOIN items USING({key}, tender_no) WHERE till_no='03'""")
    measure("bank deposit", f"""
        WITH items AS (
            SELECT batch_id, SUM(cleared_amount) AS expected FROM tender_settlement_item GROUP BY batch_id
        ), checks AS (
            SELECT statement_line_id, batch_id, MIN(checked_on) AS checked_on,
                   COUNT(*) AS matches, MIN(variance) AS variance
            FROM cash_reconciliation GROUP BY statement_line_id, batch_id
        ), statements AS (
            SELECT s.batch_id, COUNT(*) AS n, MIN(cleared_amount) AS actual, MIN(posted_on) AS posted,
                   MIN(checked_on) AS checked, SUM(COALESCE(matches,0)) AS matched, MIN(variance) AS residual
            FROM bank_statement_line s LEFT JOIN checks USING(statement_line_id,batch_id) GROUP BY s.batch_id
        )
        SELECT COUNT(*) AS deposits, SUM(actual) AS deposited_cents,
               COUNT(*) FILTER (WHERE expected IS NULL OR actual IS NULL OR expected<>actual OR n<>1 OR matched<>1
                   OR settled_on>posted OR posted>checked OR checked>'{end}' OR residual<>0) AS errors
        FROM tender_settlement_batch LEFT JOIN items USING(batch_id) LEFT JOIN statements USING(batch_id)""")
    if result["deposited_cents"] + result["pending_tender_cents"] != result["tender_cents"]:
        raise ValueError("deposit and outstanding tender total differs from tills")

    measure("journal balance or posting period", f"""
        WITH entries AS (
            SELECT entry_id, SUM(debit_amount) AS debits, SUM(credit_amount) AS credits,
                   MIN(debit_amount) AS min_debit, MIN(credit_amount) AS min_credit
            FROM ledger_line GROUP BY entry_id
        )
        SELECT COUNT(*) AS journals, SUM(debits) AS debit_cents, SUM(credits) AS credit_cents,
               COUNT(*) FILTER (WHERE debits IS NULL OR debits<>credits OR debits<=0 OR min_debit<0 OR min_credit<0
                    OR posting_date<starts_on OR posting_date>=ends_before
                    OR posted_at>='{horizon}' OR posted_at>closed_at) AS errors
        FROM ledger_entry LEFT JOIN entries USING(entry_id) JOIN accounting_period USING(period_id)""")

    # Group by the refund's return ID. Grouping by the joined header ID
    # makes SQLite scan all refunds for each header to preserve key order.
    measure("refund authorization, posting or settlement", f"""
        WITH credits AS (
            SELECT entry_id, SUM(credit_amount) AS credited FROM ledger_line GROUP BY entry_id
        ), instructions AS (
            SELECT refund_id, COUNT(*) AS instructions, MIN(instruction_id) AS instruction_id,
                   MIN(instructed_at) AS instructed_at, MIN(payment_amount) AS payment_amount
            FROM refund_payment_instruction GROUP BY refund_id
        ), settlements AS (
            SELECT instruction_id, COUNT(*) AS cleared, MIN(settled_amount) AS settled_amount,
                   MIN(settled_at) AS settled_at FROM refund_settlement GROUP BY instruction_id
        ), links AS (
            SELECT refund_id, COUNT(*) AS linked, MIN(entry_id) AS entry_id,
                   MIN(reconciled_amount) AS reconciled_amount FROM refund_journal_link GROUP BY refund_id
        ), refunds AS (
            SELECT f.return_id, COUNT(*) AS n, COUNT(f.refund_id) AS paid, COUNT(i.instruction_id) AS instructions,
                   COUNT(j.entry_id) AS linked, COUNT(e.entry_id) AS posted, MIN(refund_amount) AS amount,
                   COUNT(s.instruction_id) AS cleared, MIN(settled_amount) AS settled,
                   COUNT(*) FILTER (WHERE i.instructions<>1 OR j.linked<>1 OR s.cleared<>1
                     OR refund_amount<=0 OR refund_amount<>payment_amount
                     OR refund_amount<>reconciled_amount OR refund_amount<>credited OR refund_amount<>settled_amount
                     OR returned_at>refunded_at OR refunded_at>instructed_at OR instructed_at>=settled_at
                     OR posted_at<refunded_at OR settled_at>='{horizon}' OR instructed_at>='{horizon}'
                     OR (settled_at IS NULL AND instructed_at<'{refund_open}')) AS bad
            FROM refund f JOIN return_header h USING(return_id)
            LEFT JOIN instructions i USING(refund_id)
            LEFT JOIN settlements s USING(instruction_id)
            LEFT JOIN links j USING(refund_id)
            LEFT JOIN ledger_entry e ON e.entry_id=j.entry_id AND e.refund_id=f.refund_id
            LEFT JOIN credits ON credits.entry_id=e.entry_id GROUP BY f.return_id
        )
        SELECT COUNT(*) AS refunds, SUM(amount) AS refunded_cents, SUM(posted) AS posted_refunds,
               SUM(settled) AS settled_refund_cents, SUM(cleared) AS settled_refunds,
               COUNT(*) FILTER (WHERE cleared=0) AS pending_refunds,
               (SELECT COUNT(*) FROM return_header)-COUNT(*) +
               COUNT(*) FILTER (WHERE n<>1 OR paid<>1 OR instructions<>1 OR linked<>1 OR posted<>1 OR bad<>0) AS errors
        FROM refunds""")
    _refund_lines(measure, unit)
    _web(measure, horizon, web_open)
    _web_journals(measure, postgres)
    return result


def _refund_lines(measure, unit):
    # Independently recover returned merchandise from the original line.
    # Receipts carry tax at document grain. Returns round tax per returned unit.
    measure("returned quantity, merchandise or tax", f"""
        WITH items AS (
            SELECT r.return_id, r.returned_qty, r.web_order_id,
                   COALESCE(l.quantity,w.ordered_qty) AS bought,
                   CASE WHEN r.web_order_id IS NOT NULL THEN w.net_merchandise_amount
                        WHEN l.source_id='alder_pos' AND l.trading_date<'2016-06-01'
                        THEN l.line_amount-l.discount_amount ELSE l.line_amount END AS original
            FROM return_line r LEFT JOIN store_sale_line l
              ON r.sale_source_id=l.source_id AND r.sale_store_id=l.store_id AND r.sale_till_no=l.till_no
             AND r.sale_trading_date=l.trading_date AND r.sale_receipt_no=l.receipt_no AND r.sale_line_no=l.line_no
            LEFT JOIN web_order_line w ON w.web_order_id=r.web_order_id AND w.line_no=r.web_order_line_no
        ), reversal AS (
            SELECT refund_id, SUM(CASE WHEN account_code='sales_returns' THEN debit_amount ELSE 0 END) AS net,
                   SUM(CASE WHEN account_code='tax_payable' THEN debit_amount ELSE 0 END) AS tax
            FROM ledger_entry JOIN ledger_line USING(entry_id)
            WHERE refund_id IS NOT NULL GROUP BY refund_id
        )
        SELECT COUNT(*) FILTER (WHERE original IS NULL OR net IS NULL OR returned_qty<=0
            OR returned_qty>bought OR net*bought<>original*returned_qty OR net+tax<>refund_amount
            OR (web_order_id IS NULL AND (tax*100-net*8)*{unit} NOT BETWEEN -49 AND 50)
            OR (web_order_id IS NOT NULL AND tax<>0)) AS errors
        FROM refund LEFT JOIN items USING(return_id) LEFT JOIN reversal USING(refund_id)""")


def _web(measure, horizon, web_open):
    # Compare the lifecycle at order grain. A split delivery can have many
    # allocations but only one processor charge on the final handoff.
    measure("web order fulfillment or capture", f"""
        WITH orders AS (
            SELECT web_order_id, SUM(ordered_qty) AS units, SUM(net_merchandise_amount) AS amount,
                   COUNT(*) FILTER (WHERE sku LIKE 'AH-%') AS current_lines
            FROM web_order_line GROUP BY web_order_id
        ), shipped AS (
            SELECT web_order_id, COUNT(DISTINCT shipment_id) AS parcels, SUM(shipped_qty) AS sent,
                   MIN(shipped_at) AS first_ship, MAX(shipped_at) AS last_ship
            FROM outbound_shipment_line JOIN outbound_shipment USING(shipment_id) GROUP BY web_order_id
        ), pickups AS (
            SELECT reservation_id, SUM(picked_up_qty) AS picked, MAX(picked_up_at) AS last_pickup
            FROM web_order_pickup GROUP BY reservation_id
        ), slots AS (
            SELECT reservation_id, MAX(expires_at) AS deadline FROM pickup_hold_slot GROUP BY reservation_id
        ), holds AS (
            SELECT web_order_id, SUM(reserved_qty) AS reserved, SUM(picked) AS picked,
                   MAX(last_pickup) AS last_pickup, MIN(reserved_at) AS held, MAX(deadline) AS deadline
            FROM web_order_reservation LEFT JOIN pickups USING(reservation_id)
            LEFT JOIN slots USING(reservation_id) GROUP BY web_order_id
        ), status AS (
            SELECT web_order_id, COUNT(*) FILTER (WHERE status_code='expired') AS expired,
                   COUNT(*) FILTER (WHERE status_code='collected') AS collected,
                   MAX(occurred_at) AS latest FROM web_order_status_event GROUP BY web_order_id
        ), settlements AS (
            SELECT charge_id, COUNT(*) AS payments, SUM(settled_amount) AS paid, MIN(settled_at) AS cleared
            FROM web_payment_settlement GROUP BY charge_id
        ), charges AS (
            SELECT web_order_id, COUNT(*) AS n, MIN(charged_at) AS charged, SUM(charged_amount) AS captured,
                   SUM(payments) AS payments, SUM(paid) AS paid, MIN(cleared) AS cleared
            FROM web_payment_charge LEFT JOIN settlements USING(charge_id) GROUP BY web_order_id
        ), checked AS (
            SELECT *, COALESCE(picked,0)+COALESCE(sent,0) AS completed
            FROM web_order LEFT JOIN orders USING(web_order_id) LEFT JOIN shipped USING(web_order_id)
            LEFT JOIN holds USING(web_order_id) LEFT JOIN status USING(web_order_id) LEFT JOIN charges USING(web_order_id)
        )
        SELECT COUNT(*) AS web_orders, COUNT(*) FILTER (WHERE parcels>1) AS split_shipments,
               COUNT(*) FILTER (WHERE reserved IS NOT NULL) AS reservations,
               COUNT(*) FILTER (WHERE picked IS NOT NULL) AS collected,
               SUM(expired) AS expired, COUNT(*) FILTER (WHERE completed<units AND expired=0) AS unfulfilled,
               COUNT(captured) AS charges, SUM(captured) AS charged_cents, SUM(paid) AS web_settled_cents,
               COUNT(*) FILTER (WHERE captured IS NOT NULL AND paid IS NULL) AS pending_charges,
               COUNT(*) FILTER (WHERE units IS NULL OR latest IS NULL OR completed>units OR reserved<>units
                  OR (reserved IS NOT NULL AND (sent IS NOT NULL OR deadline IS NULL))
                  OR (expired>0 AND (reserved IS NULL OR completed<>0 OR collected>0))
                  OR (collected>0 AND picked IS NULL) OR expired>1 OR collected>1 OR held>last_pickup
                  OR (current_lines>0 AND picked IS NOT NULL AND collected<>1)
                  OR (current_lines>0 AND deadline<'{horizon}' AND picked IS NULL AND expired<>1)
                  OR last_pickup>deadline OR first_ship<placed_at OR latest>='{horizon}' OR placed_at>='{horizon}'
                  OR (completed=units AND captured IS NULL) OR (completed<>units AND captured IS NOT NULL)
                  OR n<>1 OR payments>1 OR amount<>captured OR paid<>captured OR charged<>COALESCE(last_pickup,last_ship)
                  OR charged>='{horizon}' OR charged>=cleared OR cleared>='{horizon}'
                  OR (cleared IS NULL AND charged<'{web_open}')) AS errors
        FROM checked""")


def _web_journals(measure, postgres):
    # The earlier standalone parcel observations lack associated journals.
    # All pickup records and all current SKU dispatches have posting coverage.
    # A partial dispatch earns revenue before the final card capture.
    # Handoffs are between 10 and 18 Eastern, within the same UTC calendar day.
    day = "CAST(handed_at AT TIME ZONE 'America/New_York' AS DATE)" if postgres else "date(handed_at)"
    measure("daily web journal", f"""
        WITH handoffs AS (
            SELECT shipped_at AS handed_at, l.net_merchandise_amount * d.shipped_qty / l.ordered_qty AS earned
            FROM outbound_shipment_line d JOIN outbound_shipment USING(shipment_id)
            JOIN web_order_line l ON l.web_order_id=d.web_order_id AND l.line_no=d.order_line_no
            WHERE l.sku LIKE 'AH-%'
            UNION ALL
            SELECT p.picked_up_at, l.net_merchandise_amount * p.picked_up_qty / l.ordered_qty
            FROM web_order_pickup p JOIN web_order_reservation r USING(reservation_id)
            JOIN web_order_line l ON l.web_order_id=r.web_order_id AND l.line_no=r.order_line_no
        ), revenue AS (
            SELECT {day} AS posting_date, SUM(earned) AS amount FROM handoffs GROUP BY 1
        ), posted AS (
            SELECT posting_date, SUM(debit_amount) AS amount FROM ledger_entry JOIN ledger_line USING(entry_id)
            WHERE account_code='web_receivable' AND refund_id IS NULL GROUP BY posting_date
        ), differences AS (
            SELECT * FROM (SELECT * FROM revenue EXCEPT SELECT * FROM posted) a UNION ALL
            SELECT * FROM (SELECT * FROM posted EXCEPT SELECT * FROM revenue) b
        )
        SELECT COUNT(*) AS errors FROM differences""")
