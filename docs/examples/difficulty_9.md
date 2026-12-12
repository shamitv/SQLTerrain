# Difficulty 9 · Compare records at different levels of detail

A sale, a parcel and a payment can describe the same purchase. Decide what each row should represent before adding amounts or counting events. SQLite returns money in cents and PostgreSQL returns currency units.

Skills include grouping before joins, matching historical identifiers, measuring duplicate counts and comparing independent records.

[← Level 8](difficulty_8.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 10 →](difficulty_10.md)

## 1. Measure the effect of splitting a shipment

How much web merchandise value would an inner join to dispatch lines add or lose if each joined row contributed the full sale amount?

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

Each order line contributes once to the original value. Zero matches would drop it from the inner join, one would preserve it and several would repeat it. Grouping by the number of matches keeps losses and overcounts from cancelling out.

## 2. Count shoppers across channels

Among customers with a valid account mapping at purchase time, how many shopped only in stores, only online or in both channels during 2024 UTC?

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

A pair of ones identifies customers who used both channels. Repeated purchases and multiple local accounts collapse to one customer. Purchases without a matching identity cannot establish cross-channel activity.

## 3. Test whether promotion codes identify discounts

For original-chain sales from 2009 through 2012, how often did a positive discount appear under each possible state of the promotion field?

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

Check for a missing joined line before examining its code. The three discount counts should add up to the line count in each group. A discount alone cannot identify which campaign funded it.

## 4. Check month-end stock against nightly balances

For each store, how many monthly counts preceded its nightly feed, lacked a matching close or disagreed with the same day's close?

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

A missing close leaves the difference unknown. A zero gap requires two observed quantities. This comparison uses one date at a time because adding successive closing balances would count the same stock repeatedly.

## 5. Follow partial deliveries to completion

For closed purchase lines received on several occasions, how many units were still due after the first arrival and after the last?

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

The receiving team can record several lots at one instant. Combining those lots first prevents an arbitrary tie from deciding what arrived first. A negative final balance indicates receipts above the ordered quantity.

## 6. Compare checkout selections with order quantities

On web orders with exactly one recorded checkout, which order and SKU combinations have the largest differences between selected and ordered units?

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
ORDER BY ABS(SUM(ordered) - SUM(selected)) DESC, web_order_id, sku
LIMIT 15;
```

The two systems can number their lines independently. Stacking quantities by order and SKU keeps items that appear on only one side. If the largest absolute difference is zero, all compared totals agree.

## 7. Look for offsetting journal errors

Which ten accounting periods and currencies have the largest total absolute imbalance across individual journal entries?

```sql
WITH balances AS (
    SELECT e.period_id, e.currency, e.entry_id, COUNT(l.line_no) AS line_count,
           SUM(l.debit_amount - l.credit_amount) AS balance
    FROM ledger_entry AS e
    LEFT JOIN ledger_line AS l ON l.entry_id = e.entry_id
    GROUP BY e.period_id, e.currency, e.entry_id
)
SELECT period_id, currency, COUNT(*) AS entries,
       SUM(CASE WHEN line_count = 0 THEN 1 ELSE 0 END) AS empty_entries,
       SUM(CASE WHEN balance <> 0 THEN 1 ELSE 0 END) AS unbalanced_entries,
       SUM(balance) AS net_difference,
       SUM(ABS(balance)) AS absolute_difference
FROM balances
GROUP BY period_id, currency
ORDER BY absolute_difference DESC NULLS LAST, period_id, currency
LIMIT 10;
```

Two entries can be out of balance in opposite directions. Taking the absolute value per entry exposes both errors. Empty entries need a separate count because their balance is unknown.

## 8. Find products bought together

Which ten pairs of different SKUs appeared on the most store receipts in 2025?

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

Each mapped SKU appears once per receipt even if the customer bought several units. Ordering the pair by SKU prevents counting both A with B and B with A.

## 9. Separate payment splits from basket size

How much did stores collect before tax in April 2018, grouped by currency, number of sale lines and number of tenders per receipt?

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

Stacking the three types of record lets each tender and tax component affect the total just once. The sale lines supply the basket size. Only receipts with all three types qualify, and later refunds fall outside this measure.

## 10. Attribute returns to products sold

Among SKUs with at least 20 units sold in stores in 2024, which ten had the highest fraction of those units returned by the end of the warehouse history?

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

The sale date defines the group, so a later return still counts against the original sale. Combining returns before the join keeps a second return from duplicating the original quantity. The percentage reflects recorded returns through 2025.
