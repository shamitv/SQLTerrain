# Phase 02 checklist

[Plan](plan.md) · [Status](status.md)

- [ ] **02.1** Implement the generator entry point against the [accepted Phase 01 contract](../../../../contract/v1/maintainer/handoff.md), including the variant input, and document how to reproduce either small-profile realization. The catalog, profiles, reserved examples, and validation command are available.
- [ ] **02.2** Generate stable identities and related purchasing, inventory, store sales, online fulfillment, returns, and finance records. Include partner dispatch updates, independent destination receipts, split deliveries, and ordinary controls. The ordinary weekly generator is available. Reconcile the emitted records before closing this item.
- [ ] **02.3** Preserve the named kettle and loyalty-member examples. Supply Phase 03 with settled tender and tax evidence, including an older multi-line sale whose lost discount allocation cannot be recovered from the records.
- [ ] **02.4** Write ordered table files to staging, validate them, and publish the bundle with its counts and digests. The writer and disk-backed validator are available. Exercise them through the generator before closing this item.
- [ ] **02.5** Compare repeated same-seed runs of each realization and a different-seed run. Compare the pair’s analyst catalog and documentation. Check, interrupt, and retry publication.
- [ ] **02.6** Verify keys, inventory movements, refund totals, and split-shipment quantities and revenue. Quantify which partner rule reconciles completed lines and use it to determine units shipped on the in-transit order. Check the controls and demonstrate the ambiguous discount. Hand off the evidence and witness identifiers to Phase 03.
