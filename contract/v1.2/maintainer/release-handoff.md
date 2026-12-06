# Alder House warehouse release 1.2.0

The local release is under `build/release/1.2.0`. Its source revision is `5f0819a3b14c66f078d109a5f829b1297b5ac389`. The catalog is `1.2.0`, the generator version is `phase04-1.2.0`, and the build uses seed `2002` for the January 1, 2002 through December 31, 2025 window. Each input was regenerated twice in fresh directories and matched the accepted manifest and every table hash.

## Deliverables

| Directory | Contents |
| --- | --- |
| `analyst/` | Eight engine-specific archives. Each includes one database snapshot, an ordinary quick start, the catalog, the data guide, and the type reference. |
| `tutorial/` | The standalone kettle walkthrough and its SQL. |
| `maintainer/` | Archive hashes and locations, readback and case evidence, source manifests, dispatch observations, portable reconciliation reports, the source archive, and the release recipe. |

Each SQLite file or PostgreSQL restore has 201 populated tables, including 200 business tables. Each small database contains 1,212,456 rows and each full database contains 36,506,316 rows. The versions verified were SQLite 3.45.1 and PostgreSQL 16.15. The PostgreSQL archive includes a plain schema-scoped SQL dump for a fresh UTF-8 database. The release build and replay commands are in the [maintainer guide](release-build.md).

## Acceptance

- All retained databases and clean archive destinations matched the 201 per-table row counts and digests. The four within-engine pairs matched in live metadata and ordinary documentation. The paired PostgreSQL SQL exports matched outside their COPY data and restore session guards.
- Independent business SQL produced matching observations and conclusions on both engines. The shipment readings for the open line were 5 and 3, with the wrong readings producing signed discrepancies of −9 and +9 units across four completed split lines. The regional feed overlap overstated sales by $1,127.00 in small and $12,307.50 in full. The $85.00 basket still permits both documented line allocations.
- The quick start ran against all eight archive destinations. The tutorial generated and loaded a separate small SQLite database, returning 9,000 cents for both kettle sales. All 34 tests passed with PostgreSQL control checks enabled.

The local release manifest at `build/release/1.2.0/maintainer/release-manifest.json` records the SHA-256 of each archive and of the maintainer source archive. Regeneration preserves the canonical records. Archive timestamps and PostgreSQL restore session guards can change the bytes of a later archive build.
