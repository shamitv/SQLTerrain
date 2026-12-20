"""Paired read-only timings against two matching standard-small databases.

Run with PYTHONPATH set to the repository root. See README.md for the setup.
"""
import argparse
from contextlib import ExitStack, closing
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from statistics import median
from time import perf_counter_ns

from tools import load_warehouse as loader
from tools.simulation import examples
from tools.simulation.schema import ROOT, VERSION
from tools.warehouse_contract import _read_json, validate_catalog
from tools.warehouse_metadata import postgres_metadata, sqlite_metadata
from tools.warehouse_sql import index_definitions


def connect(stack, postgres, target, indexed):
    tables = validate_catalog(_read_json(ROOT / "analyst/catalog.json"))
    # The baseline has the same 2.0 tables without any explicit secondary indexes.
    physical_version = VERSION if indexed else None
    if postgres:
        db = stack.enter_context(loader._postgres("dbname=" + target))
        db.prepare_threshold = None
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        loader._postgres_session(db)
        postgres_metadata(db, tables, "warehouse", physical_version)
        db.execute("SET LOCAL search_path = warehouse, pg_catalog")
        settings = dict(db.execute("""
            SELECT name, setting FROM pg_settings WHERE name IN
            ('server_version','jit','max_parallel_workers_per_gather','work_mem',
             'shared_buffers','effective_cache_size','random_page_cost','block_size')
        """).fetchall())
    else:
        uri = Path(target).resolve().as_uri() + "?mode=ro"
        db = stack.enter_context(closing(sqlite3.connect(uri, uri=True, cached_statements=0)))
        db.execute("PRAGMA query_only = ON")
        db.execute("BEGIN")
        sqlite_metadata(db, tables, physical_version)
        settings = {"sqlite_version": sqlite3.sqlite_version}
        for key in ("cache_size", "page_size", "automatic_index", "temp_store", "mmap_size"):
            settings[key] = db.execute(f"PRAGMA {key}").fetchone()[0]
    return db, settings


def measure(db, statement, postgres, reference, case):
    with closing(db.cursor()) as cursor:
        start = perf_counter_ns()
        cursor.execute(statement)
        rows = cursor.fetchall()
        elapsed = perf_counter_ns() - start
        columns = [field[0] for field in cursor.description]
    digest = sha256()
    for row in rows:
        values = examples._normalize(columns, row, postgres)
        digest.update((json.dumps(values, separators=(",", ":")) + "\n").encode())
    actual = {"columns": columns, "rows": len(rows), "sha256": digest.hexdigest()}
    if actual != reference:
        raise ValueError(f"{case} result mismatch: {actual} vs {reference}")
    return elapsed


def benchmark(args):
    postgres = args.engine == "postgresql"
    reference = _read_json(args.reference)
    statements = dict(examples.queries())
    hashes = {label: sha256(sql.encode()).hexdigest() for label, sql in statements.items()}
    if "query_sha256" not in reference:
        raise ValueError("--reference requires the verified report with per-query SQL hashes "
                         "(query_sha256). See the benchmark README for the input format.")
    if (len(statements) != 100 or hashes != reference["query_sha256"]
            or reference.get("matched") != 100 or reference.get("errors") != []
            or reference.get("examples", {}).keys() != statements.keys()):
        raise ValueError("expected verified ordered results for the current 100 queries")
    prefix = "EXPLAIN " if postgres else "EXPLAIN QUERY PLAN "
    with ExitStack() as stack:
        before, settings = connect(stack, postgres, args.before, False)
        after, indexed_settings = connect(stack, postgres, args.after, True)
        if settings != indexed_settings:
            raise ValueError("database settings differ")
        states = {"before": before, "after": after}
        stream = stack.enter_context(args.output.open("x", encoding="utf-8"))
        for position, (label, sql) in enumerate(statements.items()):
            record = {"id": label, "query_sha256": hashes[label], "engine": args.engine,
                      "variant": args.variant, "settings": settings,
                      "started": datetime.now(timezone.utc).isoformat(),
                      "result": reference["examples"][label]}
            print(args.engine, args.variant, label, flush=True)
            for state, db in states.items():
                plan = [row[0 if postgres else -1] for row in db.execute(prefix + sql)]
                record[state] = {"plan": plan, "times_ns": []}
            record["indexes"] = [name for name in index_definitions(VERSION)
                                 if any(name in line for line in record["after"]["plan"])]
            for iteration in range(4):
                reverse = (position + iteration + (args.variant == "v02")) % 2
                for side in reversed(states) if reverse else states:
                    ns = measure(states[side], sql, postgres, record["result"], f"{label} {side}")
                    if iteration:
                        record[side]["times_ns"].append(ns)
                    else:
                        record[side]["warmup_ns"] = ns
            for side in states:
                record[side]["median_ns"] = median(record[side]["times_ns"])
            stream.write(json.dumps(record) + "\n")
            stream.flush()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["sqlite", "postgresql"], required=True)
    parser.add_argument("--variant", choices=["v01", "v02"], required=True)
    parser.add_argument("--before", required=True, help="SQLite file or PostgreSQL database name")
    parser.add_argument("--after", required=True, help="SQLite file or PostgreSQL database name")
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    benchmark(parser.parse_args())
