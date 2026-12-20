"""Load or verify a portable Alder House bundle on SQLite or PostgreSQL."""

import argparse
from contextlib import closing, contextmanager
from hashlib import file_digest, sha256
from itertools import islice, zip_longest
import json
import os
from pathlib import Path
import signal
import sqlite3
import sys
from tempfile import TemporaryDirectory

from tools.warehouse_contract import (
    ContractError, _checked_rows, _identifier, _read_json, _validate_manifest,
    primary_key, render_row, validate_catalog,
)
from tools.warehouse_metadata import postgres_metadata, sqlite_metadata
from tools.warehouse_sql import (
    column_list, index_ddl, index_definitions, load_order, logical_value, qualified, quote,
    sqlite_value, table_ddl,
)

BATCH_SIZE = 16_384


class Bundle:
    def __init__(self, root):
        root = Path(root)
        catalog = _read_json(root / "analyst" / "catalog.json")
        self.tables = validate_catalog(catalog)
        self.manifest_path = root / "maintainer" / "manifest.json"
        self.manifest = _read_json(self.manifest_path)
        _validate_manifest(self.manifest, self.tables, catalog["catalog_version"])
        self.entries = {entry["table"]: entry for entry in self.manifest["tables"]}
        self.order = load_order(self.tables)

    def path(self, name):
        return self.manifest_path.parent / self.entries[name]["path"]

    def preflight(self):
        for name, entry in self.entries.items():
            with self.path(name).open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != entry["sha256"]:
                    raise ContractError(f"{self.path(name)}: SHA-256 mismatch")

    def rows(self, name):
        return _checked_rows(self.path(name), self.entries[name], self.tables[name])


def _batches(rows):
    iterator = iter(rows)
    while batch := list(islice(iterator, BATCH_SIZE)):
        yield batch


def _copy_field(value):
    if value is None:
        return r"\N"
    if type(value) is bool:
        return "t" if value else "f"
    if not isinstance(value, str):
        return str(value)
    return value.replace("\\", r"\\").replace("\t", r"\t").replace("\n", r"\n").replace("\r", r"\r")


def _insert(connection, bundle, table, schema):
    name = table["name"]
    columns = table["columns"]
    names = [column["name"] for column in columns]
    relation = qualified(name, schema)
    with closing(bundle.rows(name)) as rows:
        if schema is None:
            statement = f"INSERT INTO {relation} VALUES ({', '.join('?' for _ in names)})"
            connection.executemany(statement, (
                tuple(sqlite_value(column, row[field]) for column, field in zip(columns, names))
                for row in rows
            ))
        else:
            statement = f"COPY {relation} ({column_list(names)}) FROM STDIN"
            with connection.cursor() as cursor:
                for batch in _batches(rows):
                    data = "".join("\t".join(map(_copy_field, row.values())) + "\n" for row in batch)
                    with cursor.copy(statement) as copy:
                        copy.write(data.encode("utf-8"))


@contextmanager
def _ordered_rows(connection, table, schema):
    names = [column["name"] for column in table["columns"]]
    relation = qualified(table["name"], schema)
    statement = f'SELECT {column_list(names)} FROM {relation} ORDER BY {column_list(table["primary_key"])}'
    cursor = connection.cursor("warehouse_readback") if schema else connection.cursor()
    with closing(cursor):
        if schema:
            cursor.itersize = BATCH_SIZE
        cursor.execute(statement)
        yield (
            {name: logical_value(column, value, "postgresql" if schema else "sqlite")
             for name, column, value in zip(names, table["columns"], values)}
            for values in cursor
        )


def _first_difference(connection, bundle, table, schema):
    name = table["name"]
    with closing(bundle.rows(name)) as expected, _ordered_rows(connection, table, schema) as observed:
        for source, actual in zip_longest(expected, observed):
            if source is not None and actual is not None and render_row(actual) == render_row(source):
                continue
            source_key = None if source is None else primary_key(table, source)
            actual_key = None if actual is None else primary_key(table, actual)
            if source_key == actual_key:
                return f"changed key {source_key!r}"
            if source_key is not None and (actual_key is None or source_key < actual_key):
                return f"missing key {source_key!r}"
            return f"extra key {actual_key!r}"
    return "input changed during verification"


def readback(connection, bundle, schema=None):
    """Return per-table canonical counts and hashes, or identify the first difference."""
    report = []
    for name, entry in bundle.entries.items():
        table = bundle.tables[name]
        count = 0
        digest = sha256()
        with _ordered_rows(connection, table, schema) as rows:
            for count, row in enumerate(rows, 1):
                digest.update(render_row(row))
        if (count, digest.hexdigest()) != (entry["row_count"], entry["sha256"]):
            detail = _first_difference(connection, bundle, table, schema)
            raise ContractError(f"{name}: readback differs at {detail}")
        report.append({"table": name, "row_count": count, "sha256": digest.hexdigest()})
    return report


def inspect_database(connection, bundle, schema):
    """Measure canonical parity and collect metadata from the same snapshot."""
    catalog_version = bundle.manifest["catalog_version"]
    if schema:
        version = connection.execute("SHOW server_version").fetchone()[0]
        metadata = postgres_metadata(connection, bundle.tables, schema, catalog_version)
        engine = "postgresql"
    else:
        version = connection.execute("SELECT sqlite_version()").fetchone()[0]
        metadata = sqlite_metadata(connection, bundle.tables, catalog_version)
        engine = "sqlite"
    with bundle.manifest_path.open("rb") as stream:
        manifest_digest = file_digest(stream, "sha256").hexdigest()
    return {"engine": engine, "engine_version": version, "manifest_sha256": manifest_digest,
            "tables": readback(connection, bundle, schema), "metadata": metadata}


def _load(connection, bundle, schema, progress):
    engine = "postgresql" if schema else "sqlite"
    if schema:
        connection.execute(f"CREATE SCHEMA {quote(schema)}")
    for name in bundle.order:
        table = bundle.tables[name]
        progress(f"Loading {name}")
        connection.execute(table_ddl(table, engine, schema))
        _insert(connection, bundle, table, schema)
    # Build secondary indexes once after the bulk inserts, inside the load transaction.
    for name, (table, columns) in index_definitions(bundle.manifest["catalog_version"]).items():
        progress(f"Building {name}")
        connection.execute(index_ddl(name, table, columns, engine, schema_sql=quote(schema) if schema else None))
    progress("Verifying canonical readback")


def _exists(path):
    return os.path.lexists(path)


def load_sqlite(bundle, path, inspect, progress):
    destination = Path(path)
    if _exists(destination):
        raise ContractError(f"destination already exists: {destination}")
    bundle.preflight()
    with TemporaryDirectory(prefix=f".{destination.name}.", dir=destination.parent) as scratch:
        temporary = Path(scratch) / "warehouse.sqlite"
        with closing(sqlite3.connect(temporary)) as connection, connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA temp_store = FILE")
            connection.execute("BEGIN")
            _load(connection, bundle, None, progress)
            report = inspect(connection, bundle, None)
        try:
            os.link(temporary, destination)
        except FileExistsError as error:
            raise ContractError(f"destination already exists: {destination}") from error
    return report


def _postgres(dsn):
    try:
        import psycopg
    except ImportError as error:
        raise ContractError("PostgreSQL requires psycopg 3 and libpq") from error
    return psycopg.connect(dsn)


def _postgres_session(connection):
    if connection.execute("SHOW server_encoding").fetchone()[0] != "UTF8":
        raise ContractError("PostgreSQL database must use UTF8")
    connection.execute("SET LOCAL client_encoding = 'UTF8'")
    if connection.execute("SHOW session_replication_role").fetchone()[0] != "origin":
        raise ContractError("PostgreSQL must enforce foreign keys during load and verification")
    connection.execute("SET LOCAL TIME ZONE 'UTC'")
    connection.execute("SET LOCAL DateStyle = 'ISO, YMD'")
    connection.execute("SET LOCAL search_path = pg_catalog")


def load_postgres(bundle, dsn, schema, inspect, progress):
    bundle.preflight()
    with _postgres(dsn) as connection:
        _postgres_session(connection)
        # CREATE SCHEMA also rejects a competing transaction that wins this race.
        if connection.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", (schema,)).fetchone():
            raise ContractError(f"destination schema already exists: {schema}")
        _load(connection, bundle, schema, progress)
        return inspect(connection, bundle, schema)


def verify_database(bundle, sqlite_path, dsn, schema, inspect):
    bundle.preflight()
    if sqlite_path is not None:
        uri = Path(sqlite_path).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection, connection:
            connection.execute("BEGIN")
            return inspect(connection, bundle, None)
    with _postgres(dsn) as connection:
        connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        _postgres_session(connection)
        return inspect(connection, bundle, schema)


def _interrupted(signum, frame):
    raise KeyboardInterrupt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("load", "verify"))
    parser.add_argument("--bundle", type=Path, required=True)
    engine = parser.add_mutually_exclusive_group(required=True)
    engine.add_argument("--sqlite", type=Path)
    engine.add_argument("--postgres", action="store_true", help="use standard libpq connection environment")
    parser.add_argument("--schema", default="warehouse")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    if args.postgres and (not _identifier(args.schema) or len(args.schema) > 63):
        parser.error("--schema must be a portable SQL identifier of at most 63 characters")

    def progress(message):
        print(message, file=sys.stderr, flush=True)

    signal.signal(signal.SIGTERM, _interrupted)
    try:
        if args.report and _exists(args.report):
            raise ContractError(f"report already exists: {args.report}")
        bundle = Bundle(args.bundle)
        if args.action == "verify":
            result = verify_database(bundle, args.sqlite, "", args.schema, inspect_database)
        elif args.sqlite is not None:
            result = load_sqlite(bundle, args.sqlite, inspect_database, progress)
        else:
            result = load_postgres(bundle, "", args.schema, inspect_database, progress)
        data = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.report:
            with args.report.open("x", encoding="utf-8") as report:
                report.write(data)
        else:
            print(data, end="")
    except KeyboardInterrupt:
        progress("Warehouse operation interrupted")
        return 130
    except (ContractError, OSError, sqlite3.Error) as error:
        progress(str(error))
        return 1
    except Exception as error:
        if type(error).__module__.split(".")[0] != "psycopg":
            raise
        progress(str(error))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
