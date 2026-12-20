"""Inventory live analyst-facing database metadata and verify the catalog boundary."""

from tools.warehouse_contract import _require
from tools.warehouse_sql import index_ddl, index_definitions, physical_type, table_ddl


def _sqlite_indexes(metadata, definitions):
    # WITHOUT ROWID primary keys have no separate sqlite_schema entry.
    # UNIQUE constraints have an entry with NULL SQL. Check both the SQL
    # and the actual key columns for each explicit index.
    expected = set()
    pending = set(definitions)
    for table, inventory in metadata["tables"].items():
        for name, unique, origin, partial, fields in inventory["indexes"]:
            if origin == "c":
                columns = tuple(field[2] for field in fields if field[5])
                _require(not unique and not partial and name in pending
                         and definitions[name] == (table, columns)
                         and all(not field[3] and field[4] == "BINARY" for field in fields if field[5]),
                         f"{table}: unexpected index {name}")
                pending.remove(name)
                expected.add((name, table, index_ddl(name, table, columns, "sqlite")))
            else:
                _require(unique and not partial and origin in ("pk", "u"), f"{table}: unexpected index {name}")
                if origin == "u":
                    expected.add((name, table, None))
    _require(not pending, f"SQLite missing indexes: {sorted(pending)}")
    observed = [(name, table, ddl) for kind, name, table, ddl in metadata["objects"] if kind == "index"]
    _require(len(observed) == len(expected) and set(observed) == expected,
             "SQLite index definitions differ from the catalog")


def validate_index_inventory(metadata, engine, catalog_version, schema="warehouse"):
    """Check both live inventories and their JSON round trips against the versioned index list."""
    definitions = index_definitions(catalog_version)
    if engine == "sqlite":
        _sqlite_indexes(metadata, definitions)
        return

    _require(engine == "postgresql", f"unexpected index inventory engine {engine!r}")
    constraints = {row[14] for row in metadata["constraints"] if row[2] in ("p", "u")}
    expected = {name: index_ddl(name, table, columns, engine, schema_sql=schema)
                for name, (table, columns) in definitions.items()}
    seen = set()
    for name, kind, comment, ddl in metadata["objects"]:
        if kind != "i":
            continue
        _require(name not in seen and comment is None and ddl
                 and (name in constraints or ddl == expected.get(name)),
                 f"PostgreSQL unexpected index {name}")
        seen.add(name)
    _require(constraints.isdisjoint(expected) and seen == constraints | expected.keys(),
             "PostgreSQL index inventory differs from the catalog")


def sqlite_metadata(connection, tables, catalog_version=None):
    objects = connection.execute("""
        SELECT type, name, tbl_name, sql FROM sqlite_schema
        ORDER BY type, name COLLATE BINARY
        """).fetchall()
    definitions = {name: ddl for kind, name, _, ddl in objects if kind == "table"}
    expected = {name: table_ddl(table, "sqlite") for name, table in tables.items()}
    _require(definitions == expected, "SQLite live table definitions differ from the catalog")
    inventory = {}
    for name, table in sorted(tables.items()):
        columns = connection.execute("SELECT * FROM pragma_table_xinfo(?)", (name,)).fetchall()
        references = connection.execute("SELECT * FROM pragma_foreign_key_list(?)", (name,)).fetchall()
        indexes = []
        for _, index, unique, origin, partial in sorted(connection.execute(
            "SELECT * FROM pragma_index_list(?)", (name,)
        ).fetchall(), key=lambda value: value[1]):
            fields = connection.execute("SELECT * FROM pragma_index_xinfo(?)", (index,)).fetchall()
            indexes.append((index, unique, origin, partial, fields))
        inventory[name] = {"columns": columns, "foreign_keys": references, "indexes": indexes}
    extras = [(kind, name) for kind, name, _, _ in objects if kind not in ("table", "index")]
    _require(not extras, f"SQLite has unexpected objects {extras!r}")
    metadata = {"objects": objects, "tables": inventory}
    validate_index_inventory(metadata, "sqlite", catalog_version)
    return metadata


def _pg_objects(connection, schema):
    return connection.execute("""
        SELECT relation.relname, relation.relkind, obj_description(relation.oid, 'pg_class'),
               CASE WHEN relation.relkind IN ('v', 'm') THEN pg_get_viewdef(relation.oid)
                    WHEN relation.relkind = 'i' AND idx.indisvalid AND idx.indisready AND idx.indislive
                    THEN pg_get_indexdef(relation.oid) END
        FROM pg_class AS relation
        JOIN pg_namespace AS namespace ON namespace.oid = relation.relnamespace
        LEFT JOIN pg_index AS idx ON idx.indexrelid = relation.oid
        WHERE namespace.nspname = %s
        ORDER BY relation.relname COLLATE "C"
        """, (schema,)).fetchall()


def _pg_columns(connection, schema):
    return connection.execute("""
        SELECT relation.relname, attribute.attname, format_type(attribute.atttypid, attribute.atttypmod),
               attribute.attnotnull, column_collation.collname, col_description(relation.oid, attribute.attnum),
               attribute.attidentity, attribute.attgenerated,
               pg_get_expr(default_value.adbin, default_value.adrelid)
        FROM pg_class AS relation
        JOIN pg_namespace AS namespace ON namespace.oid = relation.relnamespace
        JOIN pg_attribute AS attribute ON attribute.attrelid = relation.oid
        LEFT JOIN pg_collation AS column_collation ON column_collation.oid = attribute.attcollation
        LEFT JOIN pg_attrdef AS default_value
          ON default_value.adrelid = relation.oid AND default_value.adnum = attribute.attnum
        WHERE namespace.nspname = %s AND relation.relkind = 'r'
          AND attribute.attnum > 0 AND NOT attribute.attisdropped
        ORDER BY relation.relname COLLATE "C", attribute.attnum
        """, (schema,)).fetchall()


def _pg_constraints(connection, schema):
    return connection.execute("""
        SELECT source.relname, constraint_row.conname, constraint_row.contype,
               ARRAY(SELECT attribute.attname FROM unnest(constraint_row.conkey) WITH ORDINALITY AS key(num, pos)
                     JOIN pg_attribute AS attribute ON attribute.attrelid = source.oid AND attribute.attnum = key.num
                     ORDER BY key.pos),
               target_namespace.nspname, target.relname,
               ARRAY(SELECT attribute.attname FROM unnest(constraint_row.confkey) WITH ORDINALITY AS key(num, pos)
                     JOIN pg_attribute AS attribute ON attribute.attrelid = target.oid AND attribute.attnum = key.num
                     ORDER BY key.pos),
               constraint_row.convalidated, constraint_row.condeferrable,
               constraint_row.confmatchtype, constraint_row.confupdtype, constraint_row.confdeltype,
               obj_description(constraint_row.oid, 'pg_constraint'), pg_get_constraintdef(constraint_row.oid),
               supporting_index.relname
        FROM pg_constraint AS constraint_row
        JOIN pg_class AS source ON source.oid = constraint_row.conrelid
        JOIN pg_namespace AS namespace ON namespace.oid = source.relnamespace
        LEFT JOIN pg_class AS target ON target.oid = constraint_row.confrelid
        LEFT JOIN pg_namespace AS target_namespace ON target_namespace.oid = target.relnamespace
        LEFT JOIN pg_class AS supporting_index ON supporting_index.oid = constraint_row.conindid
        WHERE namespace.nspname = %s
        ORDER BY source.relname COLLATE "C", constraint_row.conname COLLATE "C"
        """, (schema,)).fetchall()


def postgres_metadata(connection, tables, schema, catalog_version=None):
    objects = _pg_objects(connection, schema)
    columns = _pg_columns(connection, schema)
    constraints = _pg_constraints(connection, schema)
    expected_columns = []
    expected_constraints = []
    for name, table in sorted(tables.items()):
        for column in table["columns"]:
            kind = physical_type(column, "postgresql").lower()
            expected_columns.append((name, column["name"], kind, not column["nullable"],
                                     "C" if kind == "text" else None, None, "", "", None))
        expected_constraints.append((name, "p", tuple(table["primary_key"]), None, None, ()))
        expected_constraints.extend((name, "u", tuple(key), None, None, ()) for key in table["unique_keys"])
        expected_constraints.extend(
            (name, "f", tuple(fk["columns"]), schema, fk["table"], tuple(fk["references"]))
            for fk in table["foreign_keys"]
        )
    _require(columns == expected_columns, "PostgreSQL live columns differ from the catalog")
    observed = [(name, kind, tuple(fields), target_schema, target, tuple(references))
                for name, _, kind, fields, target_schema, target, references, *_ in constraints]
    _require(sorted(observed) == sorted(expected_constraints), "PostgreSQL live keys differ from the catalog")
    _require(all(row[7] and not row[8] and row[12] is None and
                 (row[2] != "f" or row[9:12] == ("s", "a", "a")) for row in constraints),
             "PostgreSQL has unexpected constraint options or comments")
    _require({(name, kind) for name, kind, _, _ in objects if kind != "i"} == {(name, "r") for name in tables}
             and all(comment is None for _, _, comment, _ in objects),
             "PostgreSQL has unexpected objects or comments")
    extras = connection.execute("""
        SELECT obj_description(oid, 'pg_namespace'),
               EXISTS (SELECT 1 FROM pg_proc WHERE pronamespace = namespace.oid),
               EXISTS (SELECT 1 FROM pg_type WHERE typnamespace = namespace.oid
                       AND typtype <> 'c' AND typelem = 0),
               EXISTS (SELECT 1 FROM pg_trigger JOIN pg_class ON pg_class.oid = tgrelid
                       WHERE relnamespace = namespace.oid AND NOT tgisinternal),
               EXISTS (SELECT 1 FROM pg_policy JOIN pg_class ON pg_class.oid = polrelid
                       WHERE relnamespace = namespace.oid),
               EXISTS (SELECT 1 FROM pg_rewrite JOIN pg_class ON pg_class.oid = ev_class
                       WHERE relnamespace = namespace.oid)
        FROM pg_namespace AS namespace WHERE nspname = %s
        """, (schema,)).fetchone()
    _require(extras == (None, False, False, False, False, False),
             "PostgreSQL has unexpected schema comments, routines, types, triggers, policies, or rules")
    metadata = {"schema": schema, "objects": objects, "columns": columns, "constraints": constraints}
    quoted_schema = connection.execute("SELECT quote_ident(%s)", (schema,)).fetchone()[0]
    validate_index_inventory(metadata, "postgresql", catalog_version, quoted_schema)
    return metadata
