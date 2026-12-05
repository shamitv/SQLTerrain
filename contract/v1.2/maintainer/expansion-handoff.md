# Phase 4 expansion handoff to Phase 5

Use the `1.2.0` [catalog](../analyst/catalog.json) for dialect mapping, with the [ordinary guide](../analyst/README.md) as its shared documentation. The [build guide](expansion-build.md) gives fresh-seed and verification commands. The [inventory](inventory.md) records the business purpose, source coverage, and grain of all 200 counted tables. The [historical scenario register](../../v1.1/maintainer/scenarios.json) remains the maintainer source for the fixed cases and seven expected exceptions.

The catalog has a parent-first load order across all 201 relations and 269 declared foreign keys. Existing journal lines connect to the expanded chart of accounts through their shared account code.

## Portable inputs

| Profile | Local bundles | Business tables | Rows per variant |
| --- | --- | ---: | ---: |
| `small` | `build/expansion/small/v01` and `build/expansion/small/v02` | 200 | 1,212,456 |
| `full` | `build/expansion/full/v01` and `build/expansion/full/v02` | 200 | 36,506,316 |

The populated business tables are 32 sales, 24 customers, 30 products, 30 suppliers, 28 inventory, 30 fulfillment, and 26 finance tables. The shared source directory is the 201st populated relation. All four runs rebuilt history from seed `2002`; the 37 inherited business tables match the accepted Phase 3 file digests. The source directory adds the two regional reporting feeds. The small repeats matched their corresponding manifests, analyst files, and dispatch sidecars.

The analyst catalog and ordinary guide are byte-identical across all four bundles. Use each bundle's `maintainer/manifest.json` and canonical table files for both loaders. The local pair reports `build/expansion/small-evidence.json` and `build/expansion/full-evidence.json` record manifest digests and the reconciliation evidence. Disposable small controls passed portable validation and verified that the history check detects a missing or extra replay.

## Regional reporting case

**Business question.** What store merchandise sales should finance report for regional store 3000, till 03, from May 2 through June 12, 2022?

The plausible readings are that the file and stream rows represent separate sales or that overlapping loads carry copies of the same issuing receipt line. Identify a sale line by source, store, till, trading date, receipt number, and line number. A load file and its row number or a stream batch and its offset identify the reporting record.

The file covers May 2–29. The stream covers May 16–June 12. Two weeks on either end supply records exclusive to one feed, and ordinary sales during the overlap supply matching business keys. Aggregate the independent store tenders and tax components at receipt grain. Under the net convention, the combined and deduplicated lines reconcile to those settlements after subtracting change and tax. Appending both feeds counts the shared lines twice. Keep dates, counts, worked totals, and exact area keys with this maintainer handoff.

| Profile | File-only lines | Shared lines | Stream-only lines | File misses | Stream misses | Deduplicated net | Append overstatement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `small` | 11 | 11 | 9 | $1,265.50 | $1,147.50 | $3,540.00 | $1,127.00 |
| `full` | 118 | 119 | 115 | $12,505.75 | $12,475.25 | $37,288.50 | $12,307.50 |

Both variants in each profile preserve the same regional evidence. The full verifier checked 245 supplier invoice lines and 198 shipment allocations. Both profiles matched all seven historical exceptions, and all 30 unit tests passed.

## Wave witnesses to preserve

- The August supplier order line has 11 ordered units. Signed receipts and lot movements establish 7 received and 4 open on August 12, 2021. The next receipt clears the line. The supplier invoice reconciles 11 units at $20.00 to $220.00.
- Store price lookup records match effective source-item mappings and local trading dates. Loyalty awards and tier assessments use source-qualified accounts. Neither the original kettle cutover nor the acquired store's net convention changes.
- The split web order has $150.00 of merchandise, and joining directly to its two shipment allocations returns $300.00. Packing and picking quantities reconcile to the shipped units. The $97.20 refund still posts in June for a May sale. The two plausible allocations still fit the settled $85.00 older basket, with first-line net of $50.00 or $55.00.
- The shipment discovery pair retains identical open-line updates and preserves 5 versus 3 shipped units. Logical messages, arrivals, independent receipts, and physical dispatch observations retain their separate grains.

Start **05.1** by mapping the validated catalog and portable files to SQLite and PostgreSQL. Use the same four manifests for the planned eight loads.
