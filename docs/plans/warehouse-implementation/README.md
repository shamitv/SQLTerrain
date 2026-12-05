# Alder House warehouse implementation plan

Build one present-day warehouse whose contents reflect how Alder House operated from 2002 onward. An analyst should be able to trace a purchase through inventory, sales, fulfillment, and finance, even where the systems disagree. The [warehouse design brief](../../warehouse-design.md) defines the retailer’s history and the examples the implementation must reproduce.

## Phases and handoffs

Start with Phase 01. Each phase uses the previous phase’s verified outputs. The plan in each directory describes the work, the to-do list breaks it into tasks, and the status record identifies where to resume.

| Phase | Evidence needed to hand off |
| --- | --- |
| [01 · Logical contract](01-logical-contract/plan.md) | A versioned, portable schema and record contract specifies what analysts can inspect and what maintainers need to reproduce each dataset. |
| [02 · Reference dataset](02-reference-dataset/plan.md) | Repeatable, linked retail records support the fixed tutorial and a pair of shipment histories that can be reconciled against independent receipts. |
| [03 · History and data quality](03-history-and-data-quality/plan.md) | Row-level evidence distinguishes source conventions, duplicate joins, and feed gaps. One case establishes a total whose line-level allocation cannot be recovered. |
| [04 · Domain expansion](04-domain-expansion/plan.md) | Seven domains and at least 200 populated business tables in the full profile retain the discovery cases and ordinary comparison records used in the small profile. |
| [05 · Database loading](05-database-loading/plan.md) | Both engines preserve the records needed for discovery. Within each engine, both datasets expose identical schema and ordinary metadata. |
| [06 · Verification and release](06-verification-and-release/plan.md) | Checks on the loaded databases establish the competing readings and their consequences. An analyst-facing package can be distributed independently of the tutorials and maintainer evidence. |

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

Phase 04 completed its [expanded catalog and portable dataset handoff](../../../contract/v1.2/maintainer/expansion-handoff.md). Implementation resumes with the engine type mappings in [task 05.1](05-database-loading/to-do.md).
