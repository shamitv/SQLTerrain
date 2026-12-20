# Difficulty 2 · Find records that meet a condition

An order date puts a purchase in a monthly review. A missing customer number can send a receipt to the loyalty team for a closer look. Each request uses `WHERE` to pick out the relevant records from one table. Timestamps use UTC.

Skills include comparisons, `IN`, `LIKE`, `BETWEEN`, date ranges and tests for missing values.

[← Level 1](difficulty_1.md) · [All levels](README.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 3 →](difficulty_3.md)

## 1. Set local dispatch cutoffs

**Transport Planner**

> I’m drawing up a pickup timetable for distribution centers only. Which sites should I include, and which time zone should I use for each local cutoff?

```sql
SELECT location_id, location_name, time_zone
FROM location
WHERE location_type = 'distribution_center'
ORDER BY location_id;
```

The filter selects sites by their recorded type, so variations in the site name won’t affect the timetable. The result includes the time zone for each site.

## 2. Choose a start date for a stock dashboard

**Data Analyst**

> I’m building a dashboard to compare historical stock levels at stores 17, 24 and 1000. When did each store start reporting nightly stock? I need to know how far back I can take the comparison.

```sql
SELECT location_id, location_name, stock_feed_from
FROM location
WHERE location_id IN (17, 24, 1000)
ORDER BY location_id;
```

`IN` selects the three stores together. The latest of their start dates is the earliest possible start for a three-store comparison. Individual nights can still be missing.

## 3. Check the tea towel range

**Textiles Buyer**

> Before I approve the new range sheet, I want to check it against the catalog for missing colors. Can I have the SKU and full name of every product with “tea towel” in its name?

```sql
SELECT sku, product_name
FROM product
WHERE LOWER(product_name) LIKE '%tea towel%'
ORDER BY sku;
```

`LOWER` lets the search ignore capitalization. The percent signs allow words such as a color before or after “tea towel.” A product listed under another name, such as “dish cloth,” would need a separate search.

## 4. Check exposure to a freight surcharge

**FP&A Analyst**

> I’m modeling a carrier quote with a surcharge on packs weighing 2.5 kg or more. Which packs qualify, and what do they weigh with and without the packaging? I want to see where lighter packaging might save us money.

```sql
SELECT pack_id, gross_g, net_g
FROM product_pack_weight
WHERE gross_g >= 2500
ORDER BY gross_g DESC, pack_id;
```

The quoted threshold includes exactly 2,500 grams. Start with rows where `net_g` falls below 2,500. For those packs, packaging pushes the gross weight into the higher band.

## 5. Prioritize stock checks before replenishment

**Replenishment Coordinator**

> We can get ten shelf checks done before I release the next replenishment orders. Which items closed December 31, 2025 with zero to two units on hand, and at which stores? Start with the lowest balances.

```sql
SELECT store_id, sku, on_hand_qty
FROM store_inventory_daily
WHERE trading_date = '2025-12-31'
  AND on_hand_qty BETWEEN 0 AND 2
ORDER BY on_hand_qty, store_id, sku
LIMIT 10;
```

`BETWEEN` includes both zero and two. The ten checks go to the lowest recorded store and SKU balances. A missing observation leaves the closing quantity unknown.

## 6. Check purchasing approvals at Riverside

**Internal Auditor**

> I’m checking the approval log for Riverside distribution center, site 101. Which purchase orders did we place for that site in December 2025? I’ll need the order date and supplier for each one.

```sql
SELECT order_id, ordered_on, supplier_id, destination_id
FROM purchase_order
WHERE destination_id = 101
  AND ordered_on >= '2025-12-01'
  AND ordered_on < '2026-01-01'
ORDER BY ordered_on, order_id;
```

The date range runs from December 1 up to the start of January 1. An order placed in December belongs in the review even if the supplier delivered it in January. The order ID gives the auditor a reference to check against the log.

## 7. Investigate gaps in loyalty reporting

**Data Quality Analyst**

> I want to check whether gaps in Linden Street’s December 2025 loyalty reporting cluster around one till or shift. Can I see every receipt from store 17 that’s missing a customer number, with its till and sale time?

```sql
SELECT source_id, store_id, till_no, trading_date, receipt_no, sold_at
FROM store_sale_receipt
WHERE store_id = 17
  AND trading_date >= '2025-12-01'
  AND trading_date < '2026-01-01'
  AND customer_no IS NULL
ORDER BY till_no, sold_at, source_id, trading_date, receipt_no;
```

`IS NULL` finds receipts where the till captured no customer number. The shopper may still have an account. Compare the UTC sale times with the local shift roster after converting them to store time.

## 8. Trace a return to the web order

**Returns Desk Supervisor**

> I’m checking returned quantities against what shoppers ordered online. Which returned items have both the web order number and the original line number, and how many units came back on each return line?

```sql
SELECT return_id, line_no, web_order_id, web_order_line_no, returned_qty
FROM return_line
WHERE web_order_id IS NOT NULL
  AND web_order_line_no IS NOT NULL
ORDER BY return_id, line_no;
```

Both `IS NOT NULL` checks must pass. The two web references tell the supervisor which order line to open, and `returned_qty` gives the quantity to compare with the original order.

## 9. Match delivery scans to carrier claims

**Parcel Claims Coordinator**

> I’m reviewing the January 2023 carrier claims file. Which parcels had a delivery scan that month, and when was each scan recorded? I’ll use those times to look up the proof of delivery.

```sql
SELECT parcel_id, event_no, scanned_at
FROM parcel_tracking_event
WHERE status_code = 'delivered'
  AND scanned_at >= '2023-01-01T00:00:00.000000Z'
  AND scanned_at < '2023-02-01T00:00:00.000000Z'
ORDER BY scanned_at, parcel_id, event_no;
```

The two UTC timestamps bound January. Each row is a scan marked `delivered`, so a parcel can appear more than once. A signature would provide separate evidence of receipt.

## 10. Assemble the quarter-end refund file

**Financial Accountant**

> I’m tying the fourth-quarter 2025 ledger back to the refund register. Which entries were posted against refunds that quarter, and which refund and accounting period should I check for each?

```sql
SELECT entry_id, refund_id, posting_date, posted_at, period_id
FROM ledger_entry
WHERE refund_id IS NOT NULL
  AND posting_date >= '2025-10-01'
  AND posting_date < '2026-01-01'
ORDER BY posting_date DESC, posted_at DESC, entry_id;
```

The quarter follows the ledger posting date. Each row identifies one journal entry with a refund reference. A refund may have several entries, and the customer may have received the money on a different day.
