# Phase 04 · Expand to hundreds of populated business tables

Expand phase 03’s reference dataset into a connected retailer-wide warehouse. The full profile must populate at least 200 distinct business tables across sales, customers, products, suppliers, inventory, fulfillment, and finance. The small profile uses the same logical schema with fewer records.

## Build in business order

| Wave | Tables to develop from the business process | Proof that the records belong together |
| --- | --- | --- |
| Merchandise and supply | Product variants, assortments, supplier items and costs, purchase orders and revisions, inbound shipments, receiving lines, stock movements, counts, and adjustments. | Follow a split supplier delivery through its receiving lines to the SKU movements and supplier invoice. Reconcile ordered, received, and open quantities for the example. |
| Selling and customer history | Price books, promotions, loyalty accounts and tiers, store receipts, web order lines, tenders, and source-key mappings. | Given a sold SKU, resolve the product, price, selling channel, and identifiable customer at sale time. The original till cutover and the acquired-chain collision still yield the phase 03 answers. |
| Fulfillment and finance | Reservations, shipment allocations, packages, pickups, returns, refunds, settlements, journal lines, and accounting periods. | Trace a split web order through shipment allocations without duplicating sale revenue. Follow a returned line through its refund to the posting period. |

First prepare a table inventory grouped by primary domain and business process. For each entry, identify its purpose, grain or key, source era, and the report or join that uses it. Extend this inventory into the logical catalog and generation rules wave by wave. Reuse shared keys across waves, retaining original source keys for historical reconciliation. Record the expected volumes and a fixed-seed sample case for each process. Generate reference records before dependent transactions.

## Preserve the evidence as the warehouse grows

- Profile keys at each candidate grain. For example, the same local order or customer identifier can belong to two sources. Count distinct accounts by source plus local identifier and inspect rows for collisions. For split order lines, measure row counts and line-revenue totals before and after joining shipment events and receipt details. A direct join must inflate at least one observable amount. Aggregate each side to its business grain and reconcile it to the original line.
- Give acquired stores a period of parallel sales reporting during a migration. Keep receipt-line extracts from both feeds, with weeks present in just one and a window where both carry the same sales. Each feed preserves the issuing store, till, trading day, receipt, and line identifiers. An analyst deciding which tables cover the period can profile those business keys, measure the intersection, and reconcile the combined sales once to independent tender totals. Neither table alone covers the requested period, and appending both counts the overlap twice.
- Populate multiple ordinary observations on both sides of each discovery case in the small and full profiles. Group the diagnostics by source and time window so a dominant channel in the full profile cannot mask a smaller feed with different behavior. On completed partner lines use partial shipments and independent destination receipts to infer the reporting convention. Apply it to the in-transit line in both realizations. Adding domains must preserve its identical dispatch observations and the 5-versus-3 finding.
- Repeat the acquired-till reconciliation after adding tenders, refunds, and postings. Check that a clean receipt’s tax-adjusted tender total supports the inferred reading on discounted sales. For the lost-discount case, trace every new join available to the analyst. Verify that both line allocations still fit the expanded warehouse. Keep the exact keys, findings, and worked queries in the maintainer handoff.

## Acceptance and handoff

- Derive a coverage report from the catalog and generated rows. Count each distinct, populated business table once under its primary domain and report the seven subtotals and their sum. The full-profile sum must be at least 200. Views, engine replicas, empty shells, partitions, and generator or load bookkeeping contribute zero to this count.
- Compare logical table definitions across both profiles. Exercise every business process with linked small-profile sample records and preserve all named historical cases. In the full run, validate declared grains, relationships, and era coverage against the catalog, accounting for the specific exceptions registered in phase 03.
- Run the three wave reconciliations and phase 03 scenario checks for each realization in both profiles. Confirm each pair exposes identical analyst schema and ordinary documentation. Give phase 05 the catalog version, generated records, coverage report, and maintainer evidence showing the cardinalities, competing results, and scope of each finding.

Track the work in the [checklist](./to-do.md) and [status record](./status.md). Follow the [update procedure](../README.md) after each work session.

## Phase 03 handoff

**2026-12-05 · 04.1.** Start from the [38-table history baseline and case register](../../../../contract/v1.1/maintainer/history-handoff.md). Both profile pairs are verified. Preserve the intake and logical message grains, the independent receiving and settlement evidence, and the two possible allocations of the older basket discount as the inventory expands.

## Implementation records

**2026-12-05 · 04.1.** The [expansion inventory](../../../../contract/v1.2/maintainer/inventory.md) describes 200 business relations across the seven domains and one common source directory. The additive `1.2.0` catalog preserves all 38 historical table definitions. Each acceptance bundle regenerates the baseline from seed before adding its expanded records.

**2026-12-05 · 04.2.** The merchandise and supply wave draws ordinary cases from four retail eras. Indexed reads of the staged history connect selected till items to their real lots, receiving, and order lines. The August split-order witness uses its independently signed receipts and invoice matches.

**2026-12-05 · 04.3.** Selling and account records retain qualified receipt and customer keys and the sale-time product and price. The regional sales files and stream have different physical grains and overlapping coverage. Independent tenders and taxes supply the reconciliation.

**2026-12-05 · 04.4 and 04.5.** The final wave emits allocation, package, collection, return, payable, and settlement relationships. The [build guide](../../../../contract/v1.2/maintainer/expansion-build.md) gives the fresh-output commands. Use the existing canonical spool and portable checks for the entire expanded bundle.

**2026-12-05 · 04.2–04.6.** The [expansion verifier](../../../../tools/verify_expansion.py) derives population counts from the manifests and reads the added tables for era and business checks. It compares the issuing receipt-line keys across the file and stream, recalculates tenders and taxes, verifies shipments and refunds, and runs the inherited history checks. When the accepted Phase 03 manifests are available, compare the freshly generated tables by digest and verify the two added source rows independently.

**2026-12-05 · 04.6.** Match selected evidence through exact canonical key prefixes at a field boundary. The regenerated small verification report is unchanged. Fresh invocations of the legacy catalog versions reproduced their accepted small manifests and analyst materials.

**2026-12-05 · 04.6.** Check the catalog's parent-first load order as part of the coverage report. Reconcile historical journal account codes to the expanded chart by business key while preserving the historical journal schema.

**2026-12-05 · 04.2–04.6.** Both profile pairs passed portable validation and all wave and historical reconciliations. Each full variant has 200 populated business tables and 36,506,316 rows. The [Phase 05 handoff](../../../../contract/v1.2/maintainer/expansion-handoff.md) records the accepted bundle paths, coverage, witness scope, and reconciliation evidence.

**2026-12-20 · 04.1–04.6** The 1.2 inventory remains a historical release check. The separate simulation uses dated operational producers and the shared regional migration. The 2.0 previews populated 208 business tables plus source systems. Both variants retained overlapping regional records. Continue the new work in [Phase 11](../11-demand-and-supply/status.md).
