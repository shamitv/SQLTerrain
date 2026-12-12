# Difficulty 5 · Match records and find gaps

Keep records that lack a match, distinguish local identifiers and compare individual rows with a group. Times use UTC. SQLite returns money in cents and PostgreSQL returns it in currency units.

Skills include outer joins, composite keys, correlated subqueries, `EXISTS` and `NOT EXISTS`.

[← Level 4](difficulty_4.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 6 →](difficulty_6.md)

## 1. Supplier site counts

Which ten suppliers have the fewest sites on file, including suppliers with no recorded sites?

```sql
SELECT s.supplier_id, s.supplier_name, COUNT(t.site_id) AS recorded_sites
FROM supplier AS s
LEFT JOIN supplier_site AS t ON t.supplier_id = s.supplier_id
GROUP BY s.supplier_id, s.supplier_name
ORDER BY recorded_sites, s.supplier_id
LIMIT 10;
```

The left join keeps every supplier. Counting the site ID gives zero for an unmatched supplier because the ID is null in that row.

## 2. Missing material details

Which products have no recorded material components, starting with the first ten by name?

```sql
SELECT p.sku, p.product_name
FROM product AS p
LEFT JOIN product_material_component AS c ON c.sku = p.sku
WHERE c.sku IS NULL
ORDER BY p.product_name, p.sku
LIMIT 10;
```

A matched component always carries a SKU. Testing for a null SKU on the component side isolates gaps in the product documentation.

## 3. Stock coverage on a single day

Of the stores that had opened by June 30, 2012, which ten have the fewest SKU observations at that day's close?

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
ORDER BY observed_skus, l.location_id
LIMIT 10;
```

The date condition belongs in the join so stores without a closing record remain visible. A count of zero describes missing observations. The feed start date helps explain coverage.

## 4. Account and membership dates

When did the ten newest loyalty memberships begin, and when did their source systems open the associated accounts?

```sql
SELECT m.program_id, a.source_id, a.customer_no,
       a.opened_on, m.joined_on
FROM loyalty_membership AS m
JOIN customer_account AS a
  ON a.source_id = m.source_id
 AND a.customer_no = m.customer_no
ORDER BY m.joined_on DESC, m.program_id, a.source_id, a.customer_no
LIMIT 10;
```

The source and local customer number together identify the account. An account opening and a program enrollment are separate events.

## 5. Prices from the same book version

For the ten most recent sale lines with recorded price references, what unit price did the till use and what did the price book list?

```sql
SELECT s.trading_date, s.source_id, s.store_id, s.till_no,
       s.receipt_no, s.line_no, s.sku, s.unit_price, i.list_price, b.currency
FROM store_sale_line_price AS s
JOIN price_book_item AS i
  ON i.version_id = s.version_id
 AND i.sku = s.sku
JOIN price_book_version AS v ON v.version_id = i.version_id
JOIN price_book AS b ON b.price_book_id = v.price_book_id
ORDER BY s.trading_date DESC, s.source_id, s.store_id,
         s.till_no, s.receipt_no, s.line_no
LIMIT 10;
```

The recorded version selects the relevant price list. Adding the SKU selects the product within it. Both prices describe one unit.

## 6. Cash payments and change

Which ten cash payments on US dollar receipts required the most change in December 2025?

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

The five receipt fields identify the header that supplies the currency. The tender number distinguishes individual payments on the same receipt.

## 7. Above-average points awards

What are the ten largest points awards that exceeded their own program's average?

```sql
SELECT a.award_id, p.program_name, a.trading_date, a.points
FROM loyalty_points_award AS a
JOIN loyalty_program AS p ON p.program_id = a.program_id
WHERE a.points > (
    SELECT AVG(b.points)
    FROM loyalty_points_award AS b
    WHERE b.program_id = a.program_id
)
ORDER BY a.points DESC, a.award_id
LIMIT 10;
```

The subquery uses the outer award's program ID to select its comparison group. Each program gets its own threshold.

## 8. Suppliers with approved sites

Which suppliers have an approved site in Newark, starting with the first ten by name?

```sql
SELECT s.supplier_id, s.supplier_name
FROM supplier AS s
WHERE EXISTS (
    SELECT 1
    FROM supplier_site AS t
    JOIN supplier_qualification AS q ON q.site_id = t.site_id
    WHERE t.supplier_id = s.supplier_id
      AND t.city = 'Newark' AND q.outcome = 'approved'
)
ORDER BY s.supplier_name, s.supplier_id
LIMIT 10;
```

One qualifying site is enough for `EXISTS`. A supplier with several approved sites in the city still appears once.

## 9. Orders without checkout details

What were the first ten web orders in January 2023 without a linked checkout record?

```sql
SELECT o.web_order_id, o.placed_at, o.source_id
FROM web_order AS o
WHERE o.placed_at >= '2023-01-01T00:00:00.000000Z'
  AND o.placed_at < '2023-02-01T00:00:00.000000Z'
  AND NOT EXISTS (
      SELECT 1
      FROM web_checkout AS c
      WHERE c.web_order_id = o.web_order_id
  )
ORDER BY o.placed_at, o.web_order_id
LIMIT 10;
```

The order itself establishes that a purchase was placed. Without a matching checkout record, its checkout device remains unknown.

## 10. Invoice frequency

How many suppliers share each observed invoice count?

```sql
SELECT bills.invoice_count, COUNT(*) AS suppliers
FROM (
    SELECT supplier_id, COUNT(*) AS invoice_count
    FROM supplier_invoice
    GROUP BY supplier_id
) AS bills
GROUP BY bills.invoice_count
ORDER BY bills.invoice_count;
```

The inner query gives one row per supplier with invoices. The outer query counts suppliers at each observed invoice count.
