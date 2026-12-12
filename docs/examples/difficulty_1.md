# Difficulty 1 · Explore one table at a time

Open the Alder House 1.2.0 warehouse in SQLite or PostgreSQL using the guide below. Run each query on its own to explore the names, codes and dates in a single table. Timestamps use UTC.

Skills include choosing columns, naming results with `AS`, sorting with `ORDER BY`, limiting rows and finding distinct values.

[Open the warehouse](../../contract/v1.2/analyst-quick-start.md) · [Database types](../../contract/v1.2/database-types.md) · [Level 2 →](difficulty_2.md)

## 1. Identify the source systems

Which systems provide records to Alder House, and what code identifies each one?

```sql
SELECT source_id, source_name
FROM source_system
ORDER BY source_id;
```

The first column gives the code you will see on business records. The second gives the full name of the system.

## 2. Browse merchandise categories

Which merchandise categories appear in the catalog, in alphabetical order?

```sql
SELECT category_name, category_id
FROM merchandise_category
ORDER BY category_name, category_id;
```

SQL sorts by name first. If two categories share a name, their IDs decide which appears first.

## 3. Look up loyalty programs

Which system runs each loyalty program?

```sql
SELECT program_name, program_id, source_id AS issuing_system
FROM loyalty_program
ORDER BY program_id;
```

The alias `issuing_system` gives the source column a more specific heading in this result.

## 4. Read the chart of accounts

Which ledger accounts belong to each account class?

```sql
SELECT account_class, account_code, account_name
FROM ledger_account
ORDER BY account_class, account_code;
```

Sorting by class puts related accounts next to each other. Each account keeps its own row and posting code.

## 5. Review collection launches

When did Alder House launch each product collection, starting with the most recent?

```sql
SELECT collection_name, launch_on
FROM product_collection
ORDER BY launch_on DESC, collection_id;
```

`DESC` puts the newest launch first. The collection ID breaks ties even though the result displays only the name and date.

## 6. Start a supplier directory

Which ten suppliers come first when the directory is sorted by name?

```sql
SELECT supplier_name, supplier_id
FROM supplier
ORDER BY supplier_name, supplier_id
LIMIT 10;
```

The database sorts the directory before applying `LIMIT`. The result fits on one screen even when the directory grows.

## 7. Find the newest locations

Which five Alder House locations opened most recently, and what kind of site is each one?

```sql
SELECT location_id, location_name, location_type, opened_on
FROM location
ORDER BY opened_on DESC, location_id
LIMIT 5;
```

All location types qualify. The opening date determines recency, and the lowest location ID comes first for openings on the same day.

## 8. Check recent dispatches

Which locations sent the ten most recent outbound shipments?

```sql
SELECT shipped_at, shipment_id, ship_from_location_id AS origin
FROM outbound_shipment
ORDER BY shipped_at DESC, shipment_id
LIMIT 10;
```

Each row represents a dispatch. A single origin can appear several times if it sent several shipments.

## 9. List payment methods

Which payment methods appear on store receipts?

```sql
SELECT DISTINCT tender_type
FROM store_receipt_tender
ORDER BY tender_type;
```

`DISTINCT` shows each recorded tender type once, regardless of how many customers used it.

## 10. Map supplier cities

Which cities and countries have supplier dispatch sites?

```sql
SELECT DISTINCT country_code, city
FROM supplier_site
ORDER BY country_code, city;
```

Here `DISTINCT` applies to the pair of columns. Sites in the same city and country share one row, while cities with the same name in different countries stay separate.
