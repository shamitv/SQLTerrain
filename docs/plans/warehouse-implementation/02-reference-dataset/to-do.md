# Phase 02 checklist

[Plan](plan.md) · [Status](status.md)

- [x] **02.1** Implement the generator entry point against the [accepted Phase 01 contract](../../../../contract/v1/maintainer/handoff.md). The [build guide](../../../../contract/v1/maintainer/reference-build.md) gives commands for either profile and variant.
- [x] **02.2** Generate stable, related records for both profiles, including independent destination receipts, partner dispatch updates, split deliveries, and ordinary controls. Both profiles passed record, stock, and shipment reconciliation.
- [x] **02.3** Preserve the named kettle and loyalty witnesses, store-wide gap, and tender and tax evidence. Both profiles retain two possible discount allocations for the same settled legacy basket.
- [x] **02.4** Write ordered table files to staging, validate them, and publish the bundle with its counts and digests. Both small builds passed the end-to-end publication check.
- [x] **02.5** Compare same-seed runs and analyst files for both profiles. The different-seed and interrupted-publication tests passed, including a byte-identical small retry.
- [x] **02.6** Verify keys, inventory, refunds, shipment grain, both partner readings, and the ambiguous discount from emitted files. Pass the recipes, results, and witness identifiers to [Phase 03](../../../../contract/v1/maintainer/reference-handoff.md).
