# Phase 02 checklist

[Plan](plan.md) · [Status](status.md)

- [x] **02.1** Implement the generator entry point against the [accepted Phase 01 contract](../../../../contract/v1/maintainer/handoff.md). The [build guide](../../../../contract/v1/maintainer/reference-build.md) gives commands for either profile and variant.
- [ ] **02.2** Generate stable identities and related purchasing, inventory, store sales, online fulfillment, returns, and finance records. Include partner dispatch updates, independent destination receipts, split deliveries, and ordinary controls. The ordinary weekly generator is available. Reconcile the emitted records before closing this item.
- [ ] **02.3** Preserve the named kettle and loyalty-member examples. Supply Phase 03 with settled tender and tax evidence, including an older multi-line sale whose lost discount allocation cannot be recovered from the records. The corrected small pair verifies the store-wide gap. Confirm it in the full pair.
- [x] **02.4** Write ordered table files to staging, validate them, and publish the bundle with its counts and digests. Both small builds passed the end-to-end publication check.
- [ ] **02.5** Compare repeated same-seed runs of each realization and a different-seed run. Compare the pair’s analyst catalog and documentation. Both small repeats, the changed seed, and an interrupted publication with byte-identical retry passed. Compare the full builds after publication.
- [ ] **02.6** Verify keys, inventory movements, refund totals, and split-shipment quantities and revenue. The small pair passed the shipment, tender, stock, and finance checks from emitted files. Verify the full pair and hand off the evidence and witness identifiers to Phase 03.
