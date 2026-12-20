# Difficulty 5 · Match records and find gaps

Keep records that lack a match, distinguish local identifiers and compare individual rows with a group. Times use UTC. SQLite returns money in cents and PostgreSQL returns it in currency units.

Skills include outer joins, composite keys, correlated subqueries, `EXISTS` and `NOT EXISTS`.

[← Level 4](difficulty_4.md) · [All levels](README.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 6 →](difficulty_6.md)

## 1. Flag suppliers with no alternate dispatch site on file

**Enterprise Risk Manager**

> If a dispatch site closes, which suppliers should I call to confirm they can ship from somewhere else? Show me everyone with fewer than two sites on file, starting with those whose shipping location we don’t know.

```sql
SELECT s.supplier_id, s.supplier_name, COUNT(t.site_id) AS recorded_sites
FROM supplier AS s
LEFT JOIN supplier_site AS t ON t.supplier_id = s.supplier_id
GROUP BY s.supplier_id, s.supplier_name
HAVING COUNT(t.site_id) < 2
ORDER BY recorded_sites, s.supplier_name, s.supplier_id;
```

The left join keeps suppliers with no recorded site. `COUNT(t.site_id)` gives them a count of zero because it skips nulls. The directory can identify gaps in our records, but only a follow-up can establish a supplier’s backup capacity.

## 2. Fill gaps in the tea towel descriptions

**Merchandising Manager**

> The copywriters need fabric details for the tea towel listings. Can you send me the names and SKUs of any tea towels with no materials on file so I can ask the buyers?

```sql
SELECT p.sku, p.product_name
FROM product AS p
LEFT JOIN product_material_component AS c ON c.sku = p.sku
WHERE LOWER(p.product_name) LIKE '%tea towel%'
  AND c.sku IS NULL
ORDER BY p.product_name, p.sku;
```

The search looks for “tea towel” in the product name. A null SKU on the component side of the join means no materials were recorded. A partial list of materials would pass this check.

## 3. Check coverage before comparing stores

**Data Analyst**

> I’m rebuilding the June 2012 stock report. Before I compare stores, how many SKUs had a closing balance at each store on June 30? Include every store that had opened by then and show when its nightly feed began.

```sql
SELECT l.location_id, l.location_name, l.stock_feed_from,
       COUNT(d.sku) AS observed_skus
FROM location AS l
LEFT JOIN store_inventory_daily AS d
  ON d.store_id = l.location_id
 AND d.trading_date = '2012-06-30'
WHERE l.location_type = 'store'
  AND l.opened_on <= '2012-06-30'
GROUP BY l.location_id, l.location_name, l.stock_feed_from
ORDER BY observed_skus, l.location_id;
```

Keeping the date condition in the join preserves stores with no matching close. Zero observed SKUs means we have no balances for that day. Check the feed start date before treating a gap as a missed transmission.

## 4. Choose the date for a loyalty welcome message

**Marketing Analyst**

> Our welcome message should go out when someone joins the rewards program. I want to check whether using the account opening date would send it too early. Can I see both dates for each membership?

```sql
SELECT m.program_id, a.source_id, a.customer_no,
       a.opened_on, m.joined_on
FROM loyalty_membership AS m
JOIN customer_account AS a
  ON a.source_id = m.source_id
 AND a.customer_no = m.customer_no
ORDER BY m.program_id, m.joined_on, a.source_id, a.customer_no;
```

Two systems can issue the same customer number. Matching on both source and number puts the right account beside each enrollment. Even if the dates coincide in these records, `joined_on` directly records the event the campaign targets.

## 5. Check till prices against the store’s price list

**Store Manager**

> I’m reviewing January 2023 pricing at store 3000. Where we saved the price list reference, can you put the till price and the listed unit price side by side? I need the receipt details to follow up on any differences.

```sql
SELECT s.trading_date, s.source_id, s.store_id, s.till_no,
       s.receipt_no, s.line_no, s.sku, s.unit_price, i.list_price, b.currency
FROM store_sale_line_price AS s
JOIN price_book_item AS i
  ON i.version_id = s.version_id
 AND i.sku = s.sku
JOIN price_book_version AS v ON v.version_id = i.version_id
JOIN price_book AS b ON b.price_book_id = v.price_book_id
WHERE s.store_id = 3000
  AND s.trading_date >= '2023-01-01' AND s.trading_date < '2023-02-01'
ORDER BY s.trading_date, s.source_id, s.till_no, s.receipt_no, s.line_no;
```

The saved version selects a price list and the SKU finds the item within it. This compares prices for one unit. Whether the till used the right version for the store on that date is a separate check.

## 6. Pick cash transactions for a till review

**Regional Operations Manager**

> I have time to walk through ten holiday transactions with the store supervisors. Which cash payments on US dollar receipts involved the most change in December 2025? Give me enough detail to find each payment at the till.

```sql
SELECT t.source_id, t.store_id, t.till_no, t.trading_date, t.receipt_no,
       t.tender_no, t.settled_amount, t.change_amount, r.currency
FROM store_receipt_tender AS t
JOIN store_sale_receipt AS r
  ON r.source_id = t.source_id
 AND r.store_id = t.store_id
 AND r.till_no = t.till_no
 AND r.trading_date = t.trading_date
 AND r.receipt_no = t.receipt_no
WHERE t.trading_date >= '2025-12-01' AND t.trading_date < '2026-01-01'
  AND t.tender_type = 'cash' AND r.currency = 'USD'
ORDER BY t.change_amount DESC, t.source_id, t.store_id, t.till_no,
         t.trading_date, t.receipt_no, t.tender_no
LIMIT 10;
```

The full receipt key retrieves the currency even when stores reuse receipt numbers. The tender number distinguishes separate payments on one receipt. The ranking selects examples for review without implying the cashier made an error.

## 7. Trace large loyalty awards to receipts

**Internal Auditor**

> I’m checking whether unusually large points awards agree with the purchases behind them. Can you pull the ten largest awards that exceeded their own program’s average and include the receipt details?

```sql
WITH averages AS (
    SELECT program_id, AVG(points) AS mean_points
    FROM loyalty_points_award
    GROUP BY program_id
)
SELECT a.award_id, p.program_name, a.points, a.source_id,
       a.store_id, a.till_no, a.trading_date, a.receipt_no
FROM loyalty_points_award AS a
JOIN loyalty_program AS p ON p.program_id = a.program_id
JOIN averages AS b ON b.program_id = a.program_id
WHERE a.points > b.mean_points
ORDER BY a.points DESC, a.award_id
LIMIT 10;
```

The first step computes one average per program. Each award joins to its own program’s average once. The final ranking spans all qualifying awards, so one program could fill the entire sample. The receipt fields let the auditor check the underlying sale.

## 8. Build a supplier shortlist for Newark pickups

**Procurement Manager**

> We’re planning our US pickup routes. Which suppliers have we approved for dispatch from Newark? I’d like one entry per supplier so I can call each one to check availability.

```sql
SELECT s.supplier_id, s.supplier_name
FROM supplier AS s
WHERE EXISTS (
    SELECT 1
    FROM supplier_site AS t
    JOIN supplier_qualification AS q ON q.site_id = t.site_id
    WHERE t.supplier_id = s.supplier_id
      AND t.country_code = 'US' AND t.city = 'Newark'
      AND q.outcome = 'approved'
)
ORDER BY s.supplier_name, s.supplier_id;
```

One qualifying site is enough for `EXISTS`, so repeated approvals cannot duplicate a supplier. Confirm that the site is still approved and can handle the pickup before booking a truck.

## 9. Recover missing details for the web sales report

**E-commerce Manager**

> I need to break January 2023 orders down by the device shoppers used. Which orders have no checkout record? Send me the order IDs, times and source so the web team can try to recover the details.

```sql
WITH checkout_orders AS (
    SELECT DISTINCT web_order_id
    FROM web_checkout
)
SELECT o.web_order_id, o.placed_at, o.source_id
FROM web_order AS o
WHERE o.placed_at >= '2023-01-01T00:00:00.000000Z'
  AND o.placed_at < '2023-02-01T00:00:00.000000Z'
  AND NOT EXISTS (
      SELECT 1
      FROM checkout_orders AS c
      WHERE c.web_order_id = o.web_order_id
  )
ORDER BY o.placed_at, o.web_order_id;
```

The first step lists each order ID found at checkout once. `NOT EXISTS` returns January orders absent from that list. Keep those orders in the sales report with an unknown device. An empty result means every January order has a checkout record.

## 10. Estimate the work for a supplier invoice review

**Accounts Payable Manager**

> I’m deciding whether to check every 2022 invoice or start with one per supplier. How many suppliers billed us once that year, how many billed us twice, and so on?

```sql
SELECT bills.invoice_count, COUNT(*) AS suppliers
FROM (
    SELECT supplier_id, COUNT(*) AS invoice_count
    FROM supplier_invoice
    WHERE invoice_on >= '2022-01-01' AND invoice_on < '2023-01-01'
    GROUP BY supplier_id
) AS bills
GROUP BY bills.invoice_count
ORDER BY bills.invoice_count;
```

The inner query counts 2022 invoices per supplier. The outer query groups suppliers with the same count. Sum the supplier counts for the smaller review, or multiply each by its invoice count before adding to get the full workload.
