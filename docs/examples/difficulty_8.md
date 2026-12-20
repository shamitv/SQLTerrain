# Difficulty 8 · Reconstruct what was true at the time

A sale has a local trading date and a UTC timestamp. Use the date for store policies and the timestamp for events such as tier changes. Effective intervals include their start and exclude their end. SQLite returns money in cents and PostgreSQL returns money in currency units.

Skills include joining effective histories, checking coverage, detecting gaps, and rebuilding past balances.

[← Level 7](difficulty_7.md) · [All levels](README.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 9 →](difficulty_9.md)

## 1. Rebuild the 2022 loyalty report

**Marketing Analyst**

> For the 2022 loyalty report, I want to credit each in-store purchase to the tier the member held at checkout. Of the receipts with a customer number, how many fall into each tier and how many can’t we assign with confidence?

```sql
WITH matches AS (
    SELECT r.source_id, r.store_id, r.till_no, r.trading_date, r.receipt_no,
           COUNT(t.valid_from) AS versions, MIN(t.tier_name) AS tier_name
    FROM store_sale_receipt AS r
    LEFT JOIN customer_tier_history AS t
      ON t.source_id = r.customer_source_id AND t.customer_no = r.customer_no
     AND t.valid_from <= r.sold_at
     AND (t.valid_to IS NULL OR r.sold_at < t.valid_to)
    WHERE r.trading_date >= '2022-01-01' AND r.trading_date < '2023-01-01'
      AND r.customer_no IS NOT NULL
    GROUP BY r.source_id, r.store_id, r.till_no, r.trading_date, r.receipt_no
), classified AS (
    SELECT CASE WHEN versions = 0 THEN 'Missing tier'
                WHEN versions > 1 THEN 'Overlapping tiers'
                ELSE tier_name END AS tier_at_sale
    FROM matches
)
SELECT tier_at_sale, COUNT(*) AS receipts
FROM classified
GROUP BY tier_at_sale
ORDER BY receipts DESC, tier_at_sale;
```

Use the account issuer and number to find the tier at the sale timestamp. Grouping by the full receipt key counts a purchase once even if two tiers overlap. A shopper who returned to buy again contributes another receipt.

## 2. Choose stores for a replenishment trial

**Replenishment Planner**

> I want to test a reorder rule that uses the stock left at closing on days an item sold. At each of our original stores 1000 through 1003, how many 2025 sales lines can we match to that evening’s stock count? Where we can’t, was the item unclear or was the count missing?

```sql
WITH mapped AS (
    SELECT l.source_id, l.store_id, l.till_no, l.trading_date, l.receipt_no,
           l.line_no, COUNT(m.valid_from) AS matches, MIN(m.sku) AS sku
    FROM store_sale_line AS l
    LEFT JOIN product_mapping AS m
      ON m.source_id = l.source_id AND m.local_item_code = l.local_item_code
     AND m.valid_from <= l.trading_date
     AND (m.valid_to IS NULL OR l.trading_date < m.valid_to)
    WHERE l.source_id = 'alder_pos' AND l.store_id BETWEEN 1000 AND 1003
      AND l.trading_date >= '2025-01-01' AND l.trading_date < '2026-01-01'
    GROUP BY l.source_id, l.store_id, l.till_no, l.trading_date, l.receipt_no, l.line_no
)
SELECT m.store_id, COUNT(*) AS sale_lines,
       SUM(CASE WHEN m.matches <> 1 THEN 1 ELSE 0 END) AS unresolved_lines,
       SUM(CASE WHEN m.matches = 1 AND d.sku IS NULL THEN 1 ELSE 0 END) AS no_close,
       COUNT(d.sku) AS observed_close
FROM mapped AS m
LEFT JOIN store_inventory_daily AS d
  ON m.matches = 1 AND d.store_id = m.store_id
 AND d.sku = m.sku AND d.trading_date = m.trading_date
GROUP BY m.store_id
ORDER BY m.store_id;
```

First identify the SKU for the store’s item code on the trading date. Only a single match qualifies for the stock check. A recorded zero is usable, and each sale line for that SKU on that date uses the same closing balance.

## 3. Decide which missing stock records to investigate

**Data Analyst**

> How far back should I ask store 1000 to search for missing nightly stock files? From October 2008 through March 2009, show me how many items counted at each month-end also had a nightly balance and which gaps predate the store’s first scheduled feed.

```sql
SELECT m.count_date, l.stock_feed_from, COUNT(*) AS counted_items,
       COUNT(d.trading_date) AS observed_closes,
       SUM(CASE WHEN m.count_date < l.stock_feed_from
                 AND d.trading_date IS NULL THEN 1 ELSE 0 END) AS before_feed,
       SUM(CASE WHEN m.count_date >= l.stock_feed_from
                 AND d.trading_date IS NULL THEN 1 ELSE 0 END) AS missing_after_start
FROM store_inventory_monthly AS m
JOIN location AS l ON l.location_id = m.store_id
LEFT JOIN store_inventory_daily AS d
  ON d.store_id = m.store_id AND d.sku = m.sku AND d.trading_date = m.count_date
WHERE m.store_id = 1000
  AND m.count_date >= '2008-10-01' AND m.count_date < '2009-04-01'
GROUP BY m.count_date, l.stock_feed_from
ORDER BY m.count_date;
```

Start with the items on each monthly count sheet. A missing balance from before the feed began is expected. A gap on or after the start date warrants checking the file for that night, even if other items came through.

## 4. Check the till closeout records

**Store Operations Supervisor**

> Which tills should I follow up on after closeout? For each register, count receipts issued during the correct trading day and session. Break out register or date mismatches, missing closes and receipts issued outside the recorded session.

```sql
WITH checks AS (
    SELECT s.register_id,
           CASE WHEN i.source_id <> r.source_id OR i.store_id <> r.store_id
                  OR i.till_no <> r.till_no OR i.trading_date <> s.trading_date
                    THEN 'Different register or date'
                WHEN c.closed_at IS NULL THEN 'No recorded close'
                WHEN i.issued_at < s.opened_at OR i.issued_at >= c.closed_at
                    THEN 'Outside session'
                ELSE 'Inside session' END AS timing
    FROM register_receipt_issue AS i
    JOIN register_session AS s ON s.session_id = i.session_id
    JOIN store_register AS r ON r.register_id = s.register_id
    LEFT JOIN register_session_close AS c ON c.session_id = s.session_id
)
SELECT register_id, timing, COUNT(*) AS receipts
FROM checks
GROUP BY register_id, timing
ORDER BY register_id, timing;
```

Compare the local trading day separately from the UTC issue time because a session can span midnight in UTC. The first failed check determines the reason shown. Without a close time the supervisor cannot verify the full interval.

## 5. Decide which checkout prices need a review

**Store Pricing Coordinator**

> I want to check the price book before asking store staff to explain a price difference. Where we saved the checkout price, how many lines used the right store’s price book on the right day, and how many of those matched the list price? Break it down by store and currency.

```sql
WITH prices AS (
    SELECT s.store_id, b.currency,
           CASE WHEN b.location_id <> s.store_id THEN 'Different location'
                WHEN s.trading_date < v.effective_from
                  OR s.trading_date >= v.effective_to THEN 'Outside version dates'
                WHEN i.list_price <> s.unit_price THEN 'Different price'
                ELSE 'Matches' END AS comparison
    FROM store_sale_line_price AS s
    JOIN price_book_item AS i ON i.version_id = s.version_id AND i.sku = s.sku
    JOIN price_book_version AS v ON v.version_id = i.version_id
    JOIN price_book AS b ON b.price_book_id = v.price_book_id
)
SELECT store_id, currency, comparison, COUNT(*) AS priced_lines
FROM prices
GROUP BY store_id, currency, comparison
ORDER BY store_id, currency, comparison;
```

Add `Matches` and `Different price` to count the lines that pass both store and date checks. Only the second group needs a closer look at discounts or overrides. Lines without saved prices fall outside this review.

## 6. Find dates that need archived price lists

**Merchandise Pricing Specialist**

> Our buyers need the old price lists. Can you give me the gaps between editions of each price book so I can ask stores for copies covering just those dates?

```sql
WITH coverage AS (
    SELECT price_book_id, version_id, effective_from,
           MAX(effective_to) OVER (
               PARTITION BY price_book_id
               ORDER BY effective_from, version_id
               ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
           ) AS prior_coverage_end
    FROM price_book_version
)
SELECT price_book_id, prior_coverage_end AS gap_starts_on,
       effective_from AS gap_ends_before
FROM coverage
WHERE prior_coverage_end < effective_from
ORDER BY price_book_id, gap_starts_on, gap_ends_before;
```

The running maximum end date catches overlapping editions that still cover a date after a shorter edition expires. Request copies from `gap_starts_on` through the day before `gap_ends_before`. The gap tells us only what is missing from the archive.

## 7. Check purchase costs across the new year

**Buyer**

> Did we pick up supplier price changes at the turn of the year? For December 2022 and January 2023 orders with approved quotes, I’d like each agreed unit cost beside the quote that took effect most recently by the order date. Include tied quotes so I can check which one we used.

```sql
WITH quotes AS (
    SELECT i.supplier_id, i.sku, q.currency, q.quote_id, q.effective_from,
           q.unit_cost, MIN(a.approved_on) AS approved_on
    FROM supplier_item AS i
    JOIN supplier_item_quote AS q ON q.supplier_item_id = i.supplier_item_id
    JOIN supplier_item_approval AS a ON a.quote_id = q.quote_id
    WHERE a.approval_state = 'approved'
    GROUP BY i.supplier_id, i.sku, q.currency, q.quote_id, q.effective_from, q.unit_cost
), candidates AS (
    SELECT p.order_id, l.line_no, p.ordered_on, p.currency, l.sku,
           l.unit_cost AS ordered_cost, q.quote_id, q.effective_from,
           q.unit_cost AS quoted_cost,
           RANK() OVER (
               PARTITION BY p.order_id, l.line_no ORDER BY q.effective_from DESC
           ) AS recency
    FROM purchase_order AS p
    JOIN purchase_order_line AS l ON l.order_id = p.order_id
    JOIN quotes AS q
      ON q.supplier_id = p.supplier_id AND q.sku = l.sku AND q.currency = p.currency
     AND q.effective_from <= p.ordered_on AND q.approved_on <= p.ordered_on
    WHERE p.ordered_on >= '2022-12-01' AND p.ordered_on < '2023-02-01'
)
SELECT order_id, line_no, ordered_on, sku, currency, ordered_cost,
       quote_id, effective_from, quoted_cost
FROM candidates
WHERE recency = 1
ORDER BY ordered_on DESC, order_id, line_no, quote_id;
```

Only lines with a quote approved and effective by the order date for the same supplier, SKU and currency appear. `RANK` keeps ties on effective date. A matching cost alone cannot establish which quote the buyer used.

## 8. Check the year-end cash plan

**Treasury Manager**

> I’m checking whether our year-end cash plan allowed enough for supplier payments. At each month-end from October 2022 through January 2023, how many scheduled USD installments still had a balance, and how much did we owe in total? Include installments that weren’t due yet.

```sql
WITH periods AS MATERIALIZED (
    SELECT period_id, starts_on, ends_before
    FROM accounting_period
    WHERE starts_on >= '2022-10-01' AND starts_on < '2023-02-01'
),
daily_payments AS (
    SELECT schedule_id, paid_on, SUM(paid_amount) AS paid_amount
    FROM supplier_remittance
    GROUP BY schedule_id, paid_on
),
balances AS (
    SELECT p.period_id, p.starts_on, d.schedule_id, d.due_amount,
           COALESCE(SUM(r.paid_amount), 0) AS paid_to_date
    FROM periods AS p
    JOIN supplier_invoice AS i ON i.invoice_on < p.ends_before AND i.currency = 'USD'
    JOIN payable_due_schedule AS d ON d.invoice_id = i.invoice_id
    LEFT JOIN daily_payments AS r
      ON r.schedule_id = d.schedule_id AND r.paid_on < p.ends_before
    GROUP BY p.period_id, p.starts_on, d.schedule_id, d.due_amount
)
SELECT period_id,
       SUM(CASE WHEN due_amount > paid_to_date THEN 1 ELSE 0 END) AS open_schedules,
       SUM(CASE WHEN due_amount > paid_to_date
                THEN due_amount - paid_to_date ELSE 0 END) AS unpaid_amount
FROM balances
GROUP BY period_id, starts_on
ORDER BY starts_on, period_id;
```

The first step keeps just the four month-ends under review. Each uses only invoices and payments dated before the next period. Sum payments by installment and day before comparing them with the amount due. An unpaid installment can carry into later months.

## 9. Review a possible duplicate loyalty account

**Data Governance Manager**

> Should I combine the histories under loyalty number 4817? For each issuer, show me which customer held that number, what tier they had and the dates when we can establish both.

```sql
WITH shared_intervals AS (
    SELECT m.source_id, m.customer_no, m.customer_id, t.tier_name,
           CASE WHEN m.valid_from > t.valid_from THEN m.valid_from
                ELSE t.valid_from END AS starts_at,
           CASE WHEN m.valid_to IS NULL THEN t.valid_to
                WHEN t.valid_to IS NULL THEN m.valid_to
                WHEN m.valid_to < t.valid_to THEN m.valid_to
                ELSE t.valid_to END AS ends_before
    FROM customer_account_mapping AS m
    JOIN customer_tier_history AS t
      ON t.source_id = m.source_id AND t.customer_no = m.customer_no
     AND (m.valid_to IS NULL OR t.valid_from < m.valid_to)
     AND (t.valid_to IS NULL OR m.valid_from < t.valid_to)
)
SELECT source_id, customer_no, customer_id, tier_name, starts_at, ends_before
FROM shared_intervals
WHERE customer_no = '4817'
ORDER BY source_id, starts_at, customer_id, tier_name, ends_before NULLS LAST;
```

An issuer’s customer link and tier apply together from the later start until the earlier end. A blank end means both remain open. Compare customer IDs across issuers during overlapping dates before treating two accounts as one shopper.

## 10. Plan next year’s loyalty benefits

**Financial Planning and Analysis Manager**

> I need a baseline for budgeting loyalty benefits as existing members move between tiers. For each issuer, take the accounts with one clear tier on January 1, 2022. How many went from each starting tier to each tier a year later, including any we can no longer place?

```sql
WITH snapshots AS (
    SELECT source_id, customer_no, tier_name,
           CASE WHEN valid_from <= '2022-01-01T00:00:00.000000Z'
                 AND (valid_to IS NULL OR valid_to > '2022-01-01T00:00:00.000000Z')
                THEN 1 ELSE 0 END AS at_start,
           CASE WHEN valid_from <= '2023-01-01T00:00:00.000000Z'
                 AND (valid_to IS NULL OR valid_to > '2023-01-01T00:00:00.000000Z')
                THEN 1 ELSE 0 END AS at_end
    FROM customer_tier_history
), accounts AS (
    SELECT source_id, customer_no,
           MAX(CASE WHEN at_start = 1 THEN tier_name END) AS opening_tier,
           CASE WHEN SUM(at_end) = 0 THEN 'Missing tier'
                WHEN SUM(at_end) > 1 THEN 'Overlapping tiers'
                ELSE MAX(CASE WHEN at_end = 1 THEN tier_name END)
           END AS closing_tier
    FROM snapshots
    GROUP BY source_id, customer_no
    HAVING SUM(at_start) = 1
)
SELECT source_id, opening_tier, closing_tier, COUNT(*) AS accounts
FROM accounts
GROUP BY source_id, opening_tier, closing_tier
ORDER BY source_id, opening_tier, closing_tier;
```

Both snapshots use midnight UTC on January 1. The opening group stays fixed, so a missing or overlapping tier a year later remains visible. An account in the same tier at both dates could still have changed tiers in between.
