# Phase 02 · Generate a connected reference dataset

Generate a small, reproducible sample that can be read directly from its portable files. Use it to prove how a purchased kettle moves through inventory, a sale, a return, and the accounts before expanding the warehouse.

[Checklist](to-do.md) · [Status](status.md) · [Roadmap and work-update instructions](../README.md)

## Work and deliverables

1. **Build the generator entry point.** Accept a catalog version, profile, seed, output directory, and the optional variant input under the [Phase 01 contract](../01-logical-contract/plan.md). Start with the small profile. Generate records from stable source and entity identities so retries and changes in iteration order reproduce the data. Reserve the named tutorial examples across seeds and variants.
2. **Create a coherent retail history.** Generate source systems, stores, SKUs, suppliers, and customer accounts. Create purchase order lines, goods receipts, and stock movements from shared business events. Follow a store sale through its lines, later return, refund, and ledger posting. Add an online order fulfilled in two shipments so the join preserves ordered units and revenue. Place each event inside its source’s coverage period.
3. **Prepare the worked examples for Phase 03.** Reserve store 17, its kettle SKU, and the member involved in the May 31 and June 1, 2016 sales. Retain price, discount, event time, store trading date, customer identity, and amounts posted, so Phase 03 can apply the historical rules and reproduce the observations in the brief.
4. **Emit and inspect one complete bundle.** Write records in stable key order and calculate manifest counts and digests from the files. Generate into a fresh staging directory and publish the bundle after validation, so an interrupted run leaves any prior successful output usable. Document the command and a worked trace through the portable files.

## Records for exploratory analysis

Choose a trading partner and period outside the tutorial. Generate multiple order lines with completed deliveries, some arriving in one shipment and some in partial shipments. Produce the partner messages from dispatch events. Produce destination receipt lines from the physical deliveries, independently of the values encoded in those messages. Preserve enough identifiers to check the order-line grain and the multiplicity of shipment and receipt joins.

Keep the completed deliveries fixed across the pair. For example, a line received in lots of three and five units has eight units received in both realizations. A partner could send quantities three and five, or three and eight. A single delivery fits both readings. Across split deliveries, compare the sum of updates and the latest update per line against the independently received units. Retain several ordinary lines, other partners or dates, and receipts in both profiles so the convention and its scope are discoverable beyond a single illustrative row.

For the same partner and period, include an order for at least five units still in transit at the reporting cutoff. Its partner feed shows two then three in both realizations, and the destination has yet to post a receipt. The shipped-to-date answer is five units under incremental reporting and three under cumulative reporting. A reader must establish the convention on completed peer lines to interpret this order. Keep expected results and witness keys with the maintainer records.

Provide comparable evidence for Phase 03’s sales cases. For discounted store receipts, retain the settled tender and tax records needed to reconcile merchandise totals. Include an older receipt with multiple eligible lines, missing line discounts and only a basket total. Ensure no downstream record reveals the lost allocation. Two different allocations must reconcile to the same surviving values so the uncertainty can be demonstrated from the data.

## Completion evidence

Generate the small profile twice from seed `2002` in fresh directories. Compare row counts, table-file digests, and manifest contents. A second seed should change ordinary synthetic rows while preserving the named examples. Independently check uniqueness and declared references, reconcile the kettle’s inventory movements and refund to the originating lines, and show that the two shipments fulfill one order without doubling revenue. Interrupt a run and retry it, then compare the final bundle with a clean run. Give Phase 03 the verified bundle and the identifiers needed to find the examples.

Repeat each small-profile realization from the same inputs. Compare the analyst catalog and docs for equality. Use only business records to sum receipt units by order line, try both readings of the partner messages, and record the discrepancy for the incorrect reading in each realization. Apply the supported reading to the in-transit line and check its shipped-to-date units against the maintainer’s dispatch history. Confirm that single deliveries reconcile either way and that the lost allocation remains indeterminate. Hand Phase 03 the maintainer evidence and both reproducible build recipes.

## Phase 01 handoff

**2026-12-04 · 02.1.** The [accepted v1 contract](../../../../contract/v1/maintainer/handoff.md) provides the shared catalog and guide, profile and variant recipes, reserved examples, and validator invocation. Use catalog version `1.0.0`, start with `small` at seed `2002`, and feed both reproducible variant inputs through the same entry point.

## Implementation records

**2026-12-04 · 02.1 and 02.4.** Phase 02 generates both profiles under the current 33-table contract. The [bundle writer](../../../../tools/reference_bundle.py) uses disposable disk-backed indexes for typed row order and independent key validation. Publication uses a fresh sibling directory and a final rename.

**2026-12-04 · 02.2 and 02.3.** The [retail generator](../../../../tools/reference_population.py) schedules one week at a time. It links supplier receipts to inventory lots, consumes those lots in sale and dispatch order, and records returns and finance postings. A fixed panel of four small-profile or eight full-profile assortment items per store supports sampled closing balances.

**2026-12-04 · 02.1–02.4.** The [reference build commands](../../../../contract/v1/maintainer/reference-build.md) publish both profiles and both variants against v1. Reserved rows come from the Phase 01 witnesses. Seeded delivery peers supplement those rows, with the physical dispatch evidence kept outside the shared analyst package.

**2026-12-04 · 02.5 and 02.6.** The [reference verifier](../../../../tools/verify_reference.py) reads published files, compares repeated manifests and analyst materials, and reconciles split receipts, shipment allocations, tenders, stock observations, refunds, and ledger records. Verification includes the observed-zero and missed-feed controls and the two valid discount allocations.

**2026-12-04 · 02.3 and 02.6.** The June 2, 2016 outage applies to the whole store 17 nightly feed. The generator suppresses the ordinary panel observations as well as the kettle close. The verifier reconciles the retained observations to signed stock movements and verifies monthly counts independently.

**2026-12-04 · 02.2–02.6.** The [Phase 03 handoff](../../../../contract/v1/maintainer/reference-handoff.md) records the accepted small and full pairs under v1, all repeat checks, the stock-feed correction, and the observed reconciliation at business grain. Phase 03 can use the verified small pair to build its dated scenario register.

**2026-12-20 · 02.1–02.4** Version routing reuses protected events and the disk spool. The old batch size and defaults remain in force. A fresh 1.2.0 small v01 build reproduced its manifest. The pilot repeated with seven-row batches after interruption. Continue the new work in [Phase 08](../08-working-example/status.md).
