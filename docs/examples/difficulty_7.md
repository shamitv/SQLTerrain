# Difficulty 7 · Rank and compare records over time

A window function lets you compare a row with other rows while keeping the detail behind each result. These examples use UTC for timestamps. SQLite returns money in cents and PostgreSQL returns money in currency units.

Skills include ranking ties, tracing events, choosing window frames, and grouping consecutive observations.

[← Level 6](difficulty_6.md) · [All levels](README.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 8 →](difficulty_8.md)

## 1. Choose items for a replenishment review

**Replenishment Manager**

> I’m reviewing reorder settings at stores 1000 through 1003. For each store, which three SKUs accounted for the most units on our 2025 purchase orders?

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

Sum the units for each destination and SKU before ranking. The SKU breaks ties for the three review slots. This ranks what buyers ordered, which can differ from what arrived or sold.

## 2. Pick busy stores for a till software trial

**Director of Retail Systems**

> I want to test the next software release in a busy store on each till system. Which stores issued the most receipts on each system in 2025? If several tied for first, I’d like to see them all.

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

Each receipt header counts once regardless of basket size. `DENSE_RANK` uses only the count, so stores with the same volume share first place. To plan a peak-load test, the team would still need the busiest hours.

## 3. Choose when to send tracking updates

**Customer Service Manager**

> I want to avoid sending duplicate delivery updates. Which parcel statuses follow one another, how often does each sequence occur and how many distinct parcels does it affect?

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

`LEAD` pairs each scan with the next one on that parcel. If the transition count exceeds the parcel count, a rule that sends an email on every occurrence could notify the same shopper twice for one parcel.

## 4. Exclude repeat buyers from a follow-up email

**Marketing Analyst**

> I’m testing a follow-up email for accounts that placed just one web order in January. Using January 2025, which accounts should I exclude because they ordered again that month? Show me when their first two orders came in.

```sql
WITH purchases AS (
    SELECT customer_source_id, customer_no, web_order_id, placed_at,
           ROW_NUMBER() OVER history AS order_no,
           LAG(placed_at) OVER history AS prior_order_at
    FROM web_order
    WHERE customer_no IS NOT NULL
      AND placed_at >= '2025-01-01T00:00:00.000000Z'
      AND placed_at < '2025-02-01T00:00:00.000000Z'
    WINDOW history AS (
        PARTITION BY customer_source_id, customer_no
        ORDER BY placed_at, web_order_id
    )
)
SELECT customer_source_id, customer_no, prior_order_at AS first_order_at,
       placed_at AS second_order_at, web_order_id AS second_order_id
FROM purchases
WHERE order_no = 2
ORDER BY placed_at, web_order_id;
```

The January filter runs before the window. `ROW_NUMBER` selects each account’s second January order and `LAG` supplies the first order time. Even an account with five orders appears only once on the exclusion list.

## 5. Choose stock drops to investigate

**Store Manager**

> My team at store 1000 can investigate ten stock drops from 2025. Which items had the biggest falls between recorded closes? I need both dates and quantities so we can pull the right movement records.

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

`LAG` finds the previous recorded close for that SKU. Compare the dates before calling a drop a one-day change. Sales, deliveries and other movements can all affect the difference, so a drop alone cannot establish stock loss.

## 6. Trace stock movements through the January close

**Stock Control Supervisor**

> I’m checking the January 2025 count sheets for store 1000 against our movement log. Can you list each lot’s movements in time order and show the running change in units after each one?

```sql
SELECT lot_id, occurred_at, movement_id, quantity_delta,
       SUM(quantity_delta) OVER (
           PARTITION BY lot_id
           ORDER BY occurred_at, movement_id
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS change_since_jan_1
FROM stock_movement
WHERE location_id = 1000
  AND occurred_at >= '2025-01-01T00:00:00.000000Z'
  AND occurred_at < '2025-02-01T00:00:00.000000Z'
ORDER BY lot_id, occurred_at, movement_id;
```

The running sum restarts for each lot and adds one signed movement at a time. Add the lot’s opening balance to the last running change to obtain its expected closing quantity. Use the same UTC cutoff for the count sheets and movement log.

## 7. Put each month’s sales credits in context

**Financial Planning Analyst**

> I want to see how much a holiday spike can affect the sales figures we use for forecasting. For each month in 2025, can you put USD credits to merchandise sales alongside the rolling three-month total ending that month?

```sql
WITH sales AS (
    SELECT e.period_id, SUM(l.credit_amount) AS amount
    FROM ledger_entry AS e
    JOIN ledger_line AS l ON l.entry_id = e.entry_id
    WHERE e.currency = 'USD' AND l.account_code = 'merchandise_sales'
    GROUP BY e.period_id
), credits AS (
    SELECT p.period_id, p.starts_on, COALESCE(s.amount, 0) AS amount
    FROM accounting_period AS p
    LEFT JOIN sales AS s ON s.period_id = p.period_id
    WHERE p.starts_on >= '2024-11-01' AND p.starts_on < '2026-01-01'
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

Sum USD sales credits once per period before joining to the accounting calendar. The left join keeps months with zero recorded credits in the window. November and December 2024 give January a full three months. The totals exclude offsetting debits.

## 8. Measure how much top accounts contribute

**Customer Insights Analyst**

> We’re considering a retention offer for the top quarter of our online accounts by spend. Within each currency, how many accounts would qualify, what’s the spending range and how much 2025 merchandise value did they contribute compared with the other three groups?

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

Quartile one contains the highest-spending identified accounts, measured before returns. `NTILE(4)` makes the groups nearly equal in size. Check for tied amounts at the boundary before using the lowest qualifying spend as an offer threshold.

## 9. Set the refund audit sample size

**Internal Audit Manager**

> We have limited time to review refunds by hand. If we start with the largest refunds, how many do we need to examine to cover at least half the value refunded in 2025? Give me a separate count for each currency.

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

The two conditions find the first refund that brings the running total to at least half. Doubling the amounts keeps the comparison exact even for an odd number of cents. The sample covers value and deliberately favors large refunds, so it cannot estimate the error rate across all refunds.

## 10. Investigate repeated zero stock balances

**Inventory Planner**

> I want to check whether deliveries to store 1000 are spaced too far apart. Which SKUs had at least two successive stock readings of zero in 2025? Show the dates and number of readings for each run, longest first.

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
HAVING COUNT(*) >= 2
ORDER BY zero_observations DESC, sku, first_zero;
```

Each nonzero close advances the counter, so zeroes between two such closes share a group. `HAVING` keeps runs of at least two recorded zeroes. A missing close leaves that date’s quantity unknown, even if the previous and following balances are both zero.
