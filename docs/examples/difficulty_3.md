# Difficulty 3 · Summarize groups of records

Count customers, compare activity across stores and summarize orders by product. For the refund example, SQLite stores money in integer cents and PostgreSQL stores it in decimal currency units.

Skills include `COUNT`, `MIN`, `MAX`, `SUM`, `AVG`, grouping with `GROUP BY` and filtering groups with `HAVING`.

[← Level 2](difficulty_2.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 4 →](difficulty_4.md)

## 1. Count identified customers

How many identified customers does Alder House have in the warehouse?

```sql
SELECT COUNT(*) AS identified_customers
FROM customer;
```

The customer table has one row per warehouse customer. Counting its rows gives a single total across all account systems.

## 2. Find the span of account openings

What are the earliest and latest account opening dates recorded by each customer system?

```sql
SELECT source_id,
       MIN(opened_on) AS first_opening,
       MAX(opened_on) AS last_opening
FROM customer_account
GROUP BY source_id
ORDER BY source_id;
```

Each source gets its own pair of dates. These dates describe the observed accounts and may cover only part of the system's operating history.

## 3. Measure customer identification at the till

How many receipts did each till system issue, and how many include a customer number?

```sql
SELECT source_id,
       COUNT(*) AS receipts,
       COUNT(customer_no) AS receipts_with_account
FROM store_sale_receipt
GROUP BY source_id
ORDER BY source_id;
```

`COUNT(*)` includes every receipt. `COUNT(customer_no)` skips missing numbers and counts repeat purchases by the same account separately.

## 4. Total refunds by currency

How many refunds did Alder House issue in each currency, and how much did they total?

```sql
SELECT currency,
       COUNT(*) AS refund_count,
       SUM(refund_amount) AS total_refunded
FROM refund
GROUP BY currency
ORDER BY currency;
```

Each refund contributes its amount once. Grouping by currency keeps the total in the currency of the original refund.

## 5. Rank products by web demand

Which ten SKUs account for the most units ordered through the web shop?

```sql
SELECT sku, SUM(ordered_qty) AS units_ordered
FROM web_order_line
GROUP BY sku
ORDER BY units_ordered DESC, sku
LIMIT 10;
```

A customer can order several units on one line. Summing the quantity captures those units even when the order contains just one line for that SKU.

## 6. Compare monthly stock counts

What was the average observed month-end count for each SKU at store 17 in 2025?

```sql
SELECT sku,
       COUNT(*) AS months_observed,
       AVG(counted_qty) AS average_units
FROM store_inventory_monthly
WHERE store_id = 17
  AND count_date >= '2025-01-01'
  AND count_date < '2026-01-01'
GROUP BY sku
ORDER BY sku;
```

Each count measures stock at one point in time. The number of observations shows how many month-end counts contributed to the average.

## 7. Find busy shipping locations

Which five locations dispatched the most outbound shipments?

```sql
SELECT ship_from_location_id, COUNT(*) AS shipments
FROM outbound_shipment
GROUP BY ship_from_location_id
ORDER BY shipments DESC, ship_from_location_id
LIMIT 5;
```

The shipment header gives one row per dispatch. A shipment carrying several products still contributes one to its origin's count.

## 8. Count locations that handle returns

How many returns and how many distinct return locations appear under each source system?

```sql
SELECT source_id,
       COUNT(*) AS returns_recorded,
       COUNT(DISTINCT location_id) AS return_locations
FROM return_header
GROUP BY source_id
ORDER BY source_id;
```

The first count measures return volume. The second counts each location once within its source, even if it handled many returns.

## 9. Find suppliers serving several destinations

Among suppliers with orders for at least three destinations in 2025, which ten had the widest reach?

```sql
SELECT supplier_id, COUNT(DISTINCT destination_id) AS destinations
FROM purchase_order
WHERE ordered_on >= '2025-01-01'
  AND ordered_on < '2026-01-01'
GROUP BY supplier_id
HAVING COUNT(DISTINCT destination_id) >= 3
ORDER BY destinations DESC, supplier_id
LIMIT 10;
```

`WHERE` restricts the orders to 2025 before grouping. `HAVING` then keeps suppliers whose orders name at least three different destinations.

## 10. Find receipts with several item lines

Which ten multi-line store receipts had the most item lines in December 2025?

```sql
SELECT source_id, store_id, till_no, trading_date, receipt_no,
       COUNT(*) AS item_lines
FROM store_sale_line
WHERE trading_date >= '2025-12-01'
  AND trading_date < '2026-01-01'
GROUP BY source_id, store_id, till_no, trading_date, receipt_no
HAVING COUNT(*) >= 2
ORDER BY item_lines DESC, trading_date, source_id, store_id, till_no, receipt_no
LIMIT 10;
```

The five grouping columns identify a receipt even when another till reuses its number. A line for three units still counts as one item line.
