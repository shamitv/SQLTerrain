# Phase 2 reference dataset handoff

Use the [reference build guide](reference-build.md) to reproduce the v1 bundles. The generator accepts catalog `1.0.0`, seed `2002`, either profile, and either variant. The [Phase 1 handoff](handoff.md) records the reserved business keys and the [profile recipe](profiles.json) specifies population and historical inputs. Analyst packages contain the same ordinary guide and catalog. Keep the manifests, table-level build inputs, dispatch evidence, and findings with maintainer materials.

## Local bundles

| Profile | Bundle locations | Tables | Rows per variant |
| --- | --- | ---: | ---: |
| `small` | `build/reference/small/v01` and `build/reference/small/v02` | 33 | 1,205,708 |
| `full` | `build/reference/full/v01` and `build/reference/full/v02` | 33 | 36,347,272 |

The manifests give per-table counts and SHA-256 digests. Detailed business evidence is in `build/reference/small-evidence.json` and `build/reference/full-evidence.json`. Those files and the raw bundles are local build outputs. The [build and verification commands](reference-build.md) reproduce them from the committed source.

Both variants of both profiles matched their same-seed repeat manifests, analyst files, and dispatch evidence. Seed `2003` changed ordinary small-profile rows and preserved the named examples. The interrupted small build left the earlier bundle byte-identical. Retrying matched the clean build byte for byte.

The store-wide feed gap was corrected after the full histories had been generated. The small bundles were regenerated from the corrected CLI. For each of the four independently generated and validated full runs, the same rule was replayed on the nightly-stock table. This removed eight observations from that table per run. The revised file was checked for canonical rows, count, and SHA-256. All other files retain their independently validated bytes. Replaying the rule against the original small runs matched five fresh CLI outputs, including repeats and seed `2003`.

## Evidence to preserve in Phase 3

| Case | Finding from the portable records |
| --- | --- |
| Open order and completed peers | PO-2107-05 line 1 reports 2 then 3 in both variants and has zero destination receipts by the cutoff. `v01` reconciles the sum and reports 5 shipped. `v02` reconciles the latest update and reports 3 shipped. For the four completed split lines, latest undercounts by 3, 2, 3, and 1 respectively in `v01`, and sum overcounts by those amounts in `v02`. Four single-delivery lines reconcile under both readings. Three out-of-scope split lines retain the event convention. |
| Kettle receipts and identity | Both store 17 sales reconcile to $90.00 in merchandise and resolve to Silver and Gold respectively. Local account 4817 is issued by two sources to different customers. |
| Stock feed and finance | Store 17 has a store-wide gap on June 2, 2016 and a separately observed zero for the kettle on June 4. Lot LT-160530-01 records movements of +2, −1, −1, and +1. The $97.20 refund links to the May sale and posts in June. Ordinary panel closes and month-end counts reconcile to stock movements. |
| Web shipment multiplicity | WB-210402-01 line 1 reconciles five ordered and dispatched units. A direct join returns $300.00 from the $150.00 line. Aggregation at order-line grain preserves $150.00. |
| Tender and lost discount | Two acquired discounted receipts support the net reading. The gross reading understates their merchandise by $7.00 and $8.00, while the two undiscounted receipts agree under either reading. The legacy basket settles $85.00 in merchandise after tax. Its first line could be $50.00 or $55.00 after discount, and the visible relations leave the allocation unresolved. |

Start **03.1** by registering these scope boundaries, witness keys, independent observations, and unresolved facts. Keep the named cases stable as the history and quality scenarios expand.
