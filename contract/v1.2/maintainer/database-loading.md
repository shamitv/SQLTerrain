# Load and verify Alder House databases

Use the four accepted bundles in the [expansion handoff](expansion-handoff.md), or rebuild them with the [expansion guide](expansion-build.md). The [database type guide](../database-types.md) applies to every load. Use Python 3.11 or later, SQLite 3.37 or later for strict tables, and psycopg 3 with libpq for PostgreSQL. Phase 5 exercised SQLite 3.45.1 and PostgreSQL 16.15.

## Commands

Run these commands from the repository root. Use a fresh output file for SQLite. For PostgreSQL, create a UTF-8 database for each bundle and connect with a role that can create schemas. Select the database with the standard libpq environment or a configured service. Each database uses the schema `warehouse`.

```bash
mkdir -p build/database/{sqlite,checks}
profile=small
variant=v01
bundle="build/expansion/$profile/$variant"

python3 -m tools.load_warehouse load --bundle "$bundle" \
  --sqlite "build/database/sqlite/$profile-$variant.sqlite" \
  --report "build/database/checks/sqlite-$profile-$variant.json"

PGDATABASE=alder_small_a python3 -m tools.load_warehouse load --bundle "$bundle" \
  --postgres --schema warehouse \
  --report "build/database/checks/postgresql-$profile-$variant.json"
```

Repeat with each profile and variant. Use a distinct PostgreSQL database for each bundle. The retained local databases use these names.

| Bundle | SQLite file under `build/database/sqlite/` | PostgreSQL database |
| --- | --- | --- |
| `small/v01` | `small-v01.sqlite` | `alder_small_a` |
| `small/v02` | `small-v02.sqlite` | `alder_small_b` |
| `full/v01` | `full-v01.sqlite` | `alder_full_a` |
| `full/v02` | `full-v02.sqlite` | `alder_full_b` |

Use the same arguments with `verify` in place of `load` for a read-only recheck. Use a fresh report path or omit `--report` to print the result. Each report supplies the engine version, source manifest SHA-256, per-table results, and the live metadata inventory. Run the paired checks after the eight reports exist.

```bash
python3 -m tools.verify_database_pairs --portable-root build/expansion \
  --reports-root build/database/checks > build/database/checks/pairs.json
```

## Local PostgreSQL access

The project-local PostgreSQL cluster lives in `build/database/postgres/data`. Its Unix socket is accessible only to the workspace user. Use the extracted Ubuntu binaries and client libraries for this cluster.

```bash
pg_home="$PWD/build/database/postgres"
pg_bin="$pg_home/runtime/usr/lib/postgresql/16/bin"
export LD_LIBRARY_PATH="$pg_home/runtime/usr/lib/x86_64-linux-gnu"
export PYTHONPATH="$pg_home/runtime/usr/lib/python3/dist-packages"
export PGHOST="$pg_home/socket" PGPORT=55432

"$pg_bin/pg_ctl" -D "$pg_home/data" status
"$pg_bin/psql" -d alder_small_a -c 'SELECT count(*) FROM warehouse.source_system'
```

If the cluster is stopped, restart it with the existing data directory and the private socket.

```bash
"$pg_bin/pg_ctl" -D "$pg_home/data" -l "$pg_home/server.log" \
  -o "-h '' -k '$PGHOST' -p $PGPORT -c jit=off -c max_wal_size=8GB" -w start
```

## Failure and recovery

A load checks the SHA-256 of each input file and streams canonical records with engine constraints enabled. The SQLite destination is linked into place after the transaction and readback pass. PostgreSQL creates its schema within the data load transaction. Normal errors, Ctrl-C, and SIGTERM allow a retry against the same destination. A forced kill can leave a private SQLite staging directory that a maintainer can remove after verifying that the load process exited. Failed PostgreSQL transactions roll back when the backend detects the disconnected client.

A preflight checksum error names the input file. A normalized readback mismatch names the table and first changed, missing, or extra key. If writing a report fails after the warehouse was published, run `verify` with a fresh report path.

The loader verifies the portable values on ingress. Use the warehouse as an analytical snapshot. For edited databases, the standalone verifier compares the rows and live metadata again.
