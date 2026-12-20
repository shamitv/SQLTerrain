# Phase 01 · Define the logical warehouse

A maintainer should be able to answer two questions about any proposed table before writing a generator. What business event or state does one row represent? How should a reader interpret that row for its source and date?

[Checklist](to-do.md) · [Status](status.md) · [Roadmap and work-update instructions](../README.md)

## Work and deliverables

1. **Map the business history.** Use the [warehouse design brief](../../../warehouse-design.md) to map all four eras across sales, customers, products, suppliers, inventory, fulfillment, and finance. Identify each subject’s source, period of coverage, grain, and joins to neighboring subjects. Give the first connected purchase-to-posting example concrete table definitions and identify separately the broader subject areas that Phase 04 will expand.
2. **Define a versioned logical catalog.** Use JSON to describe tables, ordered columns, logical types, nullability, keys, and relationships. Include the business grain, source-scoped natural keys and dates of coverage. Keep the dated measure rules used for generation in the maintainer contract. For the original chain, capture the June 1, 2016 change in `line_amount` and keep the rule scoped to store sales. Distinguish trading dates, timestamps, and accounting periods.
3. **Define portable records.** Specify a UTF-8 JSON Lines file per table. Use JSON null for unknown values, fixed-scale decimal strings for exact amounts, ISO calendar dates for local trading dates, and UTC timestamps for instants. Define row order by table key, field order by catalog column, and the byte encoding for escaping, whitespace, and line endings. Provide a small file and its expected digest so both loaders can reproduce it from queried rows. A release manifest identifies the catalog and generator versions, profile, seed, coverage dates, and the path, row count, and SHA-256 digest of every table file.
4. **Fix the generation inputs.** The initial release covers January 1, 2002 through December 31, 2025 inclusive. Use seed `2002` for acceptance runs. Both `small` and `full` cover the same eras and preserve the worked examples. Scale the number of entities and events. Publish the population settings, coverage windows, and minimum sample cases for each profile so a later release can reproduce it.

For the volume settings, model store openings, seasonal sales peaks, and the web channel’s growth. Link transaction counts to active stores, assortments, and customers so a change in volume still produces plausible buying, stock, and sales histories.

## What the analyst can discover

Define the analyst input as a loaded warehouse with normal schema introspection and ordinary documentation of terms, source systems, identifiers, dates, and units. For example, describe a shipment row as a partner’s quantity update for an order line. The maintainer contract also records which partner used which quantity convention in a given period, how it was generated, and where to find witnesses. Keep those findings, worked tutorials, and build manifests in separate maintainer or teaching materials. Use the analyst catalog to render database metadata and documentation, including comments and views.

Specify a pair of reproducible realizations. Record an opaque variant identifier in the maintainer build manifest, independently of profile and seed. Use the first realization as the default. The pair uses the same business question, the same analyst documentation, and on each database engine the same schema. Preserve the store 17 tutorial in both. In the selected partner and period, summing shipment updates must reconcile to destination receipts in one realization and the latest update per order line must reconcile in the other. For each discovery case, document competing interpretations, an ordinary control, and the independently recorded evidence an analyst could use. When evidence is genuinely insufficient, specify two explanations consistent with all surviving rows.

Use that partner convention to answer a question about a line still in transit. Its two quantity updates can be identical across realizations while the shipped-to-date quantity differs. Include completed peer lines with destination receipts so the analyst can determine which reading applies before the open line’s own receipt is available.

## Completion evidence

Validate a hand-authored example catalog and records against the contract. Demonstrate that duplicate qualified keys and undeclared column types fail validation, and that the same local customer number from two different sources passes. Round-trip a decimal amount, a null discount, and a local trading date with their meaning intact. Review the source and date rules against the brief. Hand the accepted contract, examples, and profile definitions to [Phase 02](../02-reference-dataset/plan.md).

Check the pair’s proposed analyst catalog and ordinary docs for equality and inspect them for scenario disclosures. Show with example shipment and receipt rows how one interpretation fits each realization. Pass Phase 02 the common analyst contract and the separate maintainer specifications for both realizations.

## Readiness review

**2026-12-04 · 01.1–01.5.** The [warehouse design brief](../../../warehouse-design.md) supplies the history and examples needed to start 01.1. Use the [Phase 02 plan](../02-reference-dataset/plan.md) to scope the first slice, including partner shipment updates, independent destination receipts, and the tender and tax records for sales reconciliation. Define key comparison and value encoding in 01.3 so the [Phase 05 loaders](../05-database-loading/plan.md) can reproduce the fixture’s digest from queried rows. Phase 02 starts after 01.5 verifies and hands over the contract.

## Implementation records

**2026-12-04 · 01.1.** The [business history](../../../../contract/v1/business-history.md) maps all four eras and seven domains to the first catalog slice. Lot-linked stock movements connect the tutorial receipt, sale, and return. Independent destination receipts and basket settlements reconcile at order-line and receipt grains, respectively.

**2026-12-04 · 01.2.** Publish the shared [analyst catalog and guide](../../../../contract/v1/analyst/README.md) and the separate [maintainer rules](../../../../contract/v1/maintainer/rules.md). The 33-table slice includes source-qualified receipt, item and account keys, linked inventory and accounting evidence, and independently keyed partner messages and destination receipts.

**2026-12-04 · 01.3.** The [portable record contract](../../../../contract/v1/portable-records.md) defines exact bytes, typed key comparison, the manifest, and the fixed-digest fixture. The Python validator checks types, key order and uniqueness, declared references, counts, and checksums.

**2026-12-04 · 01.4.** The [population recipe](../../../../contract/v1/maintainer/profiles.json) and [generation notes](../../../../contract/v1/maintainer/generation.md) fix both profiles, stable seed and variant inputs, store cohorts, seasonal demand, web adoption, and minimum reserved examples.

**2026-12-04 · 01.5.** The [handoff](../../../../contract/v1/maintainer/handoff.md) records the verification commands, exact fixture witnesses, analyst-package comparison, and paired shipment findings. Phase 02 can use the accepted v1 contract and recipe for its generator entry point.

**2026-12-20 · 01.2–01.4** The separate 2.0 catalog and manifest extend the contract. The 1.x catalog files and old manifest fields stay intact. The catalog renderer passes its check and the compatibility suite accepts the original fixtures. Continue the new work in [Phase 07](../07-versioned-contract/status.md).
