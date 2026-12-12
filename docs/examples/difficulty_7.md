# Difficulty 7 · Rank and compare records over time

A window function lets you compare a row with other rows while keeping the detail behind each result. These examples use UTC for timestamps. SQLite returns money in cents and PostgreSQL returns money in currency units.

Skills include ranking ties, tracing events, choosing window frames, and grouping consecutive observations.

[← Level 6](difficulty_6.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 8 →](difficulty_8.md)

## 1. Most ordered products by destination

Which three SKUs did buyers order in the largest quantities for each destination from 1000 through 1003 in 2025?

```sql
WITH demand AS (
    SELECT p.destination_id, l.sku, SUM(l.ordered_qty) AS units
    FROM purchase_order AS p
    JOIN purchase_order_line AS l ON l.order_id = p.order_id
    WHERE p.ordered_on >= '2025-01-01' AND p.ordered_on < '2026-01-01'
      AND p.destination_id BETWEEN 1000 AND 1003
    GROUP BY p.destination_id, l.sku
), ranked AS (
    SELECT destination_id, sku, units,
           ROW_NUMBER() OVER (
               PARTITION BY destination_id ORDER BY units DESC, sku
           ) AS position_no
    FROM demand
)
SELECT destination_id, position_no, sku, units
FROM ranked
WHERE position_no <= 3
ORDER BY destination_id, position_no;
```

Sum the order lines for each destination and SKU before ranking. The SKU breaks ties so each destination gets at most three rows.

## 2. Busiest stores within each till system

Which stores had the highest receipt count in each source system in 2025, including all ties?

```sql
WITH counts AS (
    SELECT source_id, store_id, COUNT(*) AS receipts
    FROM store_sale_receipt
    WHERE trading_date >= '2025-01-01' AND trading_date < '2026-01-01'
    GROUP BY source_id, store_id
), ranked AS (
    SELECT source_id, store_id, receipts,
           DENSE_RANK() OVER (
               PARTITION BY source_id ORDER BY receipts DESC
           ) AS receipt_rank
    FROM counts
)
SELECT source_id, store_id, receipts
FROM ranked
WHERE receipt_rank = 1
ORDER BY source_id, store_id;
```

Each receipt header counts once regardless of basket size. Ranking on receipt count alone gives all leaders rank one, even when several stores share the lead.

## 3. Changes in parcel status

Which pairs of successive parcel statuses appear in the tracking history, and how often does each transition occur?

```sql
WITH scans AS (
    SELECT parcel_id, status_code,
           LEAD(status_code) OVER (
               PARTITION BY parcel_id ORDER BY scanned_at, event_no
           ) AS next_status
    FROM parcel_tracking_event
)
SELECT status_code, next_status, COUNT(*) AS transitions,
       COUNT(DISTINCT parcel_id) AS parcels
FROM scans
WHERE next_status IS NOT NULL
GROUP BY status_code, next_status
ORDER BY transitions DESC, status_code, next_status;
```

The final scan for each parcel has no following status. A parcel can make the same transition more than once, so the transition count can exceed the parcel count.

## 4. First repeat web purchases of the year

Which ten identified accounts placed their second web order of 2025 earliest, and when had they placed their first order that year?

```sql
WITH purchases AS (
    SELECT customer_source_id, customer_no, web_order_id, placed_at,
           ROW_NUMBER() OVER history AS order_no,
           LAG(placed_at) OVER history AS prior_order_at
    FROM web_order
    WHERE customer_no IS NOT NULL
      AND placed_at >= '2025-01-01T00:00:00.000000Z'
      AND placed_at < '2026-01-01T00:00:00.000000Z'
    WINDOW history AS (
        PARTITION BY customer_source_id, customer_no
        ORDER BY placed_at, web_order_id
    )
)
SELECT customer_source_id, customer_no, prior_order_at AS first_order_at,
       placed_at AS second_order_at, web_order_id AS second_order_id
FROM purchases
WHERE order_no = 2
ORDER BY placed_at, web_order_id
LIMIT 10;
```

Both functions use the same account and order sequence. The date filter runs before the window, so the first purchase here can belong to an established customer.

## 5. Largest falls between observed closes

At store 1000, which ten pairs of successive observations in 2025 show the largest drops in on-hand units for a SKU?

```sql
WITH closes AS (
    SELECT sku, trading_date, on_hand_qty,
           LAG(trading_date) OVER history AS prior_date,
           LAG(on_hand_qty) OVER history AS prior_qty
    FROM store_inventory_daily
    WHERE store_id = 1000
      AND trading_date >= '2025-01-01' AND trading_date < '2026-01-01'
    WINDOW history AS (PARTITION BY sku ORDER BY trading_date)
)
SELECT sku, prior_date, trading_date, prior_qty, on_hand_qty,
       prior_qty - on_hand_qty AS drop_in_units
FROM closes
WHERE prior_qty > on_hand_qty
ORDER BY drop_in_units DESC, trading_date, sku
LIMIT 10;
```

Check both dates before treating a drop as a one-day change. Sales, deliveries, and other events can all affect the difference between two closes.

## 6. Cumulative changes within a stock lot

How did the first 15 movements at location 1000 in 2025 change the running total for each lot since the start of the year?

```sql
SELECT lot_id, occurred_at, movement_id, quantity_delta,
       SUM(quantity_delta) OVER (
           PARTITION BY lot_id
           ORDER BY occurred_at, movement_id
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS change_since_january
FROM stock_movement
WHERE location_id = 1000
  AND occurred_at >= '2025-01-01T00:00:00.000000Z'
  AND occurred_at < '2026-01-01T00:00:00.000000Z'
ORDER BY occurred_at, movement_id
LIMIT 15;
```

The frame adds each signed movement in turn, with the movement ID breaking timestamp ties. An opening balance would also be needed to calculate the stock on hand.

## 7. Trailing three-period sales credits

For each accounting period starting in 2025, how much did merchandise sales credits in USD total over that period and the two preceding periods?

```sql
WITH credits AS (
    SELECT p.period_id, p.starts_on, COALESCE(SUM(l.credit_amount), 0) AS amount
    FROM accounting_period AS p
    LEFT JOIN ledger_entry AS e
      ON e.period_id = p.period_id AND e.currency = 'USD'
    LEFT JOIN ledger_line AS l
      ON l.entry_id = e.entry_id AND l.account_code = 'merchandise_sales'
    WHERE p.starts_on >= '2024-11-01' AND p.starts_on < '2026-01-01'
    GROUP BY p.period_id, p.starts_on
), rolling AS (
    SELECT period_id, starts_on, amount,
           SUM(amount) OVER (
               ORDER BY starts_on, period_id
               ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
           ) AS three_period_credits
    FROM credits
)
SELECT period_id, amount AS period_credits, three_period_credits
FROM rolling
WHERE starts_on >= '2025-01-01'
ORDER BY starts_on, period_id;
```

Starting with the accounting calendar keeps periods with zero recorded credits in the window. Including November and December 2024 gives January a complete three-period comparison.

## 8. Web spending by account quartile

How much 2025 web merchandise value came from each quarter of identified accounts ranked by order value within each currency?

```sql
WITH account_totals AS (
    SELECT o.currency, o.customer_source_id, o.customer_no,
           SUM(l.net_merchandise_amount) AS amount
    FROM web_order AS o
    JOIN web_order_line AS l ON l.web_order_id = o.web_order_id
    WHERE o.customer_no IS NOT NULL
      AND o.placed_at >= '2025-01-01T00:00:00.000000Z'
      AND o.placed_at < '2026-01-01T00:00:00.000000Z'
    GROUP BY o.currency, o.customer_source_id, o.customer_no
), quartiles AS (
    SELECT currency, amount,
           NTILE(4) OVER (
               PARTITION BY currency
               ORDER BY amount DESC, customer_source_id, customer_no
           ) AS spending_quartile
    FROM account_totals
)
SELECT currency, spending_quartile, COUNT(*) AS accounts,
       MIN(amount) AS lowest_amount, MAX(amount) AS highest_amount,
       SUM(amount) AS merchandise_value
FROM quartiles
GROUP BY currency, spending_quartile
ORDER BY currency, spending_quartile;
```

Quartile one contains the highest spenders. The groups have nearly equal account counts, so accounts with identical totals can fall on opposite sides of a boundary. The amounts precede returns.

## 9. Concentration of refunds

Starting with the largest refunds, how many payments account for at least half of the 2025 refund amount in each currency?

```sql
WITH ordered AS (
    SELECT currency, refund_id, refund_amount,
           ROW_NUMBER() OVER sequence_order AS payment_no,
           SUM(refund_amount) OVER sequence_order AS cumulative_amount,
           SUM(refund_amount) OVER (PARTITION BY currency) AS total_amount
    FROM refund
    WHERE refunded_at >= '2025-01-01T00:00:00.000000Z'
      AND refunded_at < '2026-01-01T00:00:00.000000Z'
    WINDOW sequence_order AS (
        PARTITION BY currency
        ORDER BY refund_amount DESC, refund_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )
)
SELECT currency, payment_no AS refunds_needed, cumulative_amount, total_amount
FROM ordered
WHERE 2 * cumulative_amount >= total_amount
  AND 2 * (cumulative_amount - refund_amount) < total_amount
ORDER BY currency;
```

The two conditions find the first payment that takes the running total to at least half. Doubling each cumulative amount preserves exact comparisons for odd numbers of cents.

## 10. Repeated zero balances

At store 1000, which SKUs had the longest runs of observed zero balances in 2025, showing up to ten runs?

```sql
WITH observations AS (
    SELECT sku, trading_date, on_hand_qty,
           SUM(CASE WHEN on_hand_qty = 0 THEN 0 ELSE 1 END) OVER (
               PARTITION BY sku ORDER BY trading_date
               ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
           ) AS run_id
    FROM store_inventory_daily
    WHERE store_id = 1000
      AND trading_date >= '2025-01-01' AND trading_date < '2026-01-01'
)
SELECT sku, MIN(trading_date) AS first_zero, MAX(trading_date) AS last_zero,
       COUNT(*) AS zero_observations
FROM observations
WHERE on_hand_qty = 0
GROUP BY sku, run_id
ORDER BY zero_observations DESC, sku, first_zero
LIMIT 10;
```

Each nonzero close advances the running counter, so the zeroes between two such closes share a group. A missing close leaves the shelf quantity unknown. The count measures observations and can differ from elapsed calendar days.
