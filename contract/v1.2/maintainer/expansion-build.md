# Build the expanded warehouse bundles

Use Python 3.11 or later with America/New_York timezone data. Each `1.2.0` invocation rebuilds the historical records from the seed into a private disk-backed spool. The expansion uses indexed reads of those staged records. It derives store and merchandise cases from the ordinary sales cohorts, covers web and loyalty from their eligible eras, and keeps the known discovery witnesses separate from the additional processes. The [inventory](inventory.md) gives the table grains and population basis.

From the repository root, build both profiles and both realizations. Each destination must be fresh.

```sh
for profile in small full; do
  for variant in v01 v02; do
    python3 -m tools.generate_warehouse --catalog-version 1.2.0 --profile "$profile" \
      --seed 2002 --variant "$variant" --output-dir "build/expansion/$profile/$variant"
  done
done
for variant in v01 v02; do
  python3 -m tools.generate_warehouse --catalog-version 1.2.0 --profile small \
    --seed 2002 --variant "$variant" --output-dir "build/expansion/repeat/small/$variant"
done
```

The publisher validates canonical bytes, physical keys and references, and table counts and digests before exposing each bundle. The shared catalog and ordinary documentation are under `analyst/`. The manifest, portable records, dispatch observations, and reports are maintainer inputs. The default catalog selection still produces the original reference bundle. Older explicit versions retain their output behavior.

Compare repeats and produce the coverage and reconciliation report for each pair. If the earlier accepted bundles are available, add `--history-root build/history` to compare their table digests with the freshly regenerated history.

```sh
python3 -m tools.expansion_schema --check
python3 -m tools.verify_expansion --event build/expansion/small/v01 --running build/expansion/small/v02 \
  --repeat-event build/expansion/repeat/small/v01 --repeat-running build/expansion/repeat/small/v02 \
  > build/expansion/small-evidence.json
python3 -m tools.verify_expansion --event build/expansion/full/v01 --running build/expansion/full/v02 \
  > build/expansion/full-evidence.json
```
