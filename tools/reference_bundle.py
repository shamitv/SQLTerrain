"""Sort, validate, and publish a reference bundle from generated logical rows."""

from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from .warehouse_contract import load_catalog, render_row, scratch_database, validate_bundle


class RowSpool:
    batch_size = 1024

    def __init__(self, database, tables):
        self.database = database
        self.columns = {}
        self.keys = {}
        self.pending = {}
        self.inserts = {}
        self.orders = {}
        for name, table in tables.items():
            columns = table["columns"]
            positions = {column["name"]: i for i, column in enumerate(columns)}
            self.columns[name] = tuple(positions)
            keys = [positions[field] for field in table["primary_key"]]
            self.keys[name] = keys
            key_names = [f"k{i}" for i in range(len(keys))]
            self.orders[name] = ", ".join(key_names)
            types = ["INTEGER" if columns[i]["type"] == "integer" else "TEXT COLLATE BINARY" for i in keys]
            definitions = ", ".join(f"{key} {kind}" for key, kind in zip(key_names, types, strict=True))
            database.execute(f'CREATE TABLE "{name}" ({definitions}, payload BLOB NOT NULL, '
                             f'PRIMARY KEY ({self.orders[name]})) WITHOUT ROWID')
            placeholders = ",".join("?" for _ in range(len(keys) + 1))
            self.inserts[name] = f'INSERT INTO "{name}" VALUES ({placeholders})'
            self.pending[name] = []

    def add(self, name, *values):
        row = dict(zip(self.columns[name], values, strict=True))
        pending = self.pending[name]
        pending.append((*[values[i] for i in self.keys[name]], render_row(row)))
        if len(pending) >= self.batch_size:
            self.flush(name)

    def add_row(self, name, row):
        if row.keys() != set(self.columns[name]):
            raise ValueError(f"{name}: fixture columns differ from the catalog")
        self.add(name, *(row[field] for field in self.columns[name]))

    def flush(self, name):
        self.database.executemany(self.inserts[name], self.pending[name])
        self.pending[name].clear()

    def records(self, name, prefix=(), *, start=None, through=None, limit=None):
        """Read an indexed prefix of staged records in logical primary-key order."""
        self.flush(name)
        terms = [f"k{index} = ?" for index in range(len(prefix))]
        bindings = list(prefix)
        for operator, boundary in ((">=", start), ("<=", through)):
            if boundary is not None:
                terms.append(f"k{len(prefix)} {operator} ?")
                bindings.append(boundary)
        where = " WHERE " + " AND ".join(terms) if terms else ""
        query = f'SELECT payload FROM "{name}"{where} ORDER BY {self.orders[name]}'
        if limit is not None:
            query += " LIMIT ?"
            bindings.append(limit)
        for (raw,) in self.database.execute(query, bindings):
            yield json.loads(raw)

    def write_table(self, directory, name):
        self.flush(name)
        relative_path = f"tables/{name}.jsonl"
        digest = sha256()
        count = 0
        with (directory / relative_path).open("wb") as stream:
            for count, (raw,) in enumerate(self.database.execute(
                f'SELECT payload FROM "{name}" ORDER BY {self.orders[name]}'
            ), 1):
                stream.write(raw)
                digest.update(raw)
        return {"table": name, "path": relative_path, "row_count": count, "sha256": digest.hexdigest()}


def _require_new(path):
    if os.path.lexists(path):
        raise FileExistsError(f"output already exists: {path}")


def publish(output, analyst_source, build, populate, *, progress=lambda stage: None):
    """Publish a bundle at a fresh path after independent file validation."""
    output = Path(output).absolute()
    _require_new(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    tables = load_catalog(analyst_source / "catalog.json")
    with TemporaryDirectory(prefix=f".{output.name}.staging-", dir=output.parent) as directory:
        staging = Path(directory)
        bundle = staging / "bundle"
        maintainer = bundle / "maintainer"
        (maintainer / "tables").mkdir(parents=True)
        analyst = bundle / "analyst"
        analyst.mkdir()
        for name in ("catalog.json", "README.md"):
            shutil.copyfile(analyst_source / name, analyst / name)
        scratch = staging / "sort.sqlite"
        progress("Generating records")
        with closing(scratch_database(scratch)) as database:
            spool = RowSpool(database, tables)
            dispatches = populate(spool)
            progress("Writing portable tables")
            entries = [spool.write_table(maintainer, name) for name in sorted(tables)]
        scratch.unlink()
        with (maintainer / "dispatches.jsonl").open("wb") as stream:
            for row in sorted(dispatches, key=lambda row: (row["source_id"], row["order_id"], row["line_no"], row["update_no"])):
                stream.write(render_row(row))
        manifest = maintainer / "manifest.json"
        manifest.write_text(json.dumps({**build, "tables": entries}, indent=2) + "\n", encoding="utf-8")
        progress("Validating portable tables")
        result = validate_bundle(analyst / "catalog.json", manifest, disk_backed=True, scratch_dir=staging)
        _require_new(output)
        bundle.rename(output)
    return result
