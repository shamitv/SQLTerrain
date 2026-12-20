# Build and verify SQLTerrain 2.0.0

Use the repository root or a fresh extraction of the maintainer source archive as the working directory. Keep all inputs and code fixed during a build. Generation uses the frozen market series, geographic tables and approved product content in the source tree. It requires no model service or network access.

## Prepare the environment

Use Python 3.11 or later with America/New_York time zone data, SQLite 3.37 or later, and psycopg 3 with libpq. Put `createdb`, `pg_dump` and `psql` on the command path. Use PostgreSQL 16 or later with matching, patched client tools. Set the ordinary libpq environment variables for a **dedicated development server** and a role with database creation privileges. Use the same server and credentials through final verification.

Each PostgreSQL case creates a database for the initial load and a second database for the archive restore. A complete run retains eight PostgreSQL databases. The terminal log and the two engine reports per case identify them by names beginning with `alder_`. The harness leaves the databases in place for inspection and later verification.

Allow space for three portable builds per case, initial and extracted SQLite files and PostgreSQL exports, the compressed packages, and the live databases. The standard full profile represents an entire chain over 24 years. Rehearse with the smaller volumes before reserving resources for a release.

## Index checks

The 2.0.0 loader builds the six [secondary indexes](../database-types.md#secondary-indexes) after inserting all tables, before verifying the load. Names start with `idx_` followed by the table and indexed columns separated by underscores. The [physical definitions](../../../tools/warehouse_sql.py) apply to both profiles and variants. Earlier catalogs retain their original keys and no standalone indexes.

The initial and restored databases must contain the exact approved definitions. The PostgreSQL dump must also contain each index header and statement once. The final check validates the saved index inventories even when the initial and restored reports agree. Rebuild databases and archives made before this change from the same verified portable bundles in fresh destinations. Keep the old evidence with its original build.

## Rehearse a single case

These commands exercise generation and a real SQLite archive restore without a PostgreSQL dependency. Use a fresh output root.

```sh
root=build/release/preview-one
python3 -m tools.simulation.release --root "$root" --preset smoke \
  --profile small --variant v01 --step generate
python3 -m tools.simulation.release --root "$root" --preset smoke \
  --profile small --variant v01 --step sqlite
```

Read `maintainer/reports/sqlite-small-v01.restored.json` under the output root for the table counts and hashes, database metadata, quick start rows, kettle results and audit. The SQLite file is under `work/unpacked/sqlite-small-v01/warehouse.sqlite`.

## Rehearse both engines

Run the complete matrix at low volume in a different directory.

```sh
python3 -m tools.simulation.release --root build/release/preview-all --preset smoke
```

Smoke packages go to `preview/`. They test the pipeline, including both variants and both profiles. Their sales volumes are deliberately too low to establish historical calibration. Their final manifest has a null `release` field.

## Build the standard release

The release fixes catalog 2.0.0, seed 2002, January 2002 through December 2025, and the default traffic scale. Run the following steps in order. Omitting `--step` performs them in a single invocation, case by case.

```sh
root=build/release/2.0.0
python3 -m tools.simulation.release --root "$root" --preset standard --step generate
python3 -m tools.simulation.release --root "$root" --preset standard --step repeat
python3 -m tools.simulation.release --root "$root" --preset standard --step sqlite
python3 -m tools.simulation.release --root "$root" --preset standard --step postgres
python3 -m tools.simulation.release --root "$root" --preset standard --step verify
```

To split long jobs, select `--profile small` or `--profile full` and `--variant v01` or `--variant v02`. The default for either selector is `both`. Each engine needs its base build. Each repeat needs the corresponding base for comparison. The final `verify` step requires all four cases and both engines. It runs automatically only when the single invocation covers the entire matrix.

- `generate` creates the portable input in `work/base/<profile>/<variant>`.
- `repeat` generates fresh `work/first` and `work/second` trees. The second generation runs in a separate Python process from a temporary copy of the source files. Each repeat must match the baseline analyst files, manifest and dispatch observations byte for byte. The harness verifies every portable table against its digest.
- `sqlite` and `postgres` load each base and read every typed row back in key order. They check the catalog, run the audit, execute the quick start and compare the kettle sales. The harness builds an archive containing four ordinary documentation files and one database payload. It checks the members, reopens or restores the payload in a fresh destination and compares both reports. PostgreSQL exports include only the warehouse schema and omit ownership and grants.
- `verify` rechecks all build and archive hashes, compares analyst metadata across variants, compares evidence across engines and runs all 100 published SQL examples against the restored pairs. The three gap checks 5.2, 5.9 and 8.6 can legitimately return no rows. Smoke runs also permit an empty result for 7.10, which looks for consecutive days without stock. Standard runs require successful historical calibration and at least 200 populated business tables for every case.

## Inspect and distribute

Wait for `maintainer/release-manifest.json`. A successful standard run names the release and lists the eight archive paths, checksums, engine versions and row counts. Share the selected archive from `analyst/` with the analyst. Keep the separate tutorial available for guided learning. The `work/` and `maintainer/` trees contain developer evidence, including discovery answers.

The maintainer package records the accepted input manifests and dispatch observations, initial and restored engine reports, ordered example result digests, and a source archive for offline generation. Compare canonical table and manifest digests across builds. Archive timestamps, PostgreSQL session guards and fresh database names can differ between runs.

## Troubleshooting

- **A destination exists.** Completed portable inputs can be rechecked. The engine steps require unused destinations. Target missing cases with the selectors. If an engine failed partway through a case, preserve the failed files for diagnosis and select a new root for a clean run.
- **A manifest or table checksum changed.** Check the preset, approved source content, generation code, market data and time zone rules. Use the matching maintainer source archive to reproduce an older input. A changed input requires a fresh build.
- **PostgreSQL cannot create a database or find a restored one.** Check the current server, client tool versions, libpq settings and role privileges. Verification needs access to the databases recorded in the restored reports. Passwords belong in normal libpq credential storage.
- **An example differs.** Run `python3 -m tools.simulation.examples --sqlite path/to/warehouse.sqlite --postgres-dsn 'dbname=alder_...'` with the paired restored destinations. Its report lists the first differing value for each failing example and the identifiers of empty results.
- **Calibration fails.** Inspect the market series, eligible comparable-store population and observed sales with the simulation audit. Smoke and custom traffic settings cannot qualify a standard release.
