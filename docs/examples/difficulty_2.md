# Difficulty 2 · Find records that meet a condition

Use `WHERE` to answer questions about specific products, locations and periods. Each example reads one table and returns only the rows that match.

Skills include comparisons, `IN`, `LIKE`, `BETWEEN`, date ranges and tests for missing values.

[← Level 1](difficulty_1.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 3 →](difficulty_3.md)

## 1. Locate distribution centers

Which sites does Alder House classify as distribution centers?

```sql
SELECT location_id, location_name, time_zone
FROM location
WHERE location_type = 'distribution_center'
ORDER BY location_id;
```

The filter uses the site's recorded type. The name can vary without affecting the match.

## 2. Check stock feed start dates

When did stores 17, 24 and 1000 begin sending nightly stock data?

```sql
SELECT location_id, location_name, stock_feed_from
FROM location
WHERE location_id IN (17, 24, 1000)
ORDER BY location_id;
```

`IN` accepts any of the three IDs. The feed start date sets the earliest point at which to look for nightly observations.

## 3. Search for tea towels

Which products with “tea towel” in the name come first in SKU order?

```sql
SELECT sku, product_name
FROM product
WHERE LOWER(product_name) LIKE '%tea towel%'
ORDER BY sku
LIMIT 10;
```

`LOWER` makes capitalization consistent. The percent signs allow other text before and after the phrase, and the query shows the first ten matches.

## 4. Flag heavy packs

Which are the ten heaviest packs with a gross weight of at least two kilograms?

```sql
SELECT pack_id, gross_g, net_g
FROM product_pack_weight
WHERE gross_g >= 2000
ORDER BY gross_g DESC, pack_id
LIMIT 10;
```

The warehouse records weights in grams. The threshold includes a pack weighing exactly 2,000 grams with its packaging.

## 5. Find low closing balances

Which ten store and SKU combinations had the lowest recorded balances between zero and two units at the close of December 31, 2025?

```sql
SELECT store_id, sku, on_hand_qty
FROM store_inventory_daily
WHERE trading_date = '2025-12-31'
  AND on_hand_qty BETWEEN 0 AND 2
ORDER BY on_hand_qty, store_id, sku
LIMIT 10;
```

`BETWEEN` includes both endpoints. The result shows the ten lowest qualifying balances. A recorded zero qualifies, while a missing observation leaves the closing balance unknown.

## 6. Review a month's first orders

What were the first ten purchase orders of December 2025?

```sql
SELECT order_id, ordered_on, supplier_id, destination_id
FROM purchase_order
WHERE ordered_on >= '2025-12-01'
  AND ordered_on < '2026-01-01'
ORDER BY ordered_on, order_id
LIMIT 10;
```

The range starts on December 1 and stops before January 1. Orders placed on the same day appear in ID order.

## 7. Find receipts without an account

What are the ten most recent store receipts without a customer number?

```sql
SELECT source_id, store_id, till_no, trading_date, receipt_no, sold_at
FROM store_sale_receipt
WHERE customer_no IS NULL
ORDER BY sold_at DESC, source_id, store_id, till_no, trading_date, receipt_no
LIMIT 10;
```

`IS NULL` finds receipts where the till captured no customer number. The shopper may still have a loyalty account.

## 8. Find returns linked to web purchases

Which return lines identify an original web order and item line?

```sql
SELECT return_id, line_no, web_order_id, web_order_line_no, returned_qty
FROM return_line
WHERE web_order_id IS NOT NULL
  AND web_order_line_no IS NOT NULL
ORDER BY return_id, line_no
LIMIT 10;
```

Both identifiers must be present to locate the original item. The result shows up to ten matches in return and line order.

## 9. Review recent delivery scans

What are the ten most recent parcel scans marked delivered from 2021 onward?

```sql
SELECT parcel_id, event_no, scanned_at
FROM parcel_tracking_event
WHERE status_code = 'delivered'
  AND scanned_at >= '2021-01-01T00:00:00.000000Z'
ORDER BY scanned_at DESC, parcel_id, event_no
LIMIT 10;
```

The timestamp marks the start of 2021 in UTC. Only delivery scans qualify, so earlier tracking events for the same parcel drop out.

## 10. Locate refund postings

What were the last ten journal entries linked to refunds in the fourth quarter of 2025?

```sql
SELECT entry_id, refund_id, posting_date, posted_at, period_id
FROM ledger_entry
WHERE refund_id IS NOT NULL
  AND posting_date >= '2025-10-01'
  AND posting_date < '2026-01-01'
ORDER BY posting_date DESC, posted_at DESC, entry_id
LIMIT 10;
```

The quarter follows the ledger posting date. A customer may have received the refund on a different day.
