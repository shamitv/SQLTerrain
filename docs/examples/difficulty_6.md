# Difficulty 6 · Build business measures in stages

Start with a business question, decide what each row should represent and use common table expressions (CTEs) to separate the steps. Timestamps use UTC. SQLite returns money in cents and PostgreSQL returns it in currency units.

Skills include conditional aggregation, combining sets of records and calculating percentages from grouped totals.

[← Level 5](difficulty_5.md) · [All levels](README.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 7 →](difficulty_7.md)

## 1. Estimate the volume for a card processing quote

**Payments Analyst**

> Our processor quotes a fee per card payment. For each till system, how many card and cash payments did we take in 2025, and what percentage of all payments were by card?

```sql
WITH payments AS (
    SELECT source_id, COUNT(*) AS total_payments,
           SUM(CASE WHEN tender_type = 'card' THEN 1 ELSE 0 END) AS card_payments,
           SUM(CASE WHEN tender_type = 'cash' THEN 1 ELSE 0 END) AS cash_payments
    FROM store_receipt_tender
    WHERE trading_date >= '2025-01-01' AND trading_date < '2026-01-01'
    GROUP BY source_id
)
SELECT source_id, total_payments, card_payments, cash_payments,
       ROUND(100.0 * card_payments / total_payments, 1) AS card_pct
FROM payments
ORDER BY source_id;
```

Each tender counts as a payment. A shopper who split a bill between cash and card contributes two payments, one of them by card. The percentage uses all tenders as its denominator, and `100.0` preserves the fractional part.

## 2. Check what a latest-tier report would leave out

**Data Governance Manager**

> I need to decide whether we can use just the latest tier on the loyalty report. For each system, how many accounts have one tier record and how many would lose part of their history?

```sql
WITH history AS (
    SELECT source_id, customer_no, COUNT(*) AS versions
    FROM customer_tier_history
    GROUP BY source_id, customer_no
)
SELECT source_id,
       SUM(CASE WHEN versions = 1 THEN 1 ELSE 0 END) AS one_record,
       SUM(CASE WHEN versions > 1 THEN 1 ELSE 0 END) AS several_records
FROM history
GROUP BY source_id
ORDER BY source_id;
```

The first grouping gives each account with tier history one row within its issuing system. An account can have several versions of the same tier, so a second record alone does not establish a promotion or downgrade.

## 3. Find room for full-price features

**Merchandising Manager**

> I’m deciding how much space to give full-price items in the next flyer. At each location, how many different products have we featured in campaigns, and how many of those got a campaign discount at least once?

```sql
WITH offers AS (
    SELECT c.location_id, i.sku,
           MAX(CASE WHEN i.unit_discount > 0 THEN 1 ELSE 0 END) AS discounted
    FROM sales_campaign AS c
    JOIN sales_campaign_item AS i ON i.campaign_id = c.campaign_id
    GROUP BY c.location_id, i.sku
)
SELECT o.location_id, l.location_name, COUNT(*) AS featured_skus,
       SUM(o.discounted) AS discounted_skus
FROM offers AS o
JOIN location AS l ON l.location_id = o.location_id
GROUP BY o.location_id, l.location_name
ORDER BY o.location_id;
```

Each SKU counts once per location. `MAX` flags it if any campaign offered a discount. Subtracting the two counts gives the number of featured products with no recorded campaign discount at that location.

## 4. Reconcile the annual movement in each account

**Financial Controller**

> I need to explain the movement between our opening and closing balances. For each account with postings in 2025, can I see total debits, total credits and the net change in each currency?

```sql
WITH postings AS (
    SELECT l.account_code, e.currency,
           SUM(l.debit_amount) AS debits, SUM(l.credit_amount) AS credits
    FROM ledger_entry AS e
    JOIN ledger_line AS l ON l.entry_id = e.entry_id
    WHERE e.posting_date >= '2025-01-01' AND e.posting_date < '2026-01-01'
    GROUP BY l.account_code, e.currency
)
SELECT p.account_code, a.account_name, p.currency,
       p.debits, p.credits, p.debits - p.credits AS net_debit
FROM postings AS p
JOIN ledger_account AS a ON a.account_code = p.account_code
ORDER BY p.currency, p.account_code;
```

The entry supplies the posting date and currency. The lines supply the amounts for each account. A negative net debit means credits exceeded debits. To calculate a closing balance, the controller also needs the opening balance.

## 5. Decide where to teach the web returns procedure

**Returns Supervisor**

> I’m updating the counter training for each returns system. How many units did staff take back from web orders, how many came from store purchases, and how many can’t we trace to a single channel?

```sql
WITH origins AS (
    SELECT h.source_id, l.returned_qty,
           CASE
               WHEN l.sale_source_id IS NOT NULL AND l.web_order_id IS NULL THEN 'store'
               WHEN l.web_order_id IS NOT NULL AND l.sale_source_id IS NULL THEN 'web'
               ELSE 'unclear'
           END AS purchase_channel
    FROM return_header AS h
    JOIN return_line AS l ON l.return_id = h.return_id
)
SELECT source_id,
       SUM(CASE WHEN purchase_channel = 'store' THEN returned_qty ELSE 0 END) AS store_units,
       SUM(CASE WHEN purchase_channel = 'web' THEN returned_qty ELSE 0 END) AS web_units,
       SUM(CASE WHEN purchase_channel = 'unclear' THEN returned_qty ELSE 0 END) AS unclear_units
FROM origins
GROUP BY source_id
ORDER BY source_id;
```

The header identifies the system staff used to accept the return. The sale references on each line identify the purchase channel. The sums count units, so one trip to the counter can contribute several units, even from different channels.

## 6. Size a trial for single-unit orders

**Fulfillment Manager**

> We’re considering a separate packing bench for single-unit web orders. How many 2025 orders would have qualified? Split the rest into orders with two or three units and orders with four or more.

```sql
WITH baskets AS (
    SELECT o.web_order_id, SUM(l.ordered_qty) AS units
    FROM web_order AS o
    JOIN web_order_line AS l ON l.web_order_id = o.web_order_id
    WHERE o.placed_at >= '2025-01-01T00:00:00.000000Z'
      AND o.placed_at < '2026-01-01T00:00:00.000000Z'
    GROUP BY o.web_order_id
)
SELECT SUM(CASE WHEN units = 1 THEN 1 ELSE 0 END) AS one_unit,
       SUM(CASE WHEN units BETWEEN 2 AND 3 THEN 1 ELSE 0 END) AS two_to_three,
       SUM(CASE WHEN units >= 4 THEN 1 ELSE 0 END) AS four_or_more
FROM baskets;
```

Summing the quantities first puts an order for three identical towels in the middle group even if it has a single line. The single-unit count gives a starting estimate for the trial. Check for store pickups before allocating space at the warehouse.

## 7. Set control totals for a sales dashboard

**Business Intelligence Analyst**

> I want to catch missing or duplicated sales when I combine our store and web reports. What 2025 transaction count should I expect from each source, keeping store receipts and web orders separate?

```sql
WITH transactions AS (
    SELECT 'store' AS channel, source_id
    FROM store_sale_receipt
    WHERE trading_date >= '2025-01-01' AND trading_date < '2026-01-01'
    UNION ALL
    SELECT 'web' AS channel, source_id
    FROM web_order
    WHERE placed_at >= '2025-01-01T00:00:00.000000Z'
      AND placed_at < '2026-01-01T00:00:00.000000Z'
)
SELECT channel, source_id, COUNT(*) AS transaction_count
FROM transactions
GROUP BY channel, source_id
ORDER BY channel, source_id;
```

Store receipts use the local trading date and web orders use the UTC placement time. `UNION ALL` keeps one row per transaction. Compare each source separately because an overcount in one can hide a shortfall in another.

## 8. Build a tea towel list for supplier reviews

**Textiles Buyer**

> For my supplier meetings, I want to start with tea towels that both our buyers and our online customers ordered in the last quarter of 2025. Can you give me their names and SKUs?

```sql
WITH shared_skus AS (
    SELECT l.sku
    FROM purchase_order AS o
    JOIN purchase_order_line AS l ON l.order_id = o.order_id
    WHERE o.ordered_on >= '2025-10-01' AND o.ordered_on < '2026-01-01'
    INTERSECT
    SELECT l.sku
    FROM web_order AS o
    JOIN web_order_line AS l ON l.web_order_id = o.web_order_id
    WHERE o.placed_at >= '2025-10-01T00:00:00.000000Z'
      AND o.placed_at < '2026-01-01T00:00:00.000000Z'
)
SELECT p.sku, p.product_name
FROM shared_skus AS s
JOIN product AS p ON p.sku = s.sku
WHERE LOWER(p.product_name) LIKE '%tea towel%'
ORDER BY p.product_name, p.sku;
```

`INTERSECT` keeps each shared SKU once. The name search narrows the list to products labeled as tea towels. The two orders can refer to different batches of the same product.

## 9. Separate older ranges for the catalog archive

**Catalog Manager**

> I’m sorting product photos from before the 2019 collection launch. Which SKUs can I flag for archiving because they appeared in earlier collections and never came back in 2019 or later?

```sql
WITH launches AS (
    SELECT i.sku, c.launch_on
    FROM product_collection AS c
    JOIN product_collection_item AS i ON i.collection_id = c.collection_id
)
SELECT sku FROM launches WHERE launch_on < '2019-01-01'
EXCEPT
SELECT sku FROM launches WHERE launch_on >= '2019-01-01'
ORDER BY sku;
```

`EXCEPT` removes every SKU used in a later collection. Check current listings before retiring any images. A collection launch date alone cannot establish when a product left the shelves.

## 10. Identify suppliers for contingency planning

**Enterprise Risk Manager**

> We need backup plans for the suppliers we order from most often. Which ten received the most purchase orders in 2025, and what share of all our orders went to each?

```sql
WITH supplier_counts AS (
    SELECT supplier_id, COUNT(*) AS orders_received
    FROM purchase_order
    WHERE ordered_on >= '2025-01-01' AND ordered_on < '2026-01-01'
    GROUP BY supplier_id
), totals AS (
    SELECT SUM(orders_received) AS all_orders
    FROM supplier_counts
)
SELECT s.supplier_id, s.supplier_name, c.orders_received,
       ROUND(100.0 * c.orders_received / t.all_orders, 2) AS order_pct
FROM supplier_counts AS c
JOIN supplier AS s ON s.supplier_id = c.supplier_id
CROSS JOIN totals AS t
ORDER BY c.orders_received DESC, s.supplier_id
LIMIT 10;
```

The cross join gives each supplier the same total, including orders sent to suppliers outside the top ten. A supplier handling many small orders may rank highly here. Assessing financial exposure would also require order values and currencies.
