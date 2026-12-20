# Alder House database types

The [data guide](analyst/README.md) describes the records, and the [catalog](analyst/catalog.json) lists the logical types, decimal scale, and keys. These storage rules apply across both warehouse profiles.

| Logical type | SQLite | PostgreSQL |
| --- | --- | --- |
| Text | `TEXT COLLATE BINARY` | `TEXT COLLATE "C"` in a UTF-8 database |
| Integer | Signed 64-bit `INTEGER` | Signed 64-bit `BIGINT` |
| Boolean | `INTEGER`, with 0 for false and 1 for true | `BOOLEAN` |
| Decimal through precision 18 | `INTEGER` in units of the declared scale | Exact `NUMERIC(precision, scale)` |
| Decimal with precision 19–38 | `TEXT` in the canonical fixed-scale form | Exact `NUMERIC(precision, scale)` |
| Local calendar date | `TEXT` in `YYYY-MM-DD` form | `DATE` |
| UTC instant | `TEXT` in `YYYY-MM-DDTHH:MM:SS.ffffffZ` form | `TIMESTAMP(6) WITH TIME ZONE` |

Null retains its usual SQL meaning. An empty string and a zero are stored values. The key columns keep their source values. Both engines have the primary, unique, and foreign keys declared in the catalog. SQLite requires `PRAGMA foreign_keys = ON` per connection to enforce references on writes.

All decimal fields in catalog 2.0.0 use scale 2. In SQLite, use integer cents for calculations and comparisons. For example, compare a $12.34 amount to `1234`. To display dollars, format the signed integer with the decimal point two places from the right. A numeric division by `100.0` is suitable for approximate display. Keep exact calculations in cents or use an exact decimal library for aggregates that could exceed the signed 64-bit range. For wider logical decimals stored as text, parse them with an exact decimal library before doing arithmetic or sorting by numeric value.

PostgreSQL monetary columns already use their declared units. For timestamp displays and date extraction from instants, use `SET TIME ZONE 'UTC'` for UTC or an explicit business time zone for the location. The recorded local trading date is available on the relevant business records.

## Secondary indexes

Both engines include the following nonunique indexes in addition to the catalog keys. The columns appear in index order. Repeated values are allowed.

| Table | Columns |
| --- | --- |
| `outbound_shipment_line` | `web_order_id`, `order_line_no` |
| `goods_receipt_line` | `order_id`, `order_line_no` |
| `web_order` | `placed_at`, `web_order_id` |
| `store_sale_line` | `trading_date` |
| `store_sale_receipt` | `trading_date` |
| `store_inventory_daily` | `store_id`, `trading_date` |
