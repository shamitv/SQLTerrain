# Phase 5 database handoff to Phase 6

Both variants of each accepted `1.2.0` bundle passed on SQLite 3.45.1 and PostgreSQL 16.15. Every database matched its input manifest's count and canonical SHA-256 for all 201 tables. The four within-engine, within-profile metadata comparisons passed. Each database preserves 200 business tables, the shared source directory, two alternate unique keys, and 269 foreign keys.

## Verified databases

| Bundle | Rows per database | SQLite file under `build/database/sqlite/` | PostgreSQL database |
| --- | ---: | --- | --- |
| Small v01 | 1,212,456 | `small-v01.sqlite` | `alder_small_a` |
| Small v02 | 1,212,456 | `small-v02.sqlite` | `alder_small_b` |
| Full v01 | 36,506,316 | `full-v01.sqlite` | `alder_full_a` |
| Full v02 | 36,506,316 | `full-v02.sqlite` | `alder_full_b` |

PostgreSQL uses the same `warehouse` schema in four databases in the project-local cluster. The [load guide](database-loading.md) has the socket, restart command, loader commands, and read-only verification command. The retained inputs are the [four Phase 4 bundles](expansion-handoff.md).

## Verification records

The ignored directory `build/database/checks/` contains eight engine/profile/variant JSON reports, each with its engine version, canonical counts and digests, source manifest hash, and live metadata inventory. The `manifests/` subdirectory holds the four original manifests. The `pairs.json` file records the four metadata comparisons and common ordinary document hashes. The `load-commands.txt` and per-load logs record the commands and runs. The `unit-tests.log` records 32 passing tests with the PostgreSQL control enabled.

Both engines passed a SIGTERM after the first inserted row of a disposable load, a retry that reproduced all six expected rows, an occupied-destination check, a corrupt input rejection that identified `sample.jsonl`, and a readback failure naming the first changed key. The fixtures also preserved empty text, SQL null, Unicode key identity, signed 64-bit limits, precision 18/19/38 decimals, and the distinction between a local trading date and a microsecond UTC instant.

The analyst catalog and ordinary README match across all four bundles. The common [physical type guide](../database-types.md) belongs with the [ordinary analyst documentation](../analyst/README.md) when preparing the release. The live inventories contain the expected tables, columns, constraints, and supporting indexes. Views, user triggers, and engine comments are absent. The common descriptions, identifiers, and metadata were reviewed for maintainer-only case keys and worked answers.

Begin Phase 6 at **06.1** with repeat generation. Use these eight databases for the independent business queries and parity repeat in **06.2**. Keep the load reports, source manifests, and case evidence with the maintainer materials.
