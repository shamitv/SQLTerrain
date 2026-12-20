# Phase 05 · Load SQLite and PostgreSQL

Give an analyst the same warehouse in a SQLite file or a PostgreSQL database. For each profile and realization, both loaders consume the same versioned JSON catalog, manifest, and UTF-8 JSON Lines from phase 04.

## Work order

1. Map logical types and declared constraints to each engine. Keep source keys intact. Preserve nulls, empty text, local trading dates, and timestamp precision. Use PostgreSQL exact numerics for decimals. On SQLite, use scaled integers for decimals whose declared precision fits and canonical text for wider decimals. Document the scale and query conversions for each representation.
2. Render the catalog into each dialect. Check the manifest version and verify the files against their checksums before loading. Stream rows in dependency order and check enforceable keys and references, preserving the historical exceptions specified in the catalog.
3. Load into a fresh destination and expose it on successful validation. Use a temporary sibling file for SQLite and a transaction for a new PostgreSQL schema. On a failed load, discard the temporary output or roll back the transaction. A retry against the same destination must succeed after the failure is corrected. Refuse to overwrite an existing warehouse.
4. Read back every table from both engines. Decode physical values to the catalog’s logical types, reproduce its canonical row and field order, and compare per-table counts and checksums to the input manifest. Record the first divergent table and key on mismatch.
5. Inspect each database as an analyst would receive it. Within each engine, compare the pair’s table and column definitions, keys, constraints, view bodies, comments, and other exposed metadata. Both realizations must expose identical definitions and the same ordinary documentation. Review that common material for clues that give away either realization’s rule or case keys. Preserve real source names, foreign keys, dates, and independent receipt records needed to investigate the data. Keep the generator’s rule catalog and verification outputs in maintainer materials.

## Acceptance and handoff

Load both realizations of each profile on both engines, yielding eight loads. Save each load’s manifest, engine version, row parity report, and analyst-visible metadata inventory. Interrupt a load mid-table, retry it, and verify the results contain each expected row once. Exercise a corrupt input file and confirm the loader identifies it. Hand phase 06 the eight verified databases, ordinary documentation, load commands, and type mappings, with the metadata comparison and verification records in the maintainer handoff.

Track [work items](./to-do.md) and [status](./status.md) using the [after-work update procedure](../README.md).

## Phase 04 handoff

**2026-12-05 · 05.1.** Consume the four accepted `1.2.0` [portable bundles](../../../../contract/v1.2/maintainer/expansion-handoff.md). Each contains 201 relations, including the shared source directory, with a parent-first order across 269 foreign keys. The manifests, ordinary analyst package, and separate maintainer evidence are available for the eight planned loads.

## Implementation review

**2026-12-06 · 05.1–05.4.** The four accepted manifests remain the input to both engines. The physical mappings use SQLite strict tables and PostgreSQL exact numerics, with a shared ordinary type guide. PostgreSQL uses a local socket and one database per bundle so the analyst schema has a common name. Each fresh load verifies readback before publication. See the [load guide](../../../../contract/v1.2/maintainer/database-loading.md).

**2026-12-06 · 05.4–05.5.** All eight loads passed canonical readback, and the four within-engine comparisons passed. The [Phase 6 handoff](../../../../contract/v1.2/maintainer/database-handoff.md) records the verified locations, commands, and evidence.

**2026-12-06 · 05.5 release review.** Phase 6 changed the illustrative amount in the ordinary type guide to keep it independent of the tutorial. The type mappings, schema, and database handoff apply to the release readbacks.

**2026-12-20 · 05.2–05.5** The existing streaming loader accepts both catalog generations. The 2.0 audit runs separately on the same snapshot. The eight preview loads and their fresh restores passed canonical readback on SQLite and PostgreSQL. Continue the new work in [Phase 15](../15-simulation-release/status.md).

**2026-12-20 · 05.2, 05.4–05.5** Build the [six indexes](../../../../contract/v2/database-types.md#secondary-indexes) inside the 2.0.0 load transaction after all inserts. Check them before canonical readback. Keep the 1.2.0 physical mapping unchanged.
