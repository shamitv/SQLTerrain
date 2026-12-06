# Explore the Alder House warehouse

The archive contains a snapshot of Alder House's retail records through 2025. Open or restore the database, then use the [data guide](analyst/README.md), [logical catalog](analyst/catalog.json), and [database types](database-types.md) to interpret records and joins.

## Open the database

If your archive contains `warehouse.sqlite`, open it with SQLite 3.37 or later.

```sh
sqlite3 -readonly warehouse.sqlite
```

Use `.tables` to list relations or `.schema store_sale_line` to see keys and column types. In Python, you can also open the file with `sqlite3.connect("file:warehouse.sqlite?mode=ro", uri=True)`.

If your archive contains `warehouse.sql`, use a UTF-8 PostgreSQL database and a current patched PostgreSQL 16 client or later. Set your usual libpq connection settings and run the commands below. Use a database name that is available on your server.

```sh
createdb --encoding=UTF8 --template=template0 alder_house
psql -X --set=ON_ERROR_STOP=1 --single-transaction --dbname=alder_house --file=warehouse.sql
psql -X --dbname=alder_house
```

In PostgreSQL, run `SET search_path = warehouse, pg_catalog;` and `SET TIME ZONE 'UTC';`. Use `\dt warehouse.*` to list business tables and `\d warehouse.store_sale_line` to inspect the sale-line key.

## Find the records you need

Start with `source_system` to see issuing systems and their recorded dates. The catalog lists each table's grain and nominal coverage. Stores, suppliers, web orders, and accounting records can have different date ranges. Use `location` for a store's time zone and operating dates.

```sql
SELECT source_id, source_name, active_from, active_through
FROM source_system
ORDER BY source_id;
```

A trading date is a business calendar date. A timestamp is a UTC instant. Source identifiers qualify local keys, including receipt and account numbers. Money follows the document currency. In this release, SQLite stores monetary amounts as integer cents and PostgreSQL stores them as exact decimal currency amounts. The data guide describes how receipts, settlements, shipments, and ledger entries relate.
