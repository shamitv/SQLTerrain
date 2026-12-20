"""Physical SQL representations for the portable warehouse catalog."""

from datetime import timezone
from graphlib import CycleError, TopologicalSorter

from tools.warehouse_contract import ContractError


def quote(identifier):
    return '"' + identifier.replace('"', '""') + '"'


def column_list(names):
    return ", ".join(map(quote, names))


def qualified(name, schema=None):
    return f"{quote(schema)}.{quote(name)}" if schema else quote(name)


def index_definitions(catalog_version):
    """Fixed physical indexes for both profiles and variants of the 2.0 snapshot."""
    if catalog_version != "2.0.0":
        return {}
    indexes = (
        ("outbound_shipment_line", ("web_order_id", "order_line_no")),
        ("goods_receipt_line", ("order_id", "order_line_no")),
        ("web_order", ("placed_at", "web_order_id")),
        ("store_sale_line", ("trading_date",)),
        ("store_sale_receipt", ("trading_date",)),
        ("store_inventory_daily", ("store_id", "trading_date")),
    )
    return {f"idx_{table}_{'_'.join(columns)}": (table, columns) for table, columns in indexes}


def index_ddl(name, table, columns, engine, *, schema_sql=None):
    """Render an approved definition in the form stored by each engine."""
    if engine == "sqlite":
        return f"CREATE INDEX {quote(name)} ON {quote(table)} ({column_list(columns)})"
    if engine != "postgresql" or not schema_sql:
        raise ContractError("expected SQLite or PostgreSQL with a schema for index DDL")
    # pg_dump and pg_get_indexdef omit quotes on the fixed names above.
    # The caller supplies the separately quoted PostgreSQL schema identifier.
    return f"CREATE INDEX {name} ON {schema_sql}.{table} USING btree ({', '.join(columns)})"


def load_order(tables):
    dependencies = {
        name: sorted({fk["table"] for fk in table["foreign_keys"]})
        for name, table in sorted(tables.items())
    }
    try:
        return tuple(TopologicalSorter(dependencies).static_order())
    except CycleError as error:
        raise ContractError("catalog has a foreign-key cycle") from error


def scaled(column):
    return column["type"] == "decimal" and column["precision"] <= 18


def physical_type(column, engine):
    kind = column["type"]
    if engine == "sqlite":
        return "INTEGER" if kind in ("integer", "boolean") or scaled(column) else "TEXT"
    if kind == "decimal":
        return f'NUMERIC({column["precision"]},{column["scale"]})'
    return {
        "integer": "BIGINT", "boolean": "BOOLEAN", "date": "DATE",
        "text": "TEXT", "timestamp": "TIMESTAMP(6) WITH TIME ZONE",
    }[kind]


def table_ddl(table, engine, schema=None):
    definitions = []
    for column in table["columns"]:
        name = quote(column["name"])
        kind = physical_type(column, engine)
        collation = (' COLLATE "C"' if engine == "postgresql" else " COLLATE BINARY") if kind == "TEXT" else ""
        required = "" if column["nullable"] else " NOT NULL"
        check = ""
        if engine == "sqlite" and column["type"] == "boolean":
            check = f" CHECK ({name} IN (0, 1))"
        if engine == "sqlite" and scaled(column):
            limit = 10 ** column["precision"] - 1
            check = f" CHECK ({name} BETWEEN {-limit} AND {limit})"
        definitions.append(f"{name} {kind}{collation}{required}{check}")
    definitions.append(f'PRIMARY KEY ({column_list(table["primary_key"])})')
    definitions.extend(f"UNIQUE ({column_list(key)})" for key in table["unique_keys"])
    for fk in table["foreign_keys"]:
        target = qualified(fk["table"], schema)
        definitions.append(f'FOREIGN KEY ({column_list(fk["columns"])}) '
                           f'REFERENCES {target} ({column_list(fk["references"])})')
    modifiers = " STRICT, WITHOUT ROWID" if engine == "sqlite" else ""
    return f'CREATE TABLE {qualified(table["name"], schema)} (' + ", ".join(definitions) + ")" + modifiers


def sqlite_value(column, value):
    if value is not None and scaled(column):
        return int(value.replace(".", ""))
    return value


def _decimal_text(value, scale):
    if not scale:
        return str(value)
    whole, fraction = divmod(abs(value), 10 ** scale)
    sign = "-" if value < 0 else ""
    return f"{sign}{whole}.{fraction:0{scale}d}"


def logical_value(column, value, engine):
    if value is None:
        return None
    kind = column["type"]
    if engine == "sqlite":
        if kind == "boolean":
            if value not in (0, 1):
                raise ContractError(f"invalid physical boolean {value!r}")
            return bool(value)
        if scaled(column):
            return _decimal_text(value, column["scale"])
        return value
    if kind == "decimal":
        return format(value, "f")
    if kind == "date":
        return value.isoformat()
    if kind == "timestamp":
        return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    return value
