# Difficulty 9 · Compare records at different levels of detail

A sale, a parcel and a payment can describe the same purchase. Decide what each row should represent before adding amounts or counting events. SQLite returns money in cents and PostgreSQL returns currency units.

Skills include grouping before joins, matching historical identifiers, measuring duplicate counts and comparing independent records.

[← Level 8](difficulty_8.md) · [All levels](README.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 10 →](difficulty_10.md)

## 1. Validate web sales on the dispatch dashboard

**Business Intelligence Analyst**

> I’m checking the dispatch dashboard before the executive review. If we count the full value of an order line each time it ships, how much web merchandise value would we count more than once? Show me separately what we’d miss on lines with no dispatch, by currency.

```sql
WITH dispatches AS (
    SELECT web_order_id, order_line_no, COUNT(*) AS copies
    FROM outbound_shipment_line
    GROUP BY web_order_id, order_line_no
),
sales AS (
    SELECT o.currency, l.net_merchandise_amount AS amount,
           COALESCE(d.copies, 0) AS copies
    FROM web_order_line AS l
    JOIN web_order AS o ON o.web_order_id = l.web_order_id
    LEFT JOIN dispatches AS d
      ON d.web_order_id = l.web_order_id AND d.order_line_no = l.line_no
)
SELECT currency, copies, COUNT(*) AS sale_lines,
       SUM(amount) AS original_value,
       SUM(amount * copies) AS joined_value,
       SUM(amount * (copies - 1)) AS difference
FROM sales
GROUP BY currency, copies
ORDER BY currency, copies;
```

Compare the original value with the value after an inner join to dispatch lines. Zero matches produce a negative difference. Multiple matches produce an overcount. Keeping those groups separate shows what a single net difference could hide.

## 2. Avoid counting the same shopper in two audiences

**Marketing Director**

> For a campaign aimed at 2024 shoppers, I want to budget for one contact per person even if they have several accounts. How many customers could we identify as shopping only in stores, only online or in both places?

```sql
WITH purchases AS (
    SELECT customer_source_id, customer_no, sold_at AS bought_at, 'store' AS channel
    FROM store_sale_receipt
    WHERE sold_at >= '2024-01-01' AND sold_at < '2025-01-01'
    UNION ALL
    SELECT customer_source_id, customer_no, placed_at, 'web'
    FROM web_order
    WHERE placed_at >= '2024-01-01' AND placed_at < '2025-01-01'
),
shoppers AS (
    SELECT m.customer_id,
           MAX(CASE WHEN p.channel = 'store' THEN 1 ELSE 0 END) AS used_store,
           MAX(CASE WHEN p.channel = 'web' THEN 1 ELSE 0 END) AS used_web
    FROM purchases AS p
    JOIN customer_account_mapping AS m
      ON m.source_id = p.customer_source_id AND m.customer_no = p.customer_no
     AND m.valid_from <= p.bought_at
     AND (m.valid_to IS NULL OR p.bought_at < m.valid_to)
    GROUP BY m.customer_id
)
SELECT used_store, used_web, COUNT(*) AS customers
FROM shoppers
GROUP BY used_store, used_web
ORDER BY used_store DESC, used_web DESC;
```

A purchase counts only when the account links to a customer at the time of the transaction in 2024 UTC. Two flags of one mean the same person used both channels. These counts estimate audience size from identifiable purchases and say nothing about permission to contact shoppers.

## 3. Check whether promotion codes capture discounts

**Marketing Analyst**

> If I use named promotions to rebuild the original chain’s discount history for 2009 through 2012, how many discounted sale lines will I miss? Separate blank codes, an explicit “none” and cases with no promotion record.

```sql
WITH observations AS (
    SELECT CASE WHEN p.line_no IS NULL THEN 'no record'
                WHEN p.promotion_code = '' THEN 'blank'
                WHEN p.promotion_code = 'NONE' THEN 'explicit none'
                ELSE 'named promotion' END AS field_state,
           l.discount_amount
    FROM store_sale_line AS l
    LEFT JOIN store_sale_line_promotion AS p
      USING (source_id, store_id, till_no, trading_date, receipt_no, line_no)
    WHERE l.source_id = 'alder_pos'
      AND l.trading_date >= '2009-01-01' AND l.trading_date < '2013-01-01'
)
SELECT field_state, COUNT(*) AS sale_lines,
       SUM(CASE WHEN discount_amount > 0 THEN 1 ELSE 0 END) AS discounted,
       SUM(CASE WHEN discount_amount = 0 THEN 1 ELSE 0 END) AS zero_discount,
       COUNT(*) - COUNT(discount_amount) AS unknown_discount
FROM observations
GROUP BY field_state
ORDER BY field_state;
```

The left join keeps lines without a promotion record separate from lines with a blank code. Add the `discounted` counts outside the named group to measure what a code-based report would miss. A discount alone cannot identify the campaign that funded it.

## 4. Decide where to check the stock counts

**Regional Inventory Supervisor**

> Which stores should I call about discrepancies in their month-end counts, and which should I ask for missing files? Show how often each store’s counts differed from that night’s balances and the biggest gap in units. Keep missing closes separate from counts taken before nightly reporting began.

```sql
WITH comparisons AS (
    SELECT m.store_id,
           CASE WHEN l.stock_feed_from IS NULL THEN 'no start date'
                WHEN m.count_date < l.stock_feed_from THEN 'before feed'
                WHEN d.trading_date IS NULL THEN 'missing close'
                WHEN m.counted_qty = d.on_hand_qty THEN 'agree'
                ELSE 'disagree' END AS outcome,
           m.counted_qty - d.on_hand_qty AS difference
    FROM store_inventory_monthly AS m
    JOIN location AS l ON l.location_id = m.store_id
    LEFT JOIN store_inventory_daily AS d
      ON d.store_id = m.store_id AND d.sku = m.sku
     AND d.trading_date = m.count_date
)
SELECT store_id, outcome, COUNT(*) AS item_counts,
       MAX(ABS(difference)) AS largest_observed_gap
FROM comparisons
GROUP BY store_id, outcome
ORDER BY store_id, outcome;
```

Each comparison covers one store, SKU and count date. Read the largest absolute gap in the `disagree` group to size the discrepancy. A missing close leaves the difference unknown, while an observed difference of zero means the two records agree.

## 5. Check when a purchase line can be closed

**Receiving Supervisor**

> I’m updating the dock team’s instructions for deliveries that arrive in parts. On closed purchase lines with more than one arrival at the destination, how many units were still due after the first delivery? Did the last delivery bring each line up to the quantity we ordered?

```sql
WITH arrivals AS (
    SELECT r.order_id, r.order_line_no, g.received_at,
           SUM(r.received_qty) AS units
    FROM goods_receipt_line AS r
    JOIN goods_receipt AS g ON g.receiving_id = r.receiving_id
    JOIN purchase_order AS o
      ON o.order_id = r.order_id AND o.destination_id = g.location_id
    GROUP BY r.order_id, r.order_line_no, g.received_at
),
sequenced AS (
    SELECT a.*,
           ROW_NUMBER() OVER (
               PARTITION BY order_id, order_line_no ORDER BY received_at
           ) AS arrival_no
    FROM arrivals AS a
)
SELECT l.order_id, l.line_no, l.ordered_qty, COUNT(*) AS arrival_times,
       l.ordered_qty - SUM(CASE WHEN s.arrival_no = 1 THEN s.units ELSE 0 END)
           AS due_after_first,
       l.ordered_qty - SUM(s.units) AS due_after_last
FROM purchase_order_line AS l
JOIN sequenced AS s ON s.order_id = l.order_id AND s.order_line_no = l.line_no
WHERE l.line_status = 'closed'
GROUP BY l.order_id, l.line_no, l.ordered_qty
HAVING COUNT(*) > 1
ORDER BY l.order_id, l.line_no;
```

Combine lots received at the destination at the same time before ranking arrivals. A positive final balance means the line closed short, zero means it arrived in full and a negative balance means the team received extra units.

## 6. Check that checkout preserves item quantities

**E-commerce Operations Manager**

> When a shopper questions an order quantity, should I have the support team check the original basket? For web orders with a single recorded checkout, compare the units selected with the units on the final order for each SKU. Put the biggest differences first.

```sql
WITH eligible AS (
    SELECT web_order_id
    FROM web_checkout
    GROUP BY web_order_id
    HAVING COUNT(*) = 1
),
activity AS (
    SELECT c.web_order_id, c.sku, c.selected_qty AS selected, 0 AS ordered
    FROM web_checkout_line AS c JOIN eligible USING (web_order_id)
    UNION ALL
    SELECT l.web_order_id, l.sku, 0, l.ordered_qty
    FROM web_order_line AS l JOIN eligible USING (web_order_id)
)
SELECT web_order_id, sku, SUM(selected) AS selected_units,
       SUM(ordered) AS ordered_units, SUM(ordered) - SUM(selected) AS change_units
FROM activity
GROUP BY web_order_id, sku
ORDER BY ABS(SUM(ordered) - SUM(selected)) DESC, web_order_id, sku;
```

Checkout and order lines can have different numbers. `UNION ALL` preserves items found on just one side before totaling by order and SKU. A positive change means the order has more units than the basket. If the first difference is zero, all compared quantities agree.

## 7. Check for journal errors that cancel out

**Internal Auditor**

> A month can balance even if individual journal entries don’t. To help me choose which months of 2025 to audit, how many entries were empty or out of balance each month? Show the size of the differences before and after they offset each other, by currency.

```sql
WITH balances AS (
    SELECT e.period_id, e.currency, e.entry_id, COUNT(l.line_no) AS line_count,
           SUM(l.debit_amount - l.credit_amount) AS balance
    FROM ledger_entry AS e
    JOIN accounting_period AS p ON p.period_id = e.period_id
    LEFT JOIN ledger_line AS l ON l.entry_id = e.entry_id
    WHERE p.starts_on >= '2025-01-01' AND p.starts_on < '2026-01-01'
    GROUP BY e.period_id, e.currency, e.entry_id
)
SELECT period_id, currency, COUNT(*) AS entries,
       SUM(CASE WHEN line_count = 0 THEN 1 ELSE 0 END) AS empty_entries,
       SUM(CASE WHEN balance <> 0 THEN 1 ELSE 0 END) AS unbalanced_entries,
       SUM(balance) AS net_difference,
       SUM(ABS(balance)) AS absolute_difference
FROM balances
GROUP BY period_id, currency
ORDER BY absolute_difference DESC NULLS LAST, period_id, currency;
```

Balance each entry first. A $20 debit excess on one entry and a $20 credit excess on another give a net difference of zero and an absolute difference of $40. Check empty entries separately because there are no amounts to compare.

## 8. Shortlist products for a shared display

**Visual Merchandiser**

> I’m choosing product pairs to try on the same display. Which ten pairs of different SKUs did shoppers buy together most often in stores in 2025? Count each basket once for a pair, even if someone bought several of either item.

```sql
WITH basket AS (
    SELECT DISTINCT l.source_id, l.store_id, l.till_no, l.trading_date,
           l.receipt_no, m.sku
    FROM store_sale_line AS l
    JOIN product_mapping AS m
      ON m.source_id = l.source_id AND m.local_item_code = l.local_item_code
     AND m.valid_from <= l.trading_date
     AND (m.valid_to IS NULL OR l.trading_date < m.valid_to)
    WHERE l.trading_date >= '2025-01-01' AND l.trading_date < '2026-01-01'
)
SELECT a.sku AS first_sku, b.sku AS second_sku, COUNT(*) AS receipts
FROM basket AS a
JOIN basket AS b USING (source_id, store_id, till_no, trading_date, receipt_no)
WHERE a.sku < b.sku
GROUP BY a.sku, b.sku
ORDER BY receipts DESC, first_sku, second_sku
LIMIT 10;
```

Keep one row per mapped SKU on each receipt, then pair it with higher SKU codes on the same receipt. That counts each combination once. Frequent pairings suggest candidates for a display test, though a popular item can appear in many pairs simply because it sells often.

## 9. Reconcile split payments to basket totals

**Financial Controller**

> Can you give me an independent total for checking how the April 2018 store report treats split payments? For each currency, show receipt counts and collections before tax by the number of item lines and payments on each receipt.

```sql
WITH components AS (
    SELECT source_id, store_id, till_no, trading_date, receipt_no,
           1 AS item, 0 AS tender, 0 AS tax_record, 0 AS amount
    FROM store_sale_line
    WHERE trading_date >= '2018-04-01' AND trading_date < '2018-05-01'
    UNION ALL
    SELECT source_id, store_id, till_no, trading_date, receipt_no,
           0, 1, 0, settled_amount - change_amount
    FROM store_receipt_tender
    WHERE trading_date >= '2018-04-01' AND trading_date < '2018-05-01'
    UNION ALL
    SELECT source_id, store_id, till_no, trading_date, receipt_no,
           0, 0, 1, -tax_amount
    FROM store_receipt_tax
    WHERE trading_date >= '2018-04-01' AND trading_date < '2018-05-01'
),
receipts AS (
    SELECT source_id, store_id, till_no, trading_date, receipt_no,
           SUM(item) AS item_lines, SUM(tender) AS tenders, SUM(amount) AS net
    FROM components
    GROUP BY source_id, store_id, till_no, trading_date, receipt_no
    HAVING SUM(item) > 0 AND SUM(tender) > 0 AND SUM(tax_record) > 0
)
SELECT currency, item_lines, tenders, COUNT(*) AS receipt_count,
       SUM(net) AS collected_before_tax
FROM receipts
JOIN store_sale_receipt USING (source_id, store_id, till_no, trading_date, receipt_no)
GROUP BY currency, item_lines, tenders
ORDER BY currency, item_lines, tenders;
```

Rebuild each receipt from item lines, payments after change and tax amounts before grouping receipts by basket size and payment count. Each payment and tax component enters once. Compare the report on the same basis using only receipts with all three records and excluding later refunds.

## 10. Choose products for a returns review

**Category Buyer**

> I want ten products to discuss with suppliers before we renew the range. Of the units sold in stores in 2024, which SKUs had the highest percentage returned by the end of 2025? Leave out products with fewer than 20 units sold so a single return on a slow seller doesn’t dominate the list.

```sql
WITH returns_by_line AS (
    SELECT sale_source_id, sale_store_id, sale_till_no, sale_trading_date,
           sale_receipt_no, sale_line_no, SUM(returned_qty) AS units
    FROM return_line
    WHERE sale_trading_date >= '2024-01-01' AND sale_trading_date < '2025-01-01'
    GROUP BY sale_source_id, sale_store_id, sale_till_no, sale_trading_date,
             sale_receipt_no, sale_line_no
),
totals AS (
    SELECT m.sku, SUM(l.quantity) AS sold_units,
           SUM(COALESCE(r.units, 0)) AS returned_units
    FROM store_sale_line AS l
    JOIN product_mapping AS m
      ON m.source_id = l.source_id AND m.local_item_code = l.local_item_code
     AND m.valid_from <= l.trading_date
     AND (m.valid_to IS NULL OR l.trading_date < m.valid_to)
    LEFT JOIN returns_by_line AS r
      ON r.sale_source_id = l.source_id AND r.sale_store_id = l.store_id
     AND r.sale_till_no = l.till_no AND r.sale_trading_date = l.trading_date
     AND r.sale_receipt_no = l.receipt_no AND r.sale_line_no = l.line_no
    WHERE l.trading_date >= '2024-01-01' AND l.trading_date < '2025-01-01'
    GROUP BY m.sku
    HAVING SUM(l.quantity) >= 20
)
SELECT sku, sold_units, returned_units,
       100.0 * returned_units / sold_units AS returned_percent
FROM totals
ORDER BY returned_percent DESC, sku
LIMIT 10;
```

Sum returns against each original sale line before joining so a second return cannot inflate the units sold. This keeps 2025 returns of 2024 purchases in the percentage. Ask suppliers about the reasons for returns before drawing conclusions about product quality.
