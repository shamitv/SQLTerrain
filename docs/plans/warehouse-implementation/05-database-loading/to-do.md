# Phase 05 checklist

- [x] **05.1** Specify mappings for both engines using the [accepted `1.2.0` catalog and bundles](../../../../contract/v1.2/maintainer/expansion-handoff.md). Cover types, precision, constraints, historical exceptions, and values at the bounds of each mapping.
- [x] **05.2** Implement dialect rendering, input-manifest verification, and streaming loads from the same generated package. Limit published metadata to the analyst-facing catalog defined in phase 01.
- [x] **05.3** Implement fresh-destination handling. Test an interruption, a corrected retry, and an attempted load into an occupied destination.
- [x] **05.4** Compare normalized readbacks to their source manifests for all eight loads. Test a damaged input and capture the diagnostic.
- [x] **05.5** Document load commands and type conversions. Compare each pair’s analyst-visible metadata within each engine and inspect shared comments, views, and docs for disclosed solutions. Hand off the databases and retain the manifests and comparison results for maintainers.

See the [plan](./plan.md) and [status](./status.md).

The [database handoff](../../../../contract/v1.2/maintainer/database-handoff.md) records the evidence for 05.1–05.5.

The release review for **05.5** selected an unrelated example amount for the ordinary type guide. Phase 6 records the new documentation hash with its paired checks.

**2026-12-20 · 05.2–05.5** The existing streaming loader accepts both catalog generations. The 2.0 audit runs separately on the same snapshot. The eight preview loads and their fresh restores passed canonical readback on SQLite and PostgreSQL. Continue the new work in [Phase 15](../15-simulation-release/status.md).

**2026-12-20 · 05.2, 05.4–05.5** Both engines passed the [load and drift tests](../../../../tests/test_sim_indexes.py) for 1.2.0 and 2.0.0. Carry standard 2.0 database checks in Phase 15.
