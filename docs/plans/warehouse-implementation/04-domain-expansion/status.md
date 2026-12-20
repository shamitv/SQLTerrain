# Phase 04 status

Implementation state: Complete

**Prerequisite.** Phase 03 delivered both verified history pairs, the `1.1.0` catalog, and the [scenario register and evidence](../../../../contract/v1.1/maintainer/history-handoff.md).

**Next action.** Start **05.1** with the [accepted portable catalog and bundles](../../../../contract/v1.2/maintainer/expansion-handoff.md).

**Blockers.** No additional blocker is known.

## Work log

- **2026-12-03** — Wrote the [phase plan](./plan.md) and [checklist](./to-do.md), including the populated-table count and cross-domain reconciliations. All implementation items remain open.
- **2026-12-03** — Reviewed 04.3–04.6 in the [plan](./plan.md) and [checklist](./to-do.md). The revised handoff requires source-scoped key and join counts, evidence for both shipment conventions in each profile, and a fresh check that finance detail leaves lost line discounts unresolved. Implementation awaits phase 03. Next item is 04.1.
- **2026-12-03** — Extended 04.3 to cover table selection during a parallel sales-feed migration. Its evidence will be the receipts unique to each feed, their intersection, and a tender reconciliation. Next item is 04.1 after phase 03.
- **2026-12-05** — Received the [Phase 03 handoff](../../../../contract/v1.1/maintainer/history-handoff.md) for 04.1. It includes the verified small and full pairs, exact scenario keys, and reconciliation reports. Start the domain inventory and retain the registered cases across waves.
- **2026-12-05** — 04.1 defined 163 additions to the 37 historical business tables and retained the shared source directory. The `1.2.0` catalog and [inventory](../../../../contract/v1.2/maintainer/inventory.md) define the table grains and preserve the 38 historical definitions. Generate the waves next.
- **2026-12-05** — 04.2 implemented merchandise, supplier, and stock management relationships using indexed access to staged base rows. The small smoke build emitted the split invoice and both receipt matches. Verify the receipts and stock corrections on the accepted bundles.
- **2026-12-05** — 04.3 emitted ordinary price and customer links and two regional extracts. The small smoke build found 11 file-only lines, an 11-line intersection, and nine stream-only lines by issuing receipt key. Reconcile both profiles against tender and tax records next.
- **2026-12-05** — 04.4 and 04.5 wired both profiles into the `1.2.0` build. The smoke pair populated all 201 relations, including the shared source directory. Fresh final small, small-repeat, and full builds are underway. Reconcile the emitted records and check analyst package equality.
- **2026-12-05** — 04.2–04.6 passed the final small pair and same-seed repeats. Both runs contain 1,212,456 rows. The audit checked 32 invoice lines and 32 priced lines, reconciled $3,540.00 of regional sales with $1,127.00 of duplicate reporting exposure, reproduced $300.00 versus $150.00 at shipment and order-line grains, and retained the 5-versus-3 result. All 29 tests passed. Finish the full runs and hand off to Phase 05.
- **2026-12-05** — 04.6 reran the small report with exact key matching at field boundaries and obtained identical bytes. Added a regression check for numeric keys. Fresh `1.0.0` and `1.1.0` small invocations matched their earlier accepted manifests and packages. All 30 tests passed. The full pair continues through the new build.
- **2026-12-05** — 04.6 checked a parent-first load order for 201 relations across 269 foreign keys and confirmed all five existing journal account codes join to the new chart. The small reports include these checks. Wait for the full bundles to publish and run the same report.
- **2026-12-05** — 04.2–04.6 accepted both full variants after rebuilding from seed, validating the portable files, and reconciling all three waves. Each has 36,506,316 rows and 200 populated business tables. The full regional pair reconciles to $37,288.50 after deduplication, with $12,307.50 of append overstatement. Both profiles retained all seven exceptions and 5 versus 3 shipped units. All 30 tests passed. [Phase 05 handoff](../../../../contract/v1.2/maintainer/expansion-handoff.md).

**2026-12-20 · 04.1–04.6** The 1.2 inventory remains a historical release check. The separate simulation uses dated operational producers and the shared regional migration. The 2.0 previews populated 208 business tables plus source systems. Both variants retained overlapping regional records. Continue the new work in [Phase 11](../11-demand-and-supply/status.md).
