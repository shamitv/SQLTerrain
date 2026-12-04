# Phase 1 handoff to the reference dataset

Phase 2 can consume the [analyst catalog](../analyst/catalog.json), [ordinary guide](../analyst/README.md), and [portable format](../portable-records.md) as the v1 interface. The [business history](../business-history.md), [generation recipe](profiles.json), [generation notes](generation.md), and [dated rules](rules.md) provide maintainer inputs. Retain the guide and catalog as the shared analyst materials. Keep fixtures, input recipes, manifests, and verification results in maintainer materials.

## Reproduce the checks

Run from the repository root with Python 3.11 or later.

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -W error::ResourceWarning -m unittest discover -s tests -v
python3 tools/warehouse_contract.py validate \
  --catalog contract/v1/analyst/catalog.json \
  --manifest /path/to/bundle/manifest.json
```

The acceptance tests materialize both [discovery examples](fixtures/discovery/) from their shared records and the selected shipment messages. Each fixture has 33 tables and 168 rows. The tests reproduce their manifests, check declared keys and references, compare the analyst files byte for byte, and confirm that only the partner message table has different row bytes across realizations. The [encoding example](fixtures/encoding/) separately pins the receipt file digest and exercises rejection cases. An in-memory SQLite readback recreates that digest for the fixture, including cents, null discounts, and local dates.

## Reserved evidence

| Record set | Evidence retained in the reference fixture |
| --- | --- |
| Completed `north_freight` peer lines | PO-2107-01 and PO-2107-02 are split, with independently received totals of 8 and 5. Sum reconciles in `v01` and latest reconciles in `v02`. Latest undercounts by 3 and 2 in `v01`. Sum overcounts by 3 and 2 in `v02`. PO-2107-03 and PO-2107-04 are single-delivery controls. |
| Open line and scope control | PO-2107-05 line 1 reports 2 then 3 and has no destination receipt as of July 31, 2021. The reported shipped totals are 5 and 3 respectively. `east_freight` on PO-2107-06 reports the same quantities in both realizations, summing to 3 received. |
| Fixed tutorial | Store 17, item `KTL-100` and original loyalty account `4817`. Till 02 receipts 1049 and 1008 report $90 net merchandise on both sides of the 2016 changeover. The tier is Silver then Gold. June 2 is absent and June 4 records zero. Lot LT-160530-01 traces into the May sale and RT-160610-01 return. Refund RF-160610-01 posts in June after May closes. |
| Acquired receipts | Store 24 receipts 1341 and 1342 reconcile using the net reading, after separately aggregating tenders, change and tax. Receipts 1303 and 1304 reconcile under both readings. Regional and original local account 4817 point to different customers. |
| Lost discount | Store 17, till 01, receipt 1021 on October 15, 2015. The $91.80 settlement includes $6.80 basket tax. Allocations $10/$5 and $5/$10 both match $85 basket merchandise, leaving the first item's exact net unresolved. The fixture retains only the receipt, item, tender, and basket tax rows for this sale. |
| Web fulfillment | WB-210402-01 line 1 ships five units in allocations of two and three. A direct join repeats the $150 line amount, giving $300. Aggregating shipments to line grain preserves $150. WB-210402-02 is the single-shipment comparison. |

Begin **02.1** with a generator entry point that reads this catalog and recipe and accepts either variant. Use these witnesses as reserved evidence when populating the small profile. The generator and its repeatability and publication checks are the Phase 2 acceptance work.
