# Phase 02 checklist

[Plan](plan.md) · [Status](status.md)

- [x] **02.1** Implement the generator entry point against the [accepted Phase 01 contract](../../../../contract/v1/maintainer/handoff.md). The [build guide](../../../../contract/v1/maintainer/reference-build.md) gives commands for either profile and variant.
- [x] **02.2** Generate stable, related records for both profiles, including independent destination receipts, partner dispatch updates, split deliveries, and ordinary controls. Both profiles passed record, stock, and shipment reconciliation.
- [x] **02.3** Preserve the named kettle and loyalty witnesses, store-wide gap, and tender and tax evidence. Both profiles retain two possible discount allocations for the same settled legacy basket.
- [x] **02.4** Write ordered table files to staging, validate them, and publish the bundle with its counts and digests. Both small builds passed the end-to-end publication check.
- [x] **02.5** Compare same-seed runs and analyst files for both profiles. The different-seed and interrupted-publication tests passed, including a byte-identical small retry.
- [x] **02.6** Verify keys, inventory, refunds, shipment grain, both partner readings, and the ambiguous discount from emitted files. Pass the recipes, results, and witness identifiers to [Phase 03](../../../../contract/v1/maintainer/reference-handoff.md).

**2026-12-20 · 02.1–02.4** Version routing reuses protected events and the disk spool. The old batch size and defaults remain in force. A fresh 1.2.0 small v01 build reproduced its manifest. The pilot repeated with seven-row batches after interruption. Continue the new work in [Phase 08](../08-working-example/status.md).
