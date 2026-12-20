# Difficulty 4 · Follow records across tables

Use inner joins to put names, places and dates alongside Alder House transactions. Timestamps use UTC. SQLite reports money in cents and PostgreSQL reports it in currency units.

Skills include matching keys, following chains of relationships and using the same table in two roles.

[← Level 3](difficulty_3.md) · [All levels](README.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 5 →](difficulty_5.md)

## 1. Prepare a product photography list

**Merchandising Manager**

> The studio needs to match each product photo to the right finish. Can you give me a list of every SKU in the variant catalog, with the style name and finish together?

```sql
SELECT v.sku, s.style_name, v.finish
FROM product_variant AS v
JOIN product_style AS s ON s.style_id = v.style_id
ORDER BY s.style_name, v.finish, v.sku;
```

The variant supplies the SKU and finish. Joining on the style ID adds the name the studio can use to group related shots. Keep the SKU with each photo so the catalog team can identify the exact variant.

## 2. Check till openings against the shift roster

**Internal Auditor**

> I’m checking opening shifts at Regional Housewares for January 2023. When did each till session at store 3000 start? I need the trading date and till number to match it to the roster.

```sql
SELECT s.trading_date, s.opened_at, l.time_zone, l.location_name,
       r.source_id, r.till_no, s.session_id
FROM register_session AS s
JOIN store_register AS r ON r.register_id = s.register_id
JOIN location AS l ON l.location_id = r.store_id
WHERE r.store_id = 3000
  AND s.trading_date >= '2023-01-01' AND s.trading_date < '2023-02-01'
ORDER BY s.trading_date, s.opened_at, s.session_id;
```

The register links a session to its store and time zone. The trading date selects the local business day. Convert the UTC opening time to the store’s time zone before comparing it with a local shift roster.

## 3. Match supplier quotes to the buying sheets

**Buyer**

> The winter buying sheets use our SKUs, but suppliers quote under their own codes. Can you put the two codes side by side with the supplier and unit cost for every quote that took effect in December 2022 or January 2023?

```sql
SELECT q.effective_from, s.supplier_name, i.supplier_item_code,
       i.sku, q.unit_cost, q.currency
FROM supplier_item_quote AS q
JOIN supplier_item AS i ON i.supplier_item_id = q.supplier_item_id
JOIN supplier AS s ON s.supplier_id = i.supplier_id
WHERE q.effective_from >= '2022-12-01' AND q.effective_from < '2023-02-01'
ORDER BY s.supplier_name, i.sku, q.effective_from, q.quote_id;
```

The supplier item links the two codes. Keep each quote’s effective date and currency alongside the cost. To check the price the buyer agreed to, follow up with the purchase order.

## 4. Rebuild the supplier payment calendar

**Treasury Analyst**

> Which days should I allow for big cash outflows in the January and February 2023 forecast? List the supplier installments due in US dollars by date, with the amount, invoice number and supplier name for each.

```sql
SELECT d.schedule_id, d.due_on, i.invoice_id, s.supplier_name,
       d.due_amount, i.currency
FROM payable_due_schedule AS d
JOIN supplier_invoice AS i ON i.invoice_id = d.invoice_id
JOIN supplier AS s ON s.supplier_id = i.supplier_id
WHERE i.currency = 'USD'
  AND d.due_on >= '2023-01-01' AND d.due_on < '2023-03-01'
ORDER BY d.due_on, d.due_amount DESC, d.schedule_id;
```

Start with the schedule because a single invoice can have several due dates. The invoice supplies the currency and supplier ID. A remittance record would establish when money actually went out.

## 5. Match dock sheets to scheduled deliveries

**Warehouse Supervisor**

> I’m matching our January 2023 dock sheets against the appointments we booked. Which purchase orders were expected at each site and door, and when?

```sql
SELECT a.booked_for, l.location_name, a.door_code, n.order_id
FROM receiving_appointment AS a
JOIN inbound_delivery_notice AS n ON n.notice_id = a.notice_id
JOIN location AS l ON l.location_id = n.destination_id
WHERE a.booked_for >= '2023-01-01T00:00:00.000000Z'
  AND a.booked_for < '2023-02-01T00:00:00.000000Z'
ORDER BY l.location_name, a.door_code, a.booked_for, a.appointment_id;
```

The delivery notice connects the booking to the order and destination. Sorting by site keeps doors with the same code at different locations separate. Check receiving records to confirm an arrival.

## 6. Check what a pick task represents

**Business Intelligence Analyst**

> Our warehouse dashboard counts pick tasks. Before I use that count to compare workloads, can you show me which January 2023 tasks called for more than one unit? Include the site and shipment line so I can trace each example.

```sql
SELECT t.task_id, l.location_name, w.wave_at,
       t.shipment_id, t.shipment_line_no, t.requested_units
FROM warehouse_pick_task AS t
JOIN warehouse_pick_wave AS w ON w.wave_id = t.wave_id
JOIN location AS l ON l.location_id = w.location_id
WHERE w.wave_at >= '2023-01-01T00:00:00.000000Z'
  AND w.wave_at < '2023-02-01T00:00:00.000000Z'
  AND t.requested_units > 1
ORDER BY l.location_name, w.wave_at, t.task_id;
```

A wave groups tasks at one site and supplies the timestamp for this review. Each result adds one task to the dashboard even though staff were asked to pick several units. Check pick confirmations for the quantities staff actually picked.

## 7. Check the delivery estimates given to customers

**Customer Service Manager**

> I want to check the delivery estimates our agents quoted against the service we booked. For parcels packed in April 2021, can you put the tracking number next to the carrier, service and promised number of days?

```sql
SELECT p.packed_at, l.tracking_no, c.carrier_name,
       s.service_name, s.promised_days
FROM shipment_package AS p
JOIN parcel_label AS l ON l.package_id = p.package_id
JOIN parcel_service AS s ON s.service_id = l.service_id
JOIN parcel_carrier AS c ON c.carrier_id = s.carrier_id
WHERE p.packed_at >= '2021-04-01T00:00:00.000000Z'
  AND p.packed_at < '2021-05-01T00:00:00.000000Z'
ORDER BY p.packed_at, l.parcel_id;
```

Only packages with a matching label appear. Follow the label to the service for the promised duration, then compare that figure with the agent’s estimate. Delivery scans would be needed to judge whether the parcel arrived on time.

## 8. Compare rewards across loyalty programs

**Loyalty Marketing Analyst**

> We’re considering a single rewards guide for both programs. Before I combine the instructions, can I see what members actually received, how many points they spent and how each reward reached them?

```sql
SELECT d.delivery_id, d.delivered_at, p.program_name, w.reward_name,
       r.points_spent, d.delivery_channel
FROM loyalty_reward_delivery AS d
JOIN loyalty_reward_redemption AS r ON r.redemption_id = d.redemption_id
JOIN loyalty_reward AS w ON w.reward_id = r.reward_id
JOIN loyalty_program AS p ON p.program_id = w.program_id
ORDER BY p.program_name, w.reward_name, d.delivered_at, d.delivery_id;
```

Each row starts with a recorded delivery. The redemption supplies the points spent, and the reward identifies the program. A benefit that nobody received could still be available in the program catalog.

## 9. Review decisions to restock returned items

**Operational Risk Manager**

> I’m reviewing how stores applied our restocking policy in 2022. For every item staff decided to put back on sale that year, which store handled the return and what condition did staff record?

```sql
SELECT c.return_id, c.line_no, l.location_name,
       c.condition_code, d.disposition_code, d.decided_at
FROM return_disposition AS d
JOIN return_condition_check AS c ON c.check_id = d.check_id
JOIN return_header AS h ON h.return_id = c.return_id
JOIN location AS l ON l.location_id = h.location_id
WHERE l.location_type = 'store'
  AND d.disposition_code = 'restock'
  AND d.decided_at >= '2022-01-01T00:00:00.000000Z'
  AND d.decided_at < '2023-01-01T00:00:00.000000Z'
ORDER BY l.location_name, d.decided_at, d.disposition_id;
```

The condition check links each decision to a particular return line. The return header locates the counter. A decision to restock still needs a matching stock movement to confirm the item went back into inventory.

## 10. Separate incoming and outgoing stock requests

**Inventory Planner**

> I need to divide store 1000’s transfer paperwork between the shipping and receiving teams. For each request involving that store, which site was supposed to send the stock and which was expecting it?

```sql
SELECT t.transfer_id, t.requested_on,
       origin.location_name AS send_from,
       destination.location_name AS send_to
FROM stock_transfer_request AS t
JOIN location AS origin ON origin.location_id = t.from_location_id
JOIN location AS destination ON destination.location_id = t.to_location_id
WHERE t.from_location_id = 1000 OR t.to_location_id = 1000
ORDER BY t.requested_on, t.transfer_id;
```

Joining the location directory twice gives the sending and receiving sites distinct roles. Each row represents a transfer request, which can cover several products. The request date alone cannot establish when stock moved.
