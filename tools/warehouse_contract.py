"""Validate and encode Alder House v1 portable warehouse records."""

import argparse
from contextlib import closing
from datetime import date, datetime
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import TemporaryDirectory


VERSION = "1.0.0"
SUPPORTED_VERSIONS = (VERSION, "1.1.0", "1.2.0", "2.0.0")
KEY_TYPES = {"text", "integer", "date", "timestamp"}
TYPES = KEY_TYPES | {"boolean", "decimal"}
DOMAINS = {"sales", "customers", "products", "suppliers", "inventory", "fulfillment", "finance", "reference"}
IDENTIFIER = re.compile(r"[a-z][a-z0-9_]*")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{6}Z")
DECIMAL = re.compile(r"(-?)(0|[1-9][0-9]*)(?:\.([0-9]+))?")


class ContractError(ValueError):
    """The catalog or records do not conform to the portable contract."""


def _require(condition, message):
    if not condition:
        raise ContractError(message)


def _object(pairs):
    result = {}
    for name, value in pairs:
        _require(name not in result, f"duplicate JSON field {name!r}")
        result[name] = value
    return result


def _reject_constant(value):
    raise ContractError(f"invalid JSON constant {value}")


def _parse(raw):
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_object, parse_constant=_reject_constant)


def _read_json(path):
    try:
        return _parse(path.read_bytes())
    except (UnicodeError, ValueError) as error:
        raise ContractError(f"{path}: {error}") from error


def _fields(obj, fields, label):
    _require(isinstance(obj, dict) and obj.keys() == set(fields.split()), f"{label}: expected fields {fields}")


def _valid_date(value):
    return isinstance(value, str) and _calendar_date(value)


@lru_cache(maxsize=4096)
def _calendar_date(value):
    if not DATE.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _valid_timestamp(value):
    return isinstance(value, str) and _utc_instant(value)


@lru_cache(maxsize=4096)
def _utc_instant(value):
    if not TIMESTAMP.fullmatch(value):
        return False
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False
    return True


def _valid_text(value):
    if not isinstance(value, str) or "\x00" in value:
        return False
    try:
        value.encode("utf-8")
    except UnicodeError:
        return False
    return True


def _valid_integer(value):
    return type(value) is int and -(2**63) <= value < 2**63


@lru_cache(maxsize=16384)
def _decimal_fits(value, precision, scale):
    match = DECIMAL.fullmatch(value)
    if match is None:
        return False
    sign, whole, fraction = match.groups()
    fraction = fraction or ""
    integral_digits = 0 if whole == "0" else len(whole)
    negative_zero = sign == "-" and whole == "0" and not fraction.strip("0")
    return len(fraction) == scale and integral_digits <= precision - scale and not negative_zero


def _identifier(value):
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def _coverage(coverage, label):
    _fields(coverage, "from through", label)
    start, end = coverage["from"], coverage["through"]
    _require(_valid_date(start) and _valid_date(end) and start <= end, f"{label}: invalid date range")


def _columns(names, columns, label):
    _require(isinstance(names, list) and bool(names), f"{label}: expected a non-empty column list")
    _require(all(_identifier(name) and name in columns for name in names), f"{label}: unknown columns")
    _require(len(set(names)) == len(names), f"{label}: repeated column")


def _key_lists(table):
    return [table["primary_key"], *table["unique_keys"]]


def _table_columns(table):
    return {column["name"]: column for column in table["columns"]}


def _validate_table(table):
    _fields(table, "name domain description grain coverage columns primary_key unique_keys foreign_keys", "table")
    name = table["name"]
    _require(_identifier(name), f"invalid table identifier {name!r}")
    _require(isinstance(table["domain"], str) and table["domain"] in DOMAINS, f"{name}: unknown domain")
    for field in ("description", "grain"):
        _require(_valid_text(table[field]) and table[field].strip(), f"{name}: missing {field}")
    _coverage(table["coverage"], f"{name} coverage")
    _require(isinstance(table["columns"], list) and bool(table["columns"]), f"{name}: no columns")
    for column in table["columns"]:
        _require(isinstance(column, dict), f"{name}: expected a column object")
        kind = column.get("type")
        _require(isinstance(kind, str) and kind in TYPES, f"{name}: unsupported column type {kind!r}")
        fields = "name type nullable precision scale" if kind == "decimal" else "name type nullable"
        _fields(column, fields, f"{name} column")
        _require(_identifier(column["name"]) and type(column["nullable"]) is bool, f"{name}: invalid column {column!r}")
        if kind == "decimal":
            precision, scale = column["precision"], column["scale"]
            _require(type(precision) is int and type(scale) is int and 0 <= scale <= precision <= 38 and precision > 0,
                     f"{name}.{column['name']}: invalid decimal precision or scale")
    columns = _table_columns(table)
    _require(len(columns) == len(table["columns"]), f"{name}: duplicate column")
    _require(isinstance(table["unique_keys"], list), f"{name}: expected a list of unique keys")
    for key in _key_lists(table):
        _columns(key, columns, f"{name} key")
        _require(all(columns[field]["type"] in KEY_TYPES and not columns[field]["nullable"] for field in key),
                 f"{name}: key fields must use non-null key types")
    _require(len({tuple(key) for key in _key_lists(table)}) == len(_key_lists(table)), f"{name}: duplicate key definition")
    _require(isinstance(table["foreign_keys"], list), f"{name}: expected a list of foreign keys")


def validate_catalog(catalog):
    """Check catalog declarations and return table definitions indexed by name."""
    _fields(catalog, "catalog_version tables", "catalog")
    _require(catalog["catalog_version"] in SUPPORTED_VERSIONS, f"unsupported catalog version {catalog['catalog_version']!r}")
    _require(isinstance(catalog["tables"], list) and bool(catalog["tables"]), "catalog has no tables")
    tables = {}
    for table in catalog["tables"]:
        _validate_table(table)
        name = table["name"]
        _require(name not in tables, f"duplicate table {name}")
        tables[name] = table
    for name, table in tables.items():
        columns = _table_columns(table)
        for relation in table["foreign_keys"]:
            _fields(relation, "columns table references", f"{name} foreign key")
            _columns(relation["columns"], columns, f"{name} foreign key")
            target = relation["table"]
            _require(_identifier(target) and target in tables, f"{name}: unknown FK target {target!r}")
            target_columns = _table_columns(tables[target])
            references = relation["references"]
            _columns(references, target_columns, f"{target} referenced key")
            _require(references in _key_lists(tables[target]), f"{name}: foreign key must reference a declared key in {target}")
            _require([columns[field]["type"] for field in relation["columns"]] ==
                     [target_columns[field]["type"] for field in references], f"{name}: foreign key type mismatch with {target}")
    return tables


def load_catalog(path):
    return validate_catalog(_read_json(Path(path)))


VALUE_VALIDATORS = {"text": _valid_text, "integer": _valid_integer, "date": _valid_date, "timestamp": _valid_timestamp}


def _valid_value(value, column):
    if value is None:
        return column["nullable"]
    kind = column["type"]
    if kind == "decimal":
        return isinstance(value, str) and _decimal_fits(value, column["precision"], column["scale"])
    if kind == "boolean":
        return type(value) is bool
    return VALUE_VALIDATORS[kind](value)


def encode_row(table, row):
    """Validate a logical row and emit canonical UTF-8 JSONL bytes."""
    columns = table["columns"]
    names = [column["name"] for column in columns]
    name = table["name"]
    _require(isinstance(row, dict) and row.keys() == set(names), f"{name}: expected exactly the declared columns")
    for column in columns:
        field = column["name"]
        if not _valid_value(row[field], column):
            raise ContractError(f"{name}.{field}: invalid {column['type']} value {row[field]!r}")
    ordered = {field: row[field] for field in names}
    return render_row(ordered)


def render_row(ordered):
    """Serialize already ordered JSON fields. Use encode_row to validate input values."""
    return (json.dumps(ordered, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def decode_row(table, raw):
    """Read a canonical row without converting exact decimals or local dates."""
    try:
        row = _parse(raw)
    except (UnicodeError, ValueError) as error:
        raise ContractError(f"invalid JSON row: {error}") from error
    _require(encode_row(table, row) == raw, "row does not use canonical JSONL bytes")
    return row


def primary_key(table, row):
    return tuple(row[field] for field in table["primary_key"])


def _validate_manifest(manifest, tables, catalog_version):
    fields = "catalog_version generator_version profile seed variant coverage tables"
    simulation = catalog_version == "2.0.0"
    _fields(manifest, fields + (" simulation" if simulation else ""), "manifest")
    if simulation:
        from .simulation.config import validate_inputs
        validate_inputs(manifest["simulation"], manifest["profile"])
        _require(manifest["variant"] in ("v01", "v02"), "unknown simulation variant")
        _require(manifest["generator_version"] == "simulation-2.0.0", "invalid simulation generator")
        _require(manifest["coverage"] == {"from": "2002-01-01", "through": "2025-12-31"},
                 "simulation business horizon differs")
    _require(manifest["catalog_version"] == catalog_version, "manifest catalog version mismatch")
    _require(_valid_text(manifest["generator_version"]) and manifest["generator_version"].strip(), "missing generator version")
    _require(manifest["profile"] in ("small", "full"), "unknown manifest profile")
    _require(_valid_integer(manifest["seed"]), "invalid manifest seed")
    _require(_identifier(manifest["variant"]), "invalid manifest variant identifier")
    _coverage(manifest["coverage"], "manifest coverage")
    entries = manifest["tables"]
    _require(isinstance(entries, list), "manifest tables must be a list")
    for entry in entries:
        _fields(entry, "table path row_count sha256", "manifest table")
        name = entry["table"]
        _require(_identifier(name) and entry["path"] == f"tables/{name}.jsonl", "invalid manifest table path")
        _require(_valid_integer(entry["row_count"]) and entry["row_count"] >= 0, f"{name}: invalid row count")
        digest = entry["sha256"]
        _require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest), f"{name}: invalid SHA-256")
    _require([entry["table"] for entry in entries] == sorted(tables), "manifest must list every catalog table once in name order")


def _checked_rows(path, entry, table):
    digest = hashlib.sha256()
    previous = None
    count = 0
    with path.open("rb") as stream:
        for count, raw in enumerate(stream, 1):
            digest.update(raw)
            try:
                row = decode_row(table, raw)
                current = primary_key(table, row)
                if previous is not None and current <= previous:
                    problem = "duplicate qualified key" if current == previous else "out of order primary key"
                    raise ContractError(f"{problem} {current!r}")
            except ContractError as error:
                raise ContractError(f"{path}:{count}: {error}") from error
            previous = current
            yield row
    if count != entry["row_count"]:
        raise ContractError(f"{path}: row count mismatch ({count} observed)")
    if digest.hexdigest() != entry["sha256"]:
        raise ContractError(f"{path}: SHA-256 mismatch")


def _validate_in_memory(root, entries, tables):
    indexes = {(name, tuple(fields)): set() for name, table in tables.items() for fields in _key_lists(table)}
    foreign_values = {}
    for entry in entries:
        path = root / entry["path"]
        table = tables[entry["table"]]
        alternate_keys = [(fields, indexes[(table["name"], tuple(fields))]) for fields in table["unique_keys"]]
        primary = indexes[(table["name"], tuple(table["primary_key"]))]
        for count, row in enumerate(_checked_rows(path, entry, table), 1):
            primary.add(primary_key(table, row))
            for fields, values in alternate_keys:
                key = tuple(row[field] for field in fields)
                if key in values:
                    raise ContractError(f"{path}:{count}: duplicate qualified key {key!r} for {fields}")
                values.add(key)
            for relation in table["foreign_keys"]:
                key = tuple(row[field] for field in relation["columns"])
                if None not in key:
                    target = (relation["table"], tuple(relation["references"]), key)
                    foreign_values.setdefault(target, (path, count))
    for (table, fields, key), (path, line) in foreign_values.items():
        if key not in indexes[(table, fields)]:
            raise ContractError(f"{path}:{line}: missing reference to {table}{fields} {key!r}")


def scratch_database(path):
    """Open a private, disposable sort or validation database."""
    database = sqlite3.connect(path)
    for pragma in ("journal_mode=OFF", "synchronous=OFF", "cache_size=-65536", "foreign_keys=OFF"):
        database.execute(f"PRAGMA {pragma}")
    return database


def sql_fields(fields):
    return ", ".join(f'"{field}"' for field in fields)


def sql_key_columns(table, fields):
    columns = _table_columns(table)
    return [f'"{name}" {"INTEGER" if columns[name]["type"] == "integer" else "TEXT COLLATE BINARY"}' for name in fields]


def _audit_table(database, table):
    fields = list(dict.fromkeys(field for key in _key_lists(table) for field in key))
    for relation in table["foreign_keys"]:
        fields.extend(field for field in relation["columns"] if field not in fields)
    definitions = sql_key_columns(table, fields)
    definitions.append(f'PRIMARY KEY ({sql_fields(table["primary_key"])})')
    definitions.extend(f'UNIQUE ({sql_fields(key)})' for key in table["unique_keys"])
    for relation in table["foreign_keys"]:
        definitions.append(f'FOREIGN KEY ({sql_fields(relation["columns"])}) '
                           f'REFERENCES "{relation["table"]}" ({sql_fields(relation["references"])})')
    name = table["name"]
    database.execute(f'CREATE TABLE "{name}" ({", ".join(definitions)}) WITHOUT ROWID')
    return fields


def _validate_on_disk(root, entries, tables, scratch_dir):
    with TemporaryDirectory(prefix="warehouse-audit-", dir=scratch_dir) as directory:
        with closing(scratch_database(Path(directory) / "keys.sqlite")) as database:
            fields_by_table = {name: _audit_table(database, table) for name, table in tables.items()}
            for entry in entries:
                name = entry["table"]
                path = root / entry["path"]
                fields = fields_by_table[name]
                bindings = ",".join("?" for _ in fields)
                try:
                    database.executemany(f'INSERT INTO "{name}" VALUES ({bindings})',
                                         (tuple(row[field] for field in fields)
                                          for row in _checked_rows(path, entry, tables[name])))
                except sqlite3.IntegrityError as error:
                    raise ContractError(f"{path}: duplicate qualified key: {error}") from error
            failure = database.execute("PRAGMA foreign_key_check").fetchone()
            if failure:
                child, _, parent, _ = failure
                raise ContractError(f"{root}/tables/{child}.jsonl: missing reference to {parent}")


def validate_bundle(catalog_path, manifest_path, *, disk_backed=False, scratch_dir=None):
    """Validate the catalog, files, qualified keys, and declared references."""
    catalog = _read_json(Path(catalog_path))
    tables = validate_catalog(catalog)
    manifest_path = Path(manifest_path)
    manifest = _read_json(manifest_path)
    _validate_manifest(manifest, tables, catalog["catalog_version"])
    if disk_backed:
        _validate_on_disk(manifest_path.parent, manifest["tables"], tables, scratch_dir)
    else:
        _validate_in_memory(manifest_path.parent, manifest["tables"], tables)
    return len(tables), sum(entry["row_count"] for entry in manifest["tables"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    validate = subcommands.add_parser("validate", help="validate one portable bundle")
    validate.add_argument("--catalog", required=True, type=Path)
    validate.add_argument("--manifest", required=True, type=Path)
    validate.add_argument("--disk-backed", action="store_true", help="use disk-backed key indexes for large bundles")
    args = parser.parse_args(argv)
    try:
        tables, rows = validate_bundle(args.catalog, args.manifest, disk_backed=args.disk_backed)
    except (ContractError, OSError, sqlite3.Error) as error:
        print(f"Invalid warehouse bundle: {error}", file=sys.stderr)
        return 1
    print(f"Validated {tables} tables and {rows} rows.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
