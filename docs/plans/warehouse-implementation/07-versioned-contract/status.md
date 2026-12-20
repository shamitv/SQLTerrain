# Phase 07 status

Implementation state: Complete

[Plan](plan.md) · [Checklist](to-do.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

## 2026-12-20 · 07.1–07.3

The generator dispatches 2.0 explicitly and keeps 1.0 as its default. The new catalog adds eight tables and listing copy. The input manifest records settings, seed, variant, zone data and digests.

A fresh small v01 1.2.0 manifest matched the retained reference. The pilot loaded both engines and rejected duplicate keys, unknown references, changed inputs and overlapping dates. See `tests/test_simulation.py` and `tools/simulation/schema.py`.

Keep the old releases reproducible. Regenerate the catalog and recheck the manifest before changing any source rule. [Next phase](../08-working-example/plan.md)

## 2026-12-20 · 07.2

The [static review](../15-simulation-release/index-review.md) matched key columns and their order to the saved SQLite and PostgreSQL reports for both standard small variants. No catalog or handoff change was needed. Keep split shipments and partial deliveries possible in any later index design.

**2026-12-20 · 07.1–07.2** All 209 primary keys, two alternate keys and 279 foreign keys are unchanged. The [updated inventory](../15-simulation-release/index-coverage.md) confirms 65 complete child prefixes including the two new order-line lookups. Recheck standard database metadata in Phase 15.
