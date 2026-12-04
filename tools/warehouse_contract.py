"""Validate and encode Alder House v1 portable warehouse records."""

import argparse
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
import sys


VERSION = "1.0.0"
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
    if not isinstance(value, str) or not DATE.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _valid_timestamp(value):
    if not isinstance(value, str) or not TIMESTAMP.fullmatch(value):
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


def _valid_decimal(value, precision, scale):
    match = DECIMAL.fullmatch(value) if isinstance(value, str) else None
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
    _require(catalog["catalog_version"] == VERSION, f"unsupported catalog version {catalog['catalog_version']!r}")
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
        return _valid_decimal(value, column["precision"], column["scale"])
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
        _require(_valid_value(row[field], column), f"{name}.{field}: invalid {column['type']} value {row[field]!r}")
    ordered = {field: row[field] for field in names}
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


def _validate_manifest(manifest, tables):
    _fields(manifest, "catalog_version generator_version profile seed variant coverage tables", "manifest")
    _require(manifest["catalog_version"] == VERSION, "manifest catalog version mismatch")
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


def _validate_table_file(path, entry, table, indexes, foreign_values):
    digest = hashlib.sha256()
    key_indexes = [(key, indexes[(table["name"], tuple(key))]) for key in _key_lists(table)]
    previous = None
    count = 0
    with path.open("rb") as stream:
        for count, raw in enumerate(stream, 1):
            digest.update(raw)
            try:
                row = decode_row(table, raw)
                for fields, values in key_indexes:
                    key = tuple(row[field] for field in fields)
                    _require(key not in values, f"duplicate qualified key {key!r} for {fields}")
                    values.add(key)
                current = primary_key(table, row)
                _require(previous is None or previous < current, f"primary key {current!r} is out of order")
            except ContractError as error:
                raise ContractError(f"{path}:{count}: {error}") from error
            previous = current
            for relation in table["foreign_keys"]:
                key = tuple(row[field] for field in relation["columns"])
                if None not in key:
                    target = (relation["table"], tuple(relation["references"]), key)
                    foreign_values.setdefault(target, (path, count))
    _require(count == entry["row_count"], f"{path}: row count mismatch ({count} observed)")
    _require(digest.hexdigest() == entry["sha256"], f"{path}: SHA-256 mismatch")


def validate_bundle(catalog_path, manifest_path):
    """Validate the catalog, files, qualified keys, and declared references."""
    tables = load_catalog(catalog_path)
    manifest_path = Path(manifest_path)
    manifest = _read_json(manifest_path)
    _validate_manifest(manifest, tables)
    indexes = {(name, tuple(fields)): set() for name, table in tables.items() for fields in _key_lists(table)}
    foreign_values = {}
    for entry in manifest["tables"]:
        path = manifest_path.parent / entry["path"]
        _validate_table_file(path, entry, tables[entry["table"]], indexes, foreign_values)
    for (table, fields, key), (path, line) in foreign_values.items():
        _require(key in indexes[(table, fields)], f"{path}:{line}: missing reference to {table}{fields} {key!r}")
    return len(tables), sum(entry["row_count"] for entry in manifest["tables"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    validate = subcommands.add_parser("validate", help="validate one portable bundle")
    validate.add_argument("--catalog", required=True, type=Path)
    validate.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        tables, rows = validate_bundle(args.catalog, args.manifest)
    except (ContractError, OSError) as error:
        print(f"Invalid warehouse bundle: {error}", file=sys.stderr)
        return 1
    print(f"Validated {tables} tables and {rows} rows.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
