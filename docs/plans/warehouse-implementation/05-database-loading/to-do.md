# Phase 05 checklist

- [ ] **05.1** Specify mappings for both engines using the [accepted `1.2.0` catalog and bundles](../../../../contract/v1.2/maintainer/expansion-handoff.md). Cover types, precision, constraints, historical exceptions, and values at the bounds of each mapping.
- [ ] **05.2** Implement dialect rendering, input-manifest verification, and streaming loads from the same generated package. Limit published metadata to the analyst-facing catalog defined in phase 01.
- [ ] **05.3** Implement fresh-destination handling. Test an interruption, a corrected retry, and an attempted load into an occupied destination.
- [ ] **05.4** Compare normalized readbacks to their source manifests for all eight loads. Test a damaged input and capture the diagnostic.
- [ ] **05.5** Document load commands and type conversions. Compare each pair’s analyst-visible metadata within each engine and inspect shared comments, views, and docs for disclosed solutions. Hand off the databases and retain the manifests and comparison results for maintainers.

See the [plan](./plan.md) and [status](./status.md).
