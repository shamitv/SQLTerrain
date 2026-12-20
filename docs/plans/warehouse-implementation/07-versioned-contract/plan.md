# Phase 07 · Versioned contract

[Checklist](to-do.md) · [Status](status.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

**07.1 Preserve earlier builds.** Record the 1.2.0 reference manifests, tutorial results, scenario register and database checks. Add an explicit catalog version and generation recipe in `tools/generate_warehouse.py`. Keep older versions and their defaults reproducible.

**07.2 Define what one row means.** Extend the catalog for location and address history, order destinations, dated ranges and prices, and payment evidence where missing. Specify physical keys, relationships, money precision, local trading dates, UTC instants and effective periods that include the start and exclude the end. Describe which sources capture each fact and when.

**07.3 Lock the inputs.** Version the manifest and validators together. Record the generator, seed, resolved scale, variant, calendar, time zone data, content files, statistical series and checksums. Keep model prompts, simulation state and reconciliation evidence in maintainer materials. The approved files must support an offline build. Define the target measures and acquire dated public inputs now so demand and pricing can use them before final calibration.

**Handoff check.** Rebuild the legacy reference without a change in canonical records. Validate the new schema on both engines. Detect duplicate keys, invalid references, overlapping effective periods and changed inputs in deliberate failure tests. Establish protected identifiers and periods for the tutorial and discovery cases.

## Review on 2026-12-20

**07.1–07.3** The generator dispatches 2.0 explicitly and keeps 1.0 as its default. The new catalog adds eight tables and listing copy. The input manifest records settings, seed, variant, zone data and digests.

A replayable 1.2 baseline, the 2.0 catalog and hashed inputs. [Next phase](../08-working-example/plan.md)

**2026-12-20 · 07.2** The [2.0 key inventory](../15-simulation-release/index-coverage.md) confirms that all 279 foreign keys target primary keys. Keep the existing grain and uniqueness rules. Consider any additional lookup indexes separately in Phase 15.

**2026-12-20 · 07.1–07.2** Keep secondary indexes in the [physical mapping](../../../../tools/warehouse_sql.py#L21). All six are nonunique so a single order line can still have several receipts or shipments. The logical catalog and generator inputs stay unchanged.
