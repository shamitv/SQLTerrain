# Difficulty 6 · Build business measures in stages

Start with a business question, decide what each row should represent and use common table expressions (CTEs) to separate the steps. Timestamps use UTC. SQLite returns money in cents and PostgreSQL returns it in currency units.

Skills include conditional aggregation, combining sets of records and calculating percentages from grouped totals.

[← Level 5](difficulty_5.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 7 →](difficulty_7.md)

## 1. Card and cash payments

How many card and cash payments did each till system record in 2025, and what percentage of all payments used a card?

```sql
WITH payments AS (
    SELECT source_id, COUNT(*) AS total_payments,
           SUM(CASE WHEN tender_type = 'card' THEN 1 ELSE 0 END) AS card_payments,
           SUM(CASE WHEN tender_type = 'cash' THEN 1 ELSE 0 END) AS cash_payments
    FROM store_receipt_tender
    WHERE trading_date >= '2025-01-01' AND trading_date < '2026-01-01'
    GROUP BY source_id
)
SELECT source_id, total_payments, card_payments, cash_payments,
       ROUND(100.0 * card_payments / total_payments, 1) AS card_pct
FROM payments
ORDER BY source_id;
```

Each tender counts as a payment, so a receipt paid in two parts contributes twice. Multiplying by `100.0` before division keeps the fractional part of the percentage.

## 2. Accounts with several tier records

For each loyalty system, how many accounts have one tier record and how many have several?

```sql
WITH history AS (
    SELECT source_id, customer_no, COUNT(*) AS versions
    FROM customer_tier_history
    GROUP BY source_id, customer_no
)
SELECT source_id,
       SUM(CASE WHEN versions = 1 THEN 1 ELSE 0 END) AS one_record,
       SUM(CASE WHEN versions > 1 THEN 1 ELSE 0 END) AS several_records
FROM history
GROUP BY source_id
ORDER BY source_id;
```

The first grouping gives each account with tier history one row. Several recorded versions can carry the same tier name, so this measures the number of versions.

## 3. Campaign discounts

How many distinct products appeared in campaigns at each location, and how many had a positive discount in at least one campaign?

```sql
WITH offers AS (
    SELECT c.location_id, i.sku,
           MAX(CASE WHEN i.unit_discount > 0 THEN 1 ELSE 0 END) AS discounted
    FROM sales_campaign AS c
    JOIN sales_campaign_item AS i ON i.campaign_id = c.campaign_id
    GROUP BY c.location_id, i.sku
)
SELECT o.location_id, l.location_name, COUNT(*) AS featured_skus,
       SUM(o.discounted) AS discounted_skus
FROM offers AS o
JOIN location AS l ON l.location_id = o.location_id
GROUP BY o.location_id, l.location_name
ORDER BY o.location_id;
```

Taking the maximum of the zeroes and ones marks a product if any campaign discounted it. Each SKU contributes at most once to a location's total.

## 4. Journal activity by account

How much did finance post in debits and credits to each active ledger account in 2025, by currency?

```sql
WITH postings AS (
    SELECT l.account_code, e.currency,
           SUM(l.debit_amount) AS debits, SUM(l.credit_amount) AS credits
    FROM ledger_entry AS e
    JOIN ledger_line AS l ON l.entry_id = e.entry_id
    WHERE e.posting_date >= '2025-01-01' AND e.posting_date < '2026-01-01'
    GROUP BY l.account_code, e.currency
)
SELECT p.account_code, a.account_name, p.currency,
       p.debits, p.credits, p.debits - p.credits AS net_debit
FROM postings AS p
JOIN ledger_account AS a ON a.account_code = p.account_code
ORDER BY p.currency, p.account_code;
```

The entry determines the posting date and currency. The lines supply amounts for each account. A negative net debit means credits exceeded debits during the year.

## 5. Original sales channels for returns

For each system recording returns, how many returned units trace back to store purchases and how many to web orders?

```sql
WITH origins AS (
    SELECT h.source_id, l.returned_qty,
           CASE
               WHEN l.sale_source_id IS NOT NULL AND l.web_order_id IS NULL THEN 'store'
               WHEN l.web_order_id IS NOT NULL AND l.sale_source_id IS NULL THEN 'web'
               ELSE 'unclear'
           END AS purchase_channel
    FROM return_header AS h
    JOIN return_line AS l ON l.return_id = h.return_id
)
SELECT source_id,
       SUM(CASE WHEN purchase_channel = 'store' THEN returned_qty ELSE 0 END) AS store_units,
       SUM(CASE WHEN purchase_channel = 'web' THEN returned_qty ELSE 0 END) AS web_units,
       SUM(CASE WHEN purchase_channel = 'unclear' THEN returned_qty ELSE 0 END) AS unclear_units
FROM origins
GROUP BY source_id
ORDER BY source_id;
```

The return header identifies the system that took the return. The original sale references on each line identify where the customer bought the item. Ambiguous links get a separate count.

## 6. Web order sizes

How many web orders placed in 2025 contained one unit, two to three units, or at least four units?

```sql
WITH baskets AS (
    SELECT o.web_order_id, SUM(l.ordered_qty) AS units
    FROM web_order AS o
    JOIN web_order_line AS l ON l.web_order_id = o.web_order_id
    WHERE o.placed_at >= '2025-01-01T00:00:00.000000Z'
      AND o.placed_at < '2026-01-01T00:00:00.000000Z'
    GROUP BY o.web_order_id
)
SELECT SUM(CASE WHEN units = 1 THEN 1 ELSE 0 END) AS one_unit,
       SUM(CASE WHEN units BETWEEN 2 AND 3 THEN 1 ELSE 0 END) AS two_to_three,
       SUM(CASE WHEN units >= 4 THEN 1 ELSE 0 END) AS four_or_more
FROM baskets;
```

Summing quantities across each order gives the basket size. The three counts then classify whole orders, including those with several units on one line.

## 7. Store and web transaction counts

How many store receipts and web orders did each source record in 2025?

```sql
WITH transactions AS (
    SELECT 'store' AS channel, source_id
    FROM store_sale_receipt
    WHERE trading_date >= '2025-01-01' AND trading_date < '2026-01-01'
    UNION ALL
    SELECT 'web' AS channel, source_id
    FROM web_order
    WHERE placed_at >= '2025-01-01T00:00:00.000000Z'
      AND placed_at < '2026-01-01T00:00:00.000000Z'
)
SELECT channel, source_id, COUNT(*) AS transaction_count
FROM transactions
GROUP BY channel, source_id
ORDER BY channel, source_id;
```

Store receipts use the local trading date and web orders use the UTC placement time. `UNION ALL` keeps repeated source labels so every transaction contributes to the count.

## 8. Products common to purchasing and web orders

Which products appeared on both purchase orders and web orders in the last quarter of 2025, starting with the first ten by name?

```sql
WITH shared_skus AS (
    SELECT l.sku
    FROM purchase_order AS o
    JOIN purchase_order_line AS l ON l.order_id = o.order_id
    WHERE o.ordered_on >= '2025-10-01' AND o.ordered_on < '2026-01-01'
    INTERSECT
    SELECT l.sku
    FROM web_order AS o
    JOIN web_order_line AS l ON l.web_order_id = o.web_order_id
    WHERE o.placed_at >= '2025-10-01T00:00:00.000000Z'
      AND o.placed_at < '2026-01-01T00:00:00.000000Z'
)
SELECT p.sku, p.product_name
FROM shared_skus AS s
JOIN product AS p ON p.sku = s.sku
ORDER BY p.product_name, p.sku
LIMIT 10;
```

`INTERSECT` keeps each common SKU once. A match establishes activity in both channels, but tracing a particular unit from supplier to buyer would require more evidence.

## 9. Products unique to older collections

Which products appeared only in collections launched before 2015, starting with the first ten SKUs?

```sql
WITH launches AS (
    SELECT i.sku, c.launch_on
    FROM product_collection AS c
    JOIN product_collection_item AS i ON i.collection_id = c.collection_id
)
SELECT sku FROM launches WHERE launch_on < '2015-01-01'
EXCEPT
SELECT sku FROM launches WHERE launch_on >= '2015-01-01'
ORDER BY sku
LIMIT 10;
```

`EXCEPT` removes every SKU found in the later group. The date refers to the collection launch, so these results alone cannot establish when a product left the shelves.

## 10. Share of purchase orders

Which ten suppliers received the most purchase orders in 2025, and what share of all orders did each receive?

```sql
WITH supplier_counts AS (
    SELECT supplier_id, COUNT(*) AS orders_received
    FROM purchase_order
    WHERE ordered_on >= '2025-01-01' AND ordered_on < '2026-01-01'
    GROUP BY supplier_id
), totals AS (
    SELECT SUM(orders_received) AS all_orders
    FROM supplier_counts
)
SELECT s.supplier_id, s.supplier_name, c.orders_received,
       ROUND(100.0 * c.orders_received / t.all_orders, 2) AS order_pct
FROM supplier_counts AS c
JOIN supplier AS s ON s.supplier_id = c.supplier_id
CROSS JOIN totals AS t
ORDER BY c.orders_received DESC, s.supplier_id
LIMIT 10;
```

The totals CTE returns one row, so the cross join gives each supplier the same denominator. Calculating that total before applying the limit keeps smaller suppliers in the denominator.
