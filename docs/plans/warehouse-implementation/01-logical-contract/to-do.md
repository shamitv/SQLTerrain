# Phase 01 checklist

[Plan](plan.md) · [Status](status.md)

- [x] **01.1** Inventory the four eras and seven business domains. The [business history](../../../../contract/v1/business-history.md) identifies source coverage, grains, joins, and the kettle’s purchase-to-posting trace, including independent receipt and tender evidence.
- [x] **01.2** Write the versioned [catalog](../../../../contract/v1/analyst/catalog.json) and [ordinary guide](../../../../contract/v1/analyst/README.md), and record dated rules, interpretations, and independent evidence in the [maintainer contract](../../../../contract/v1/maintainer/rules.md).
- [x] **01.3** Specify row files and manifests in the [portable record contract](../../../../contract/v1/portable-records.md). Its verified encoding fixture includes the digest and valid and invalid examples for keys, amounts, dates, unknown discounts, and types.
- [x] **01.4** Specify the horizon, seed, variant inputs, and population settings in the [profile definitions](../../../../contract/v1/maintainer/profiles.json) and [generation notes](../../../../contract/v1/maintainer/generation.md), including the reserved examples for both profiles.
- [x] **01.5** Validate the encoding and key examples, compare the analyst materials, and reconcile both shipment interpretations. The [status](status.md) records the checks, and the [handoff](../../../../contract/v1/maintainer/handoff.md) gives Phase 02 the accepted inputs and results.

**2026-12-20 · 01.2–01.4** The separate 2.0 catalog and manifest extend the contract. The 1.x catalog files and old manifest fields stay intact. The catalog renderer passes its check and the compatibility suite accepts the original fixtures. Continue the new work in [Phase 07](../07-versioned-contract/status.md).
