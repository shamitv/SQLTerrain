# Difficulty 10 · Audit a transaction from order to settlement

Use records from different teams to test what happened at Alder House. Each investigation states which transactions qualify and shows where the evidence ends. Timestamps use UTC. SQLite returns money in cents and PostgreSQL returns currency units.

Skills include reconciling independent records, tracing quantities through several systems, testing competing explanations and reporting uncertainty.

[← Level 9](difficulty_9.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md)

## 1. Check invoice quantities against signed receipts

Which supplier invoice lines have support for every billed unit on the correct purchase line, without allocating the same receipt beyond its capacity?

```sql
WITH allocations AS (
    SELECT m.invoice_id, m.invoice_line_no, m.matched_qty,
           r.order_id, r.order_line_no, r.received_qty,
           SUM(m.matched_qty) OVER (
               PARTITION BY m.receiving_id, m.receipt_line_no
           ) AS total_claimed
    FROM supplier_invoice_receipt_match AS m
    JOIN goods_receipt_line AS r
      ON r.receiving_id = m.receiving_id AND r.line_no = m.receipt_line_no
),
checks AS (
    SELECT i.invoice_id, i.line_no, i.billed_qty,
           COUNT(a.invoice_id) AS matches, SUM(a.matched_qty) AS matched_units,
           SUM(CASE WHEN a.order_id <> i.order_id
                      OR a.order_line_no <> i.order_line_no THEN 1 ELSE 0 END)
               AS wrong_line,
           SUM(CASE WHEN a.total_claimed > a.received_qty THEN 1 ELSE 0 END)
               AS overallocated
    FROM supplier_invoice_line AS i
    LEFT JOIN allocations AS a
      ON a.invoice_id = i.invoice_id AND a.invoice_line_no = i.line_no
    GROUP BY i.invoice_id, i.line_no, i.billed_qty
)
SELECT invoice_id, line_no, billed_qty, matches, matched_units,
       CASE WHEN matches = 0 THEN 'no match'
            WHEN wrong_line > 0 THEN 'wrong purchase line'
            WHEN overallocated > 0 THEN 'receipt overallocated'
            WHEN matched_units <> billed_qty THEN 'quantity difference'
            ELSE 'supported' END AS finding
FROM checks
ORDER BY overallocated DESC, wrong_line DESC, matches DESC, invoice_id, line_no;
```

The window checks each receipt line across all invoices before the query switches to invoice lines. Two invoices can each appear fully matched while together claiming more units than the receiving team counted. The finding shows the first failed check.

## 2. Separate late payments from missing schedules

By currency, how many supplier invoices have schedules that cover the bill, and how many of those had every installment paid in full by its due date?

```sql
WITH billed AS (
    SELECT invoice_id, SUM(line_amount) AS bill
    FROM supplier_invoice_line
    GROUP BY invoice_id
),
installments AS (
    SELECT d.invoice_id, d.schedule_id, d.due_amount,
           SUM(CASE WHEN r.paid_on <= d.due_on THEN r.paid_amount ELSE 0 END)
               AS paid_by_due_date,
           SUM(r.paid_amount) AS paid_to_date
    FROM payable_due_schedule AS d
    LEFT JOIN supplier_remittance AS r ON r.schedule_id = d.schedule_id
    GROUP BY d.invoice_id, d.schedule_id, d.due_amount
),
scheduled AS (
    SELECT invoice_id, SUM(due_amount) AS scheduled_amount,
           SUM(CASE WHEN paid_by_due_date < due_amount THEN 1 ELSE 0 END) AS late_or_short,
           SUM(CASE WHEN COALESCE(paid_to_date, 0) < due_amount THEN 1 ELSE 0 END)
               AS still_short
    FROM installments
    GROUP BY invoice_id
),
results AS (
    SELECT i.currency,
           CASE WHEN b.bill IS NULL THEN 'no bill lines'
                WHEN s.invoice_id IS NULL THEN 'no schedule'
                WHEN s.scheduled_amount <> b.bill THEN 'schedule differs'
                WHEN s.still_short > 0 THEN 'covered, payment short'
                WHEN s.late_or_short > 0 THEN 'covered, paid late'
                ELSE 'covered, paid on time' END AS outcome
    FROM supplier_invoice AS i
    LEFT JOIN billed AS b ON b.invoice_id = i.invoice_id
    LEFT JOIN scheduled AS s ON s.invoice_id = i.invoice_id
)
SELECT currency, outcome, COUNT(*) AS invoices
FROM results
GROUP BY currency, outcome
ORDER BY currency, outcome;
```

Add the groups beginning with “covered” to find invoices whose schedules equal the bill. Testing each installment separately prevents an early overpayment on one schedule from hiding a late payment on another. A short payment describes the records through the snapshot date.

## 3. Trace a clearing difference to the till or the bank

For USD settlement batches, how much differs between the till and processor, and between the processor and bank?

```sql
WITH tender_totals AS (
    SELECT i.batch_id, i.source_id, i.store_id, i.till_no, i.trading_date,
           i.receipt_no, i.tender_no, SUM(i.cleared_amount) AS processed
    FROM tender_settlement_item AS i
    GROUP BY i.batch_id, i.source_id, i.store_id, i.till_no, i.trading_date,
             i.receipt_no, i.tender_no
),
processor AS (
    SELECT t.batch_id, COUNT(*) AS tender_count,
           SUM(p.settled_amount - p.change_amount) AS till_total,
           SUM(t.processed) AS processed_total
    FROM tender_totals AS t
    JOIN store_receipt_tender AS p
      USING (source_id, store_id, till_no, trading_date, receipt_no, tender_no)
    JOIN store_sale_receipt AS r
      USING (source_id, store_id, till_no, trading_date, receipt_no)
    GROUP BY t.batch_id
    HAVING MIN(r.currency) = 'USD' AND MAX(r.currency) = 'USD'
),
bank AS (
    SELECT b.batch_id, SUM(b.cleared_amount) AS deposited
    FROM bank_statement_line AS b
    JOIN bank_account AS a ON a.bank_account_id = b.bank_account_id
    GROUP BY b.batch_id
    HAVING MIN(a.currency) = 'USD' AND MAX(a.currency) = 'USD'
)
SELECT p.batch_id, p.tender_count, p.till_total, p.processed_total, b.deposited,
       p.processed_total - p.till_total AS processor_gap,
       b.deposited - p.processed_total AS bank_gap
FROM processor AS p
LEFT JOIN bank AS b ON b.batch_id = p.batch_id
ORDER BY p.tender_count DESC, p.batch_id;
```

A processor gap compares the linked tenders after change with the clearing items. A null bank gap means there was no comparable USD deposit. This comparison assumes each tender belongs to one batch. A tender split across batches would require allocating its till amount first.

## 4. Check corrections against the next stock observation

After a supervisor signed a count adjustment, did the first subsequent availability record for that bin and lot support the original count, the corrected count or neither?

```sql
WITH signed AS (
    SELECT s.signoff_id, t.bin_id, t.lot_id, s.signed_at,
           o.counted_units, r.recounted_units, a.corrected_units
    FROM stock_count_signoff AS s
    JOIN stock_count_adjustment AS a ON a.adjustment_id = s.adjustment_id
    JOIN stock_count_observation AS o ON o.observation_id = a.observation_id
    JOIN stock_count_recount AS r ON r.recount_id = a.recount_id
    JOIN stock_count_task AS t
      ON t.task_id = o.task_id AND t.task_id = r.task_id AND t.session_id = s.session_id
),
candidates AS (
    SELECT s.*, v.available_qty,
           ROW_NUMBER() OVER (
               PARTITION BY s.signoff_id ORDER BY v.observed_at
           ) AS observation_no
    FROM signed AS s
    LEFT JOIN inventory_availability_observation AS v
      ON v.bin_id = s.bin_id AND v.lot_id = s.lot_id AND v.observed_at > s.signed_at
),
comparison AS (
    SELECT CASE WHEN available_qty IS NULL THEN 'unobserved'
                WHEN available_qty = counted_units AND available_qty = corrected_units
                    THEN 'both'
                WHEN available_qty = corrected_units THEN 'correction only'
                WHEN available_qty = counted_units THEN 'original only'
                ELSE 'neither' END AS agrees_with,
           corrected_units - counted_units AS correction,
           corrected_units - recounted_units AS change_from_recount
    FROM candidates
    WHERE observation_no = 1
)
SELECT agrees_with, COUNT(*) AS signoffs,
       SUM(correction) AS net_correction_units,
       SUM(ABS(change_from_recount)) AS units_different_from_recount
FROM comparison
GROUP BY agrees_with
ORDER BY agrees_with;
```

The first later observation supplies a check from another process. Available units can differ from a physical count because of a hold or an intervening movement. A disagreement warrants investigation before reversing a signed correction.

## 5. Trace a receiving discrepancy into storage

Where a receiving inspection recorded a count variance, do the signed receipt and putaway quantities support the first count or the accepted quantity?

```sql
WITH receipt_lots AS (
    SELECT receiving_id, lot_id, COUNT(*) AS receipt_lines
    FROM goods_receipt_line
    GROUP BY receiving_id, lot_id
),
stored AS (
    SELECT receiving_id, lot_id, SUM(units) AS stored_units
    FROM stock_putaway
    GROUP BY receiving_id, lot_id
),
evidence AS (
    SELECT v.first_count_qty, v.accepted_qty,
           r.received_qty, s.stored_units, b.receipt_lines
    FROM receiving_count_variance AS v
    JOIN receiving_inspection AS i ON i.inspection_id = v.inspection_id
    JOIN goods_receipt_line AS r
      ON r.receiving_id = i.receiving_id AND r.line_no = i.receipt_line_no
    JOIN receipt_lots AS b ON b.receiving_id = r.receiving_id AND b.lot_id = r.lot_id
    LEFT JOIN stored AS s ON s.receiving_id = r.receiving_id AND s.lot_id = r.lot_id
),
findings AS (
    SELECT CASE WHEN receipt_lines > 1 THEN 'shared lot'
                WHEN stored_units IS NULL THEN 'no putaway record'
                WHEN stored_units <> received_qty THEN 'storage differs from receipt'
                WHEN received_qty = first_count_qty AND received_qty = accepted_qty THEN 'both'
                WHEN received_qty = first_count_qty THEN 'first count only'
                WHEN received_qty = accepted_qty THEN 'accepted count only'
                ELSE 'neither count' END AS finding,
           accepted_qty - first_count_qty AS correction
    FROM evidence
)
SELECT finding, COUNT(*) AS variances, SUM(correction) AS net_units_changed
FROM findings
GROUP BY finding
ORDER BY finding;
```

A putaway record identifies a receipt and lot. Several bins can hold portions of that lot. If the same lot spans several lines of one receipt, the bin totals alone cannot settle which quantity belonged to an individual line.

## 6. Verify the physical effect of a return decision

For return lines marked for restocking, how many have confirmed stock movements that restore the returned quantity at the counter location?

```sql
WITH decisions AS (
    SELECT c.return_id, c.line_no, d.disposition_id, d.decided_at
    FROM return_condition_check AS c
    JOIN return_disposition AS d ON d.check_id = c.check_id
    WHERE d.disposition_code = 'restock'
),
confirmed AS (
    SELECT DISTINCT d.return_id, d.line_no, f.movement_id
    FROM decisions AS d
    JOIN return_restock_confirmation AS f
      ON f.disposition_id = d.disposition_id AND f.confirmed_at >= d.decided_at
),
movements AS (
    SELECT c.return_id, c.line_no, m.location_id, SUM(m.quantity_delta) AS restored
    FROM confirmed AS c
    JOIN stock_movement AS m
      ON m.movement_id = c.movement_id AND m.return_id = c.return_id
     AND m.return_line_no = c.line_no
    GROUP BY c.return_id, c.line_no, m.location_id
),
review AS (
    SELECT CASE WHEN l.web_order_id IS NOT NULL AND l.sale_source_id IS NULL THEN 'web'
                WHEN l.sale_source_id IS NOT NULL AND l.web_order_id IS NULL THEN 'store'
                ELSE 'unclear' END AS origin,
           l.returned_qty, m.restored
    FROM (SELECT DISTINCT return_id, line_no FROM decisions) AS d
    JOIN return_line AS l ON l.return_id = d.return_id AND l.line_no = d.line_no
    JOIN return_header AS h ON h.return_id = l.return_id
    LEFT JOIN movements AS m
      ON m.return_id = l.return_id AND m.line_no = l.line_no AND m.location_id = h.location_id
)
SELECT origin, COUNT(*) AS return_lines,
       SUM(CASE WHEN restored = returned_qty THEN 1 ELSE 0 END) AS supported,
       SUM(CASE WHEN restored <> returned_qty THEN 1 ELSE 0 END) AS quantity_differs,
       COUNT(*) - COUNT(restored) AS no_matching_movement
FROM review
GROUP BY origin
ORDER BY origin;
```

A disposition records an intention. The confirmation identifies a movement, and the signed quantity shows its effect on stock. Counting each movement ID once prevents repeated confirmations from overstating the units restored.

## 7. Compare two monthly refund reports

For store returns tied to one original trading date and one refund posting period, which months change most when finance assigns the refund to the original sale month?

```sql
WITH original_sales AS (
    SELECT return_id,
           CASE WHEN COUNT(*) = COUNT(sale_trading_date)
                 AND MIN(sale_trading_date) = MAX(sale_trading_date)
                THEN MIN(sale_trading_date) END AS sale_date
    FROM return_line
    GROUP BY return_id
),
postings AS (
    SELECT refund_id, MIN(period_id) AS posted_period
    FROM ledger_entry
    WHERE refund_id IS NOT NULL
    GROUP BY refund_id
    HAVING COUNT(DISTINCT period_id) = 1
),
eligible AS MATERIALIZED (
    SELECT f.currency, f.refund_amount, s.sale_date, j.posted_period
    FROM refund AS f
    JOIN original_sales AS s ON s.return_id = f.return_id
    JOIN postings AS j ON j.refund_id = f.refund_id
    WHERE s.sale_date IS NOT NULL
),
reports AS (
    SELECT e.currency, p.period_id, e.refund_amount AS by_sale, 0 AS by_posting
    FROM eligible AS e
    JOIN accounting_period AS p ON p.starts_on <= e.sale_date AND e.sale_date < p.ends_before
    UNION ALL
    SELECT currency, posted_period, 0, refund_amount
    FROM eligible
)
SELECT currency, period_id, SUM(by_sale) AS sale_basis, SUM(by_posting) AS posting_basis,
       SUM(by_sale) - SUM(by_posting) AS period_shift
FROM reports
GROUP BY currency, period_id
ORDER BY ABS(SUM(by_sale) - SUM(by_posting)) DESC, currency, period_id
LIMIT 12;
```

`MATERIALIZED` builds the eligible refund list once for both reports. A positive shift puts more refunds in the month under the sale-date policy. Each refund enters both reports once, so shifts should sum to zero within each currency across the full history. The displayed twelve rows need not balance.

## 8. Distinguish a posted refund from a confirmed payout

How much refund value has both a matching journal credit and a matching payment settlement, and how much has only partial evidence?

```sql
WITH journals AS (
    SELECT e.refund_id, e.currency, SUM(l.credit_amount - l.debit_amount) AS credited
    FROM ledger_entry AS e
    JOIN ledger_line AS l ON l.entry_id = e.entry_id
    WHERE e.refund_id IS NOT NULL
      AND l.account_code IN ('tender_clearing', 'web_receivable')
    GROUP BY e.refund_id, e.currency
),
payments AS (
    SELECT i.refund_id, SUM(s.settled_amount) AS paid
    FROM refund_payment_instruction AS i
    JOIN refund_settlement AS s ON s.instruction_id = i.instruction_id
    GROUP BY i.refund_id
),
classified AS (
    SELECT f.currency, f.refund_amount,
           CASE WHEN j.credited IS NULL THEN 'no credit record'
                WHEN j.credited = f.refund_amount THEN 'credit matches'
                ELSE 'credit differs' END AS journal_check,
           CASE WHEN p.paid IS NULL THEN 'no settlement record'
                WHEN p.paid = f.refund_amount THEN 'payment matches'
                ELSE 'payment differs' END AS payment_check
    FROM refund AS f
    LEFT JOIN journals AS j ON j.refund_id = f.refund_id AND j.currency = f.currency
    LEFT JOIN payments AS p ON p.refund_id = f.refund_id
)
SELECT currency, journal_check, payment_check, COUNT(*) AS refunds,
       SUM(refund_amount) AS refund_total
FROM classified
GROUP BY currency, journal_check, payment_check
ORDER BY currency, journal_check, payment_check;
```

The journal check uses the accounts that clear customer payments. The second check follows payment instructions to settlement records. Missing settlement history leaves the payout unverified even when finance posted the full amount.

## 9. Locate the first break in the packing process

For shipment lines with picking instructions, how often do confirmed picks, packed units and dispatched units agree with the requested quantity at the shipping site?

```sql
WITH picked AS (
    SELECT task_id, SUM(picked_units) AS units
    FROM warehouse_pick_confirmation
    GROUP BY task_id
),
tasks AS (
    SELECT t.shipment_id, t.shipment_line_no, w.location_id,
           SUM(t.requested_units) AS requested, SUM(p.units) AS confirmed,
           COUNT(*) - COUNT(p.task_id) AS missing_tasks
    FROM warehouse_pick_task AS t
    JOIN warehouse_pick_wave AS w ON w.wave_id = t.wave_id
    LEFT JOIN picked AS p ON p.task_id = t.task_id
    GROUP BY t.shipment_id, t.shipment_line_no, w.location_id
),
packed AS (
    SELECT i.shipment_id, i.shipment_line_no, s.location_id, SUM(i.packed_qty) AS units
    FROM shipment_package_item AS i
    JOIN shipment_package AS b ON b.package_id = i.package_id AND b.shipment_id = i.shipment_id
    JOIN warehouse_pack_station AS s ON s.station_id = b.station_id
    GROUP BY i.shipment_id, i.shipment_line_no, s.location_id
),
review AS (
    SELECT h.ship_from_location_id AS site,
           CASE WHEN t.missing_tasks > 0 THEN 'missing pick confirmation'
                WHEN t.confirmed <> t.requested THEN 'pick quantity differs'
                WHEN b.units IS NULL THEN 'no packing record at site'
                WHEN b.units <> t.confirmed THEN 'packed quantity differs'
                WHEN l.shipped_qty <> b.units THEN 'dispatch quantity differs'
                ELSE 'all stages agree' END AS finding
    FROM outbound_shipment_line AS l
    JOIN outbound_shipment AS h ON h.shipment_id = l.shipment_id
    JOIN tasks AS t ON t.shipment_id = l.shipment_id AND t.shipment_line_no = l.line_no
                   AND t.location_id = h.ship_from_location_id
    LEFT JOIN packed AS b ON b.shipment_id = l.shipment_id AND b.shipment_line_no = l.line_no
                         AND b.location_id = h.ship_from_location_id
)
SELECT site, finding, COUNT(*) AS shipment_lines
FROM review
GROUP BY site, finding
ORDER BY site, finding;
```

A shipment line can span several tasks and packages. Summing the two streams separately preserves the requested quantity. Each line with tasks at the shipping site gets one label for the earliest stage that lacks support or disagrees.

## 10. Decide when a web order line is complete

How many web order lines look complete from dispatch and pickup records, and how many also have a signed delivery or a matching stock issue for every unit?

```sql
WITH signed_packages AS (
    SELECT DISTINCT l.package_id
    FROM parcel_label AS l
    JOIN parcel_delivery_attempt AS a ON a.parcel_id = l.parcel_id
    JOIN parcel_delivery_proof AS p ON p.attempt_id = a.attempt_id
    WHERE a.outcome = 'delivered' AND p.signed_at >= a.attempted_at
),
delivered AS (
    SELECT i.shipment_id, i.shipment_line_no, SUM(i.packed_qty) AS signed_units
    FROM shipment_package_item AS i
    JOIN signed_packages AS s ON s.package_id = i.package_id
    GROUP BY i.shipment_id, i.shipment_line_no
),
activity AS (
    SELECT l.web_order_id, l.order_line_no, l.shipped_qty AS units,
           CASE WHEN d.signed_units = l.shipped_qty THEN 1 ELSE 0 END AS supported
    FROM outbound_shipment_line AS l
    LEFT JOIN delivered AS d
      ON d.shipment_id = l.shipment_id AND d.shipment_line_no = l.line_no
    UNION ALL
    SELECT r.web_order_id, r.order_line_no, p.picked_up_qty,
           CASE WHEN m.location_id = r.location_id AND b.sku = l.sku
                  AND m.quantity_delta = -p.picked_up_qty THEN 1 ELSE 0 END
    FROM web_order_reservation AS r
    JOIN web_order_pickup AS p ON p.reservation_id = r.reservation_id
    JOIN web_order_line AS l ON l.web_order_id = r.web_order_id AND l.line_no = r.order_line_no
    LEFT JOIN stock_movement AS m ON m.movement_id = p.stock_movement_id
    LEFT JOIN stock_lot AS b ON b.lot_id = m.lot_id
),
totals AS (
    SELECT web_order_id, order_line_no, SUM(units) AS handled, MIN(supported) AS all_supported
    FROM activity
    GROUP BY web_order_id, order_line_no
),
assessment AS (
    SELECT CASE WHEN t.handled IS NULL THEN 'no dispatch or pickup'
                WHEN t.handled <> l.ordered_qty THEN 'quantity differs'
                WHEN t.all_supported = 1 THEN 'complete with supporting records'
                ELSE 'complete by activity only' END AS outcome
    FROM web_order_line AS l
    LEFT JOIN totals AS t ON t.web_order_id = l.web_order_id AND t.order_line_no = l.line_no
)
SELECT outcome, COUNT(*) AS order_lines
FROM assessment
GROUP BY outcome
ORDER BY outcome;
```

Both “complete” groups satisfy the operational definition. The stricter one requires every shipment line to have matching signed package quantities and every pickup to have a matching issue at the right location for the right SKU. A reservation alone contributes no units. Missing delivery evidence leaves receipt by the shopper uncertain.
