# Difficulty 8 · Reconstruct what was true at the time

A sale has a local trading date and a UTC timestamp. Use the date for store policies and the timestamp for events such as tier changes. Effective intervals include their start and exclude their end. SQLite returns money in cents and PostgreSQL returns money in currency units.

Skills include joining effective histories, checking coverage, detecting gaps, and rebuilding past balances.

[← Level 7](difficulty_7.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 9 →](difficulty_9.md)

## 1. Loyalty tier at checkout

How many store receipts with an account in 2022 belonged to each loyalty tier at the time of sale, and how many lacked a unique tier match?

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

The account issuer identifies the loyalty account, while the till source helps identify the receipt. Grouping on the complete receipt key keeps a receipt with overlapping tier versions from inflating the count.

## 2. Stock coverage for items sold

For 2025 sales at original-chain stores 1000 through 1003, how many lines can be traced to a unique SKU and an observed closing balance on the sale date?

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

The three coverage counts add up to the sale-line count. A uniquely mapped item can still have no inventory observation that evening. A recorded balance of zero counts as an observation.

## 3. Monthly counts around the start of a nightly feed

At store 1000, how many month-end item counts had a corresponding nightly close from October 2008 through March 2009?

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

The monthly records establish which items to check on each count date. The feed start separates dates outside the nightly history from later dates that warrant a closer look.

## 4. Receipts within a register session

For each register, how many receipt issues occurred inside the recorded session for the right till and trading date?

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

The session ID identifies the linked session. The checks then compare local trading dates separately from UTC opening and closing times. A session can cross midnight in UTC.

## 5. Price book in force at checkout

For sale lines with saved price records, how often does the referenced price book cover the correct store and trading date, and does the unit price agree with the list price?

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

The first failed check determines each label. A price difference can warrant reviewing discounts or overrides. The result covers only lines with a retained price record.

## 6. Gaps between published price book versions

Which intervals between recorded versions of the same price book have no effective version?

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

The furthest end date across all earlier versions accounts for versions that overlap or nest. An interval here marks a gap in the saved price history. The records alone cannot establish whether the store stopped selling during that time.

## 7. Supplier quotes available when an order was placed

For the ten latest purchase order lines from December 2022 through January 2023 with an eligible quote, which quotes had the most recent effective date at the time of ordering?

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
           DENSE_RANK() OVER (
               ORDER BY p.ordered_on DESC, p.order_id, l.line_no
           ) AS line_position,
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
WHERE line_position <= 10 AND recency = 1
ORDER BY line_position, quote_id;
```

An eligible quote must already be effective and approved for the same supplier, SKU, and currency. Ranking lines separately from quotes keeps all tied candidates for the ten selected lines. The order line records the price the buyer actually agreed to.

## 8. Outstanding supplier payments at past month-ends

At the end of each accounting period from October 2022 through January 2023, what USD amount remained unpaid on recorded supplier invoice schedules?

```sql
WITH balances AS (
    SELECT p.period_id, p.starts_on, d.schedule_id, d.due_amount,
           COALESCE(SUM(r.paid_amount), 0) AS paid_to_date
    FROM accounting_period AS p
    JOIN supplier_invoice AS i ON i.invoice_on < p.ends_before AND i.currency = 'USD'
    JOIN payable_due_schedule AS d ON d.invoice_id = i.invoice_id
    LEFT JOIN supplier_remittance AS r
      ON r.schedule_id = d.schedule_id AND r.paid_on < p.ends_before
    WHERE p.starts_on >= '2022-10-01' AND p.starts_on < '2023-02-01'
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

Only invoices and remittances dated before the next period enter the balance. Sum the remittances per schedule first so multiple payments cannot duplicate the amount due. An unpaid invoice may still be within its payment terms.

## 9. Periods of known customer identity and loyalty tier

For which intervals did an account have both a recorded customer mapping and a known loyalty tier, starting with the ten most recent intervals?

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
ORDER BY starts_at DESC, source_id, customer_no, customer_id, tier_name,
         ends_before NULLS LAST
LIMIT 10;
```

The shared interval starts at the later start and stops at the earlier known end. If both records are open, the intersection remains open. Versions that only touch at a boundary have no time in common.

## 10. Tier changes within a fixed group of accounts

Among accounts with a known tier at the start of 2022 UTC, how many were in each combination of starting and ending tiers one year later?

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

The opening group includes only accounts with one active tier at the first instant. Accounts stay in that group even when the second snapshot lacks a unique tier. Equal opening and closing tiers can hide changes between the two snapshots.
