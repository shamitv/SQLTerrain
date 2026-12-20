# SQLTerrain warehouse implementation plan

The [warehouse design brief](../../warehouse-design.md) traces Alder House’s history from 2002 through 2025 and the records that connect inventory, sales, fulfillment, and finance. [Release 1.2.0](../../../contract/v1.2/maintainer/release-handoff.md) remains the verified benchmark release on SQLite and PostgreSQL. The [2.0.0 simulation](../../../contract/v2/maintainer/README.md) is in development.

## Where to resume

The [simulation verification notes](../../../contract/v2/maintainer/verification.md#remaining-checks) distinguish completed trials from the checks still needed for release.

- [11.4 · Demand and supply](11-demand-and-supply/to-do.md) — Save and verify the complete 120-store history across all tables.
- [14.4 · Calibration and scale](14-calibration-and-scale/to-do.md) — Measure generation, loading, restore, and query costs for the full standard profile.
- [15.1–15.4 · Simulation release](15-simulation-release/to-do.md) — Repeat both full builds, then verify all eight indexed packages on fresh restores. Check business results, metadata, and analyst documentation on both engines.

## Phases and handoffs

Read Phases 01–06 in order to follow the warehouse from its first contract to the 1.2.0 release. Each phase has a plan, a checklist of tasks, and a status record with the evidence and next steps.

| Phase | Evidence needed to hand off |
| --- | --- |
| [01 · Logical contract](01-logical-contract/plan.md) | A versioned, portable schema and record contract specifies what analysts can inspect and what maintainers need to reproduce each dataset. |
| [02 · Reference dataset](02-reference-dataset/plan.md) | Repeatable, linked retail records support the fixed tutorial and a pair of shipment histories that can be reconciled against independent receipts. |
| [03 · History and data quality](03-history-and-data-quality/plan.md) | Row-level evidence distinguishes source conventions, duplicate joins, and feed gaps. One case establishes a total whose line-level allocation cannot be recovered. |
| [04 · Domain expansion](04-domain-expansion/plan.md) | Seven domains and at least 200 populated business tables in the full profile retain the discovery cases and ordinary comparison records used in the small profile. |
| [05 · Database loading](05-database-loading/plan.md) | Both engines preserve the records needed for discovery. Within each engine, both datasets expose identical schema and ordinary metadata. |
| [06 · Verification and release](06-verification-and-release/plan.md) | Checks on the loaded databases establish the competing readings and their consequences. An analyst-facing package can be distributed independently of the tutorials and maintainer evidence. |

## Simulation roadmap

Phases 07–15 use the 2.0.0 catalog. Phases 08, 09 and 10 share the contract from Phase 07. Their outputs meet in Phase 11. Each later phase builds on the preceding checks.

| Phase | Evidence needed to hand off |
| --- | --- |
| [07 · Versioned contract](07-versioned-contract/plan.md) | A replayable 1.2 baseline, the 2.0 catalog and hashed inputs. |
| [08 · Working example](08-working-example/plan.md) | One online purchase followed through a later return and processor confirmation. |
| [09 · Catalog and suppliers](09-catalog-and-suppliers/plan.md) | Reviewed creative inputs, dated variants, supplier terms, costs and substitutions. |
| [10 · Locations and people](10-locations-and-people/plan.md) | Northeast store sites, synthetic households and point-in-time order destinations. |
| [11 · Demand and supply](11-demand-and-supply/plan.md) | Seasonal visits, stock-aware orders and forecast-driven replenishment. |
| [12 · Operations and finance](12-operations-and-finance/plan.md) | Units and money reconciled independently at each operational step. |
| [13 · Historical evidence](13-historical-evidence/plan.md) | Original discovery cases and measurable source coverage throughout the simulation. |
| [14 · Calibration and scale](14-calibration-and-scale/plan.md) | Loaded-record measures, independent seeds, tolerances and profile resource estimates. |
| [15 · Simulation release](15-simulation-release/plan.md) | Repeat builds, [six verified secondary indexes](../../../contract/v2/database-types.md#secondary-indexes) on both engines, eight fresh restores and separate analyst and maintainer files. |

## What exploratory data analysis must resolve

Both datasets should support the same question. **How many units has the supplier reported shipping so far on this open order line, and how can receiving history substantiate that figure?** In a maintainer example, the feed reports 2 and then 3. The destination has yet to receive that line, and the ordered quantity permits either reading.

An analyst can investigate completed lines for the same source and period. Both readings fit single deliveries. On partial deliveries, event quantities summed per line agree with independent destination receipts in one dataset. In the other, the latest quantity per line agrees. Applying that finding to the open line yields **5** or **3** units reported shipped. The column name, type, keys, question, and ordinary documentation are identical. Keep this worked comparison in maintainer materials.

Also include a case with a different limit on what investigation can establish. When a till preserved the settled receipt total but lost the discount split between two items, demonstrate two allocations consistent with every visible record. An analyst can establish the receipt total and identify the missing evidence for either item’s net price.

The project verifies these properties on generated records. External teams choose their questions and evaluate their own systems. See the [repository instructions](../../../AGENTS.md) for how to add cases.

## Defaults for the first release

- Use a fixed historical window from 2002 through December 31, 2025 and a reference seed of `2002`. The small and full profiles share schema, historical rules, and worked examples. The full profile adds volume across the business. Generate both discovery variants for each profile and check each on SQLite and PostgreSQL. Changing the variant preserves the original chain’s documented till cutover.
- Keep the logical catalog and sample records portable. SQLite provides a local way to explore the warehouse, and PostgreSQL exercises the same definitions on a second engine.
- Count business tables by their distinct purpose and grain. For example, a purchase order line and a delivery receipt line answer different business questions. Export partitions, engine-specific copies, and temporary load tables do not count toward the target.

## After each work session

Update all three files in every phase touched by a work session, including partial work, failed checks, and changes to the plan. Keep the updates with the work they describe so the next contributor can resume from the repository.

1. Update `plan.md` with any change to scope, decisions, dependencies, or acceptance checks. If the approach still holds, add a brief dated review note naming the task and the assumption or handoff the work confirmed.
2. Update `to-do.md` against the task IDs in that phase. Check an item when its acceptance evidence exists. For partial or blocked work, leave it open and note the remaining action beside it.
3. Append a dated entry to `status.md` with the task IDs, work performed, evidence (a path, command and result, or review finding), blockers, and the next task. Set the current state to **Not started**, **In progress**, **Blocked**, or **Complete**. A phase is complete when its checklist and handoff checks pass.
4. If the work changes a downstream handoff, update the receiving phase’s documents in the same session. Update this index when a phase’s purpose, order, or handoff changes.
