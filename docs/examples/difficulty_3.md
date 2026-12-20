# Difficulty 3 · Summarize groups of records

The same sale can add one receipt and several items to a report. These requests show how to choose what to count and which records belong together. Timestamps use UTC. For the refund example, SQLite stores money in integer cents and PostgreSQL stores it in decimal currency units.

Skills include `COUNT`, `MIN`, `MAX`, `SUM`, `AVG`, grouping with `GROUP BY` and filtering groups with `HAVING`.

[← Level 2](difficulty_2.md) · [All levels](README.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 4 →](difficulty_4.md)

## 1. Price a customer platform

**Head of Customer Analytics**

> A software vendor prices its service by customer profile. If we load one profile for every identified customer we have on file, how many profiles should I ask them to quote for?

```sql
SELECT COUNT(*) AS identified_customers
FROM customer;
```

The customer table has one row per identified customer. `COUNT(*)` gives the volume for the quote even when one customer has accounts in several systems. The estimate includes customers who haven’t shopped recently.

## 2. Choose years for a loyalty comparison

**Marketing Analyst**

> I want to compare account openings across the original and acquired chains over the same years. What are the earliest and latest opening dates we have for each system?

```sql
SELECT source_id,
       MIN(opened_on) AS first_opening,
       MAX(opened_on) AS last_opening
FROM customer_account
GROUP BY source_id
ORDER BY source_id;
```

`MIN` and `MAX` give the boundaries of the recorded openings for each system. Check the overlapping years for gaps and partial coverage before comparing counts. A customer can join a rewards program after opening an account.

## 3. Check receipt coverage for a repeat-purchase report

**Business Intelligence Analyst**

> I need to explain how many store purchases we might leave out of our repeat-purchase report. For each till system, how many receipts do we have for 2025 and how many carry a customer number?

```sql
SELECT source_id,
       COUNT(*) AS receipts,
       COUNT(customer_no) AS receipts_with_number
FROM store_sale_receipt
WHERE trading_date >= '2025-01-01'
  AND trading_date < '2026-01-01'
GROUP BY source_id
ORDER BY source_id;
```

`COUNT(*)` includes every receipt in the year. `COUNT(customer_no)` skips missing numbers and counts repeat purchases separately. A number on the receipt still needs to be matched to the right customer within its issuing system.

## 4. Reconcile the quarter’s refund register

**Finance Manager**

> I’m checking the refund figures in our last quarterly report for 2025. How many refunds did we issue from October through December, and how much did they total in each currency?

```sql
SELECT currency,
       COUNT(*) AS refund_count,
       SUM(refund_amount) AS total_refunded
FROM refund
WHERE refunded_at >= '2025-10-01T00:00:00.000000Z'
  AND refunded_at < '2026-01-01T00:00:00.000000Z'
GROUP BY currency
ORDER BY currency;
```

Each refund contributes once to its currency’s count and total. The quarter follows the time of issue. Check settlement dates separately if a payment crosses the quarter boundary.

## 5. Shortlist products for an online bestseller feature

**E-commerce Merchandiser**

> We have room for ten products in a feature on our all-time web bestsellers. Which SKUs lead on units ordered across our web sales history? I’ll check availability before we publish.

```sql
SELECT sku, SUM(ordered_qty) AS units_ordered
FROM web_order_line
GROUP BY sku
ORDER BY units_ordered DESC, sku
LIMIT 10;
```

A customer can order several units on one line. `SUM(ordered_qty)` counts all of them. The ranking measures units ordered, so later returns leave the shortlist unchanged.

## 6. Review shelf space at Linden Street

**Store Manager**

> I’m reviewing how much space we give each product at Linden Street, store 17. How many units of each SKU did we typically have at month end in 2025? Please include the number of counts behind each average.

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

Each count measures stock at one point in time. `AVG` uses the recorded counts, and `months_observed` shows how many months contributed. The average can hide peaks in the space needed.

## 7. Choose sites for a peak-season review

**Logistics Manager**

> I can visit five shipping teams to review how they handled the holiday rush. Which locations sent the most shipments in the last quarter of 2025, and how many did each send?

```sql
SELECT ship_from_location_id, COUNT(*) AS shipments
FROM outbound_shipment
WHERE shipped_at >= '2025-10-01T00:00:00.000000Z'
  AND shipped_at < '2026-01-01T00:00:00.000000Z'
GROUP BY ship_from_location_id
ORDER BY shipments DESC, ship_from_location_id
LIMIT 5;
```

The shipment header gives one row per dispatch. A shipment carrying several products still contributes one to its origin’s count. This ranks sites by dispatch volume alone.

## 8. Plan a review of returns controls

**Risk Manager**

> I need to split our review time between the two till systems. How many returns did each record during 2025, and how many locations handled those returns?

```sql
SELECT source_id,
       COUNT(*) AS returns_recorded,
       COUNT(DISTINCT location_id) AS return_locations
FROM return_header
WHERE returned_at >= '2025-01-01T00:00:00.000000Z'
  AND returned_at < '2026-01-01T00:00:00.000000Z'
GROUP BY source_id
ORDER BY source_id;
```

Each return header counts once, however many items came back. `COUNT(DISTINCT location_id)` counts each location once within its system, giving the reviewer a separate measure of how widely the work is spread.

## 9. Identify suppliers for routing reviews

**Senior Buyer**

> I’m planning routing reviews with suppliers we asked to ship to at least three different sites in 2025. Who qualifies, and how many destinations did we specify for each? I’ll start with the widest networks.

```sql
SELECT supplier_id, COUNT(DISTINCT destination_id) AS destinations
FROM purchase_order
WHERE ordered_on >= '2025-01-01'
  AND ordered_on < '2026-01-01'
GROUP BY supplier_id
HAVING COUNT(DISTINCT destination_id) >= 3
ORDER BY destinations DESC, supplier_id;
```

`WHERE` selects orders placed in 2025. `HAVING` then keeps suppliers whose orders name at least three distinct destinations. A delivery record would be needed to confirm that goods reached a site.

## 10. Find examples for returns training

**Store Trainer**

> I want the Linden Street team to practice refunding one item while the shopper keeps the rest. Which December 2025 receipts from store 17 have at least two item lines, and how many lines are on each?

```sql
SELECT source_id, store_id, till_no, trading_date, receipt_no,
       COUNT(*) AS item_lines
FROM store_sale_line
WHERE store_id = 17
  AND trading_date >= '2025-12-01'
  AND trading_date < '2026-01-01'
GROUP BY source_id, store_id, till_no, trading_date, receipt_no
HAVING COUNT(*) >= 2
ORDER BY item_lines DESC, trading_date, source_id, store_id, till_no, receipt_no;
```

The five grouping columns identify a receipt even when another till reuses its number. `HAVING` keeps receipts with at least two lines. A single line for three units would leave the trainee with only one line to choose from.
