# Alder House data guide

The warehouse contains records from Alder House stores, its regional acquisition, the web shop, suppliers, fulfillment locations, and finance. The nominal historical window runs from 2002 through 2025. A source, location, or feed may cover a shorter interval. `source_system` describes the issuing systems and `location` gives store opening dates, time zones, and nightly feed starts. The [catalog](catalog.json) describes the tables, grain, columns, and relationships.

## Identifiers and dates

- A store receipt uses `source_id`, `store_id`, `till_no`, `trading_date`, and `receipt_no`. Receipt lines, tenders, and taxes add separate within-receipt identifiers. Local customer and item codes belong to the issuing source. Effective-dated mappings relate these codes to warehouse customers and SKUs where a match is recorded.
- A trading date is a local business date. A timestamp records an instant in UTC. Effective intervals include their start and exclude their end. A missing interval end denotes an open interval. A ledger entry's posting date and accounting period describe when finance recorded it.
- Quantities use the product's unit of measure. Monetary amounts use the owning document's currency. Store `line_amount` and `discount_amount` record merchandise amounts from the till, excluding tax. A reported discount is positive, and null represents an unobserved discount. Receipt tenders and tax components retain their own amounts and grain.

## Finding related records

- A supplier's shipment quantity update identifies a purchase order line. `update_no` orders messages from that source for the line. Goods receipts record units checked in at the destination and also identify the purchase order line. `line_status` records the procurement status, such as open or closed. An order, shipment update, and receipt can have different dates.
- Web shipment lines allocate dispatched units to web order lines. Each order line retains its own merchandise amount. Inventory movements refer to stock lots and physical locations. Store daily balances represent observed stock at close. The absence of an observation leaves the closing quantity unknown.
- A return line carries the original store or web sale-line identifiers. Refunds refer to returns. Ledger entries can reference the store receipt or refund, and journal lines record the associated debits and credits.

## Intake and collection records

- A shipment message is identified within its source. An intake arrival records when the warehouse received a copy of that message. A message can have multiple arrivals. The message sequence orders the partner's updates, and arrival timestamps describe the intake process.
- Source item imports retain the local code and the SKU recorded at the import instant, when available. Product mapping dates describe when a mapping is effective in the warehouse. A sale preserves its original local item code.
- A promotion record carries the till's original field. An empty string preserves a blank field. The literal code `NONE` is an explicit report of no promotion. A line without a promotion record has no separately retained code.
- A web reservation holds units at a store. A pickup records units collected and identifies the related stock issue. Partial collections can use multiple pickup records. A store counter can record a return against a web order line.

## Extended business records

- Merchandise categories, styles, variants, packaging, price books, and location assortments describe what a location offers. Effective dates on price book versions and product mappings describe when their records apply.
- Supplier terms, order releases and amendments, delivery notices, signed receiving, putaway, and invoice matching record different parts of supply. A delivery, lot, invoice, and order line can have different identifiers and dates.
- Regional sales reporting includes records from a file feed and a streaming feed. Load identifiers describe the delivery of each report. The issuing source, store, till, trading date, receipt, and item line describe the original transaction. Tenders and tax components retain their original receipt grain.
- Warehouse picks, packages, carrier scans, and store collections document fulfillment at their own grains. Web order line amounts describe the sale. Refund instructions, settlements, journal links, and account entries describe different steps in finance.
