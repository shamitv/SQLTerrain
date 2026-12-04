# Build a reference bundle

From the repository root, use Python 3.11 or later with the `America/New_York` timezone available. The Phase 2 generator uses the 33-table catalog for both profiles. The full profile is the full-volume run of this slice. Phase 4 expands the catalog.

```sh
python3 -m tools.generate_warehouse --profile small --seed 2002 --variant v01 --output-dir build/reference/small/v01
python3 -m tools.generate_warehouse --profile small --seed 2002 --variant v02 --output-dir build/reference/small/v02
python3 -m tools.generate_warehouse --profile full --seed 2002 --variant v01 --output-dir build/reference/full/v01
python3 -m tools.generate_warehouse --profile full --seed 2002 --variant v02 --output-dir build/reference/full/v02
```

The command requires a profile and a new destination. It defaults to catalog `1.0.0`, seed `2002`, and recipe variant `v01`. The destination's parent holds disposable sort and audit data until publication. The final rename makes the bundle visible after validation. Use a fresh destination for every comparison or a retry after a successful run. A process interrupted before publication can retry the original destination. A hard kill can leave a hidden sibling staging directory, which can be removed once that process has exited.

| Path within a bundle | Contents |
| --- | --- |
| `analyst/` | The shared catalog and ordinary guide, copied byte for byte. |
| `maintainer/manifest.json` | Publication inputs, per-table row counts, and SHA-256 of the exact table files. |
| `maintainer/tables/` | Canonically ordered JSONL records for warehouse loading and verification. |
| `maintainer/dispatches.jsonl` | The physical dispatch evidence for checking the partner interpretation. |

Independently validate an emitted bundle with:

```sh
python3 tools/warehouse_contract.py validate --disk-backed \
  --catalog build/reference/small/v01/analyst/catalog.json \
  --manifest build/reference/small/v01/maintainer/manifest.json
```

Ordinary generation applies the [profile recipe](profiles.json) and [dated rules](rules.md). It makes stock receipts before planned sales and dispatches, allocates from the earliest available lot, and records a separate movement for each lot consumed. Ordinary store sales post by channel and day. Each refund has its own linked posting. The monitored panel contains four ordinary items per small-profile store and eight per full-profile store, with daily observations starting at the store's feed start and separate month-end observations. The June 2, 2016 feed gap applies to every monitored item at store 17. The fixed tutorial adds its own observations and sale postings.

For the worked trace, look up order `PO-160527-01` and its goods receipt line. Follow `LT-160530-01` in stock movements to the May kettle sale at store 17. Join the separately keyed tax and tender components at the receipt grain. The return points to the original item line, and `RF-160610-01` links the refund to a June ledger entry. The full list of Phase 1 witnesses is in the [maintainer handoff](handoff.md).

Run the business checks on the emitted pair and capture the JSON report:

```sh
python3 -m tools.verify_reference --event build/reference/small/v01 --running build/reference/small/v02
python3 -m tools.verify_reference --event build/reference/full/v01 --running build/reference/full/v02
```

The verifier can also compare fresh runs using `--repeat-event` and `--repeat-running`. Pass a same-profile build made with seed `2003` as `--different-seed` to check that ordinary rows change while reserved rows hold. The table-file hashes in each manifest come from the published bytes and are independently checked when a bundle is staged.
