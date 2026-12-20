# Difficulty 1 · Explore one table at a time

At Alder House, a buyer may know a supplier by name while the ordering system expects a number. These requests use a single table to look up codes, prepare lists and choose records to review. Open the Alder House 1.2.0 warehouse in SQLite or PostgreSQL using the guide below. Timestamps use UTC.

Skills include choosing columns, naming results with `AS`, sorting with `ORDER BY`, limiting rows and finding distinct values.

[All levels](README.md) · [Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 2 →](difficulty_2.md)

## 1. Label the systems behind a report

**Data Governance Manager**

> I’m adding a key to our reports so readers can trace a figure back to the system that supplied it. What does each system code, like `regional_pos`, stand for?

```sql
SELECT source_id, source_name
FROM source_system
ORDER BY source_id;
```

Each row pairs a code from the business records with its system name. `ORDER BY` sorts the key by the code readers will see in a report.

## 2. Set up the range review

**Merchandise Planner**

> I’m setting up a worksheet for buyers to submit their range plans. Which categories should I put in the dropdown, and what code should the sheet save for each choice?

```sql
SELECT category_name, category_id
FROM merchandise_category
ORDER BY category_name, category_id;
```

The dropdown can display the category names alphabetically. If two categories share a name, their IDs break the tie and keep the submissions distinct.

## 3. Route a call about missing points

**Customer Service Supervisor**

> When a shopper calls about missing points, my team starts with the program name on the card. Which system should we check for each program, and what program code should go on the case?

```sql
SELECT program_name, program_id, source_id AS issuing_system
FROM loyalty_program
ORDER BY program_id;
```

The program name connects the card to its program ID. The alias `issuing_system` labels the source code that tells the agent where to look.

## 4. Map accounts to the month-end report

**Financial Controller**

> Before I sign off on the month-end template, I want to check that every account appears under the right heading. Can I see the account codes and names grouped by account class?

```sql
SELECT account_class, account_code, account_name
FROM ledger_account
ORDER BY account_class, account_code;
```

Sorting by class puts related accounts next to each other. Each account keeps its own row and posting code for comparison with the template.

## 5. Choose a launch window for each collection

**Marketing Analyst**

> I want to compare each collection’s first four weeks of sales. Can you give me the launch dates, starting with the newest collection?

```sql
SELECT collection_name, launch_on
FROM product_collection
ORDER BY launch_on DESC, collection_id;
```

`DESC` puts the newest launch first. Each date anchors a four-week window in the sales analysis. The collection ID breaks ties between launches on the same day.

## 6. Match supplier names to ordering codes

**Purchasing Assistant**

> I get quotes under the supplier’s name and need the supplier number to raise an order. Can you give me an alphabetical list of names and numbers to keep at my desk?

```sql
SELECT supplier_name, supplier_id
FROM supplier
ORDER BY supplier_name, supplier_id;
```

The directory includes every supplier. If a name appears twice, the supplier IDs show which entries need a second check before the order goes out.

## 7. Select sites for an opening audit

**Internal Auditor**

> I have time to review five opening files this round. Which sites opened most recently, and what type of site is each so I can bring the right checklist?

```sql
SELECT location_id, location_name, location_type, opened_on
FROM location
ORDER BY opened_on DESC, location_id
LIMIT 5;
```

`ORDER BY` ranks all sites by opening date before `LIMIT` selects five. The lowest location ID comes first for openings on the same day, so the auditor can reproduce the selection.

## 8. Trace dispatches back to the shipping desk

**Dispatch Supervisor**

> I’m checking the last ten dispatches in our year-end records against the carrier handover sheets. Which site should I call for each shipment, and what dispatch time should I ask them to look up?

```sql
SELECT shipped_at, shipment_id, ship_from_location_id AS origin
FROM outbound_shipment
ORDER BY shipped_at DESC, shipment_id
LIMIT 10;
```

The `origin` column gives the shipping site for each shipment ID. Several rows can lead to the same desk because the sample covers ten dispatches.

## 9. Check the payment reconciliation workbook

**Treasury Analyst**

> I’m checking whether our reconciliation workbook has a section for every way shoppers have paid in stores. Which payment methods actually appear on the receipts?

```sql
SELECT DISTINCT tender_type
FROM store_receipt_tender
ORDER BY tender_type;
```

`DISTINCT` gives the analyst one entry per recorded payment method to check off against the workbook. Even a method used only once appears in the list.

## 10. Request freight quotes by origin

**Inbound Freight Coordinator**

> I need pickup rates from carriers for every city our suppliers ship from. Can you list each city with its country so I only ask for each origin once?

```sql
SELECT DISTINCT country_code, city
FROM supplier_site
ORDER BY country_code, city;
```

Here `DISTINCT` applies to the pair of columns. Sites in the same city and country share one row, while cities with the same name in different countries stay separate.
