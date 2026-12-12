# Difficulty 4 · Follow records across tables

Use inner joins to put names, places and dates alongside Alder House transactions. Timestamps use UTC. SQLite reports money in cents and PostgreSQL reports it in currency units.

Skills include matching keys, following chains of relationships and using the same table in two roles.

[← Level 3](difficulty_3.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 5 →](difficulty_5.md)

## 1. Product finishes

Which styles and finishes appear on the first ten SKUs in the variant list?

```sql
SELECT v.sku, s.style_name, v.finish
FROM product_variant AS v
JOIN product_style AS s ON s.style_id = v.style_id
ORDER BY v.sku
LIMIT 10;
```

The variant supplies the SKU and finish. Its style ID leads to the name shared by variants of that style.

## 2. Register opening times

Which stores and tills opened the ten most recent register sessions?

```sql
SELECT s.session_id, s.opened_at, l.location_name, r.source_id, r.till_no
FROM register_session AS s
JOIN store_register AS r ON r.register_id = s.register_id
JOIN location AS l ON l.location_id = r.store_id
ORDER BY s.opened_at DESC, s.session_id
LIMIT 10;
```

The register connects each session to its store. Keeping the source and store alongside the till number makes reused numbers easier to distinguish.

## 3. Supplier quotes

What unit costs did suppliers quote on the ten quotes with the latest effective dates?

```sql
SELECT q.effective_from, s.supplier_name, i.supplier_item_code,
       i.sku, q.unit_cost, q.currency
FROM supplier_item_quote AS q
JOIN supplier_item AS i ON i.supplier_item_id = q.supplier_item_id
JOIN supplier AS s ON s.supplier_id = i.supplier_id
ORDER BY q.effective_from DESC, q.quote_id
LIMIT 10;
```

The supplier item links the vendor's code to Alder House's SKU. Each row describes a quote, so a product can appear again at a different price.

## 4. Invoice due dates

Which supplier invoices appear on the ten largest scheduled payments in US dollars?

```sql
SELECT d.schedule_id, d.due_on, i.invoice_id, s.supplier_name,
       d.due_amount, i.currency
FROM payable_due_schedule AS d
JOIN supplier_invoice AS i ON i.invoice_id = d.invoice_id
JOIN supplier AS s ON s.supplier_id = i.supplier_id
WHERE i.currency = 'USD'
ORDER BY d.due_amount DESC, d.schedule_id
LIMIT 10;
```

The schedule gives the amount due for each installment. A supplier remittance would establish whether a payment went out.

## 5. Delivery appointments

Which receiving doors and destinations were booked for the ten earliest appointments?

```sql
SELECT a.booked_for, l.location_name, a.door_code, n.order_id
FROM receiving_appointment AS a
JOIN inbound_delivery_notice AS n ON n.notice_id = a.notice_id
JOIN location AS l ON l.location_id = n.destination_id
ORDER BY a.booked_for, a.appointment_id
LIMIT 10;
```

The appointment records the planned time and door. The delivery notice identifies the purchase order and the site expecting it.

## 6. Picking instructions

Where did warehouse staff receive the ten largest pick tasks, and which shipments did those tasks serve?

```sql
SELECT t.task_id, l.location_name, w.wave_at,
       t.shipment_id, t.shipment_line_no, t.requested_units
FROM warehouse_pick_task AS t
JOIN warehouse_pick_wave AS w ON w.wave_id = t.wave_id
JOIN location AS l ON l.location_id = w.location_id
ORDER BY t.requested_units DESC, t.task_id
LIMIT 10;
```

A wave groups tasks at one location. The task gives the requested units for a particular shipment line.

## 7. Parcel service promises

Which carrier, service and promised delivery time appear on the ten most recently packed parcels with labels?

```sql
SELECT p.packed_at, l.tracking_no, c.carrier_name,
       s.service_name, s.promised_days
FROM shipment_package AS p
JOIN parcel_label AS l ON l.package_id = p.package_id
JOIN parcel_service AS s ON s.service_id = l.service_id
JOIN parcel_carrier AS c ON c.carrier_id = s.carrier_id
ORDER BY p.packed_at DESC, l.parcel_id
LIMIT 10;
```

The label identifies the service booked for a package. The service defines the promised time in days. Actual delivery times come from separate events.

## 8. Reward deliveries

Which rewards did members receive in the ten most recent deliveries, and how many points did they spend?

```sql
SELECT d.delivered_at, p.program_name, w.reward_name,
       r.points_spent, d.delivery_channel
FROM loyalty_reward_delivery AS d
JOIN loyalty_reward_redemption AS r ON r.redemption_id = d.redemption_id
JOIN loyalty_reward AS w ON w.reward_id = r.reward_id
JOIN loyalty_program AS p ON p.program_id = w.program_id
ORDER BY d.delivered_at DESC, d.delivery_id
LIMIT 10;
```

The redemption records the points spent. Following its reward ID identifies the benefit and the program that offered it.

## 9. Decisions on returned goods

Where did staff handle the five most recent store return decisions, and what condition did they record for each item?

```sql
SELECT c.return_id, c.line_no, l.location_name,
       c.condition_code, d.disposition_code, d.decided_at
FROM return_disposition AS d
JOIN return_condition_check AS c ON c.check_id = d.check_id
JOIN return_header AS h ON h.return_id = c.return_id
JOIN location AS l ON l.location_id = h.location_id
WHERE l.location_type = 'store'
ORDER BY d.decided_at DESC, d.disposition_id
LIMIT 5;
```

The condition check identifies the item within a return. The disposition shows what staff decided to do with it, and the return header locates the counter.

## 10. Stock transfer routes

For the ten most recent transfer requests, which locations would send and receive the stock?

```sql
SELECT t.transfer_id, t.requested_on,
       origin.location_name AS send_from,
       destination.location_name AS send_to
FROM stock_transfer_request AS t
JOIN location AS origin ON origin.location_id = t.from_location_id
JOIN location AS destination ON destination.location_id = t.to_location_id
ORDER BY t.requested_on DESC, t.transfer_id
LIMIT 10;
```

Two aliases let the same location directory supply both ends of a route. Each result describes a request, which can cover several products.
