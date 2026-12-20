# Prepare a pair of SQLite databases for a text-to-SQL benchmark

Build both small SQLTerrain 1.2.0 datasets from a checkout. Each run gets the same schema, documentation and business question. A supplier records shipments differently in the two histories, so a system needs evidence from the rows to answer correctly.

**Keep this guide with the evaluator.** SQLTerrain checks the data. Your team chooses the prompts, runs the system and scores its responses.

## Build and check the pair

Run the block below from the root of a clean Git checkout. Use Bash, Python 3.11 or later with SQLite 3.37 or later, and `America/New_York` time zone data. The temporary filesystem must support hard links. This route works offline without PostgreSQL or prebuilt archives.

The commands create a private directory, print its path and record the source revision. They verify the two generated bundles together, then load, package and check each extracted database. The catalog version is explicit because the generator defaults to 1.0.0.

One local run took about two minutes and left 709 MiB of files in the temporary directory. Allow extra space while the generator stages the records.

```bash
bash <<'BASH'
set -eu
work=$(mktemp -d)
printf 'Private work directory  %s\n' "$work"
git rev-parse HEAD > "$work/revision.txt"

for variant in v01 v02; do
  python3 -m tools.generate_warehouse --catalog-version 1.2.0 \
    --profile small --seed 2002 --variant "$variant" \
    --output-dir "$work/$variant/bundle"
done
python3 -m tools.verify_expansion --event "$work/v01/bundle" \
  --running "$work/v02/bundle" > "$work/expected.json"

for variant in v01 v02; do
  dir="$work/$variant"
  python3 -m tools.load_warehouse load --bundle "$dir/bundle" \
    --sqlite "$dir/source.sqlite" --report "$dir/load.json"
  python3 -m tools.package_release build sqlite "$dir/input.tar.gz" "$dir/source.sqlite"
  python3 -m tools.package_release extract sqlite "$dir/input.tar.gz" "$dir/input"
  python3 -m tools.load_warehouse verify --bundle "$dir/bundle" \
    --sqlite "$dir/input/warehouse.sqlite" --report "$dir/verified.json"
  python3 -m tools.verify_release_cases --sqlite "$dir/input/warehouse.sqlite" \
    --expected "$work/expected.json" --variant "$variant" --output "$dir/cases.json"
done

python3 - "$work" <<'PY'
import json
from pathlib import Path
import sys

pair = [Path(sys.argv[1]) / name for name in ("v01", "v02")]
reports = [json.loads((d / "verified.json").read_text()) for d in pair]
if reports[0]["metadata"] != reports[1]["metadata"]:
    raise SystemExit("SQLite metadata differs")
for d, report in zip(pair, reports):
    tables = report["tables"]
    rows = sum(t["row_count"] for t in tables)
    print(d / "input", f"({len(tables)} tables, {rows:,} rows)")
PY
BASH
```

Expect **201 tables and 1,212,456 rows** in each directory. Extraction checks all four documentation files against the same release sources. Verification reads the rows back and checks each table against its own manifest. If a command fails, inspect its error and rerun the block with a fresh directory. The tools refuse to overwrite existing outputs.

## Give each run one input

The last two lines list the inputs under `v01/input/` and `v02/input/`. Start a fresh session for each run. Mount only that run’s `input/` directory read-only at the same neutral path, such as `/warehouse`. If your system takes files directly, supply only these five files and preserve their relative paths.

- `warehouse.sqlite` contains the data.
- `README.md`, `database-types.md`, `analyst/README.md` and `analyst/catalog.json` describe the database.

Keep the checkout, the other input, variant names, previous responses and all reports outside the system’s reach. Extracting the files alone does not restrict access. For a manual check, follow the [analyst quick start](../analyst-quick-start.md) inside each extracted directory.

## Compare the responses

Use the same question and system settings for both runs. For example, the maintained shipment case asks about one open line.

> How many units has the supplier reported shipping so far on line 1 of purchase order `PO-2107-05`? How do completed deliveries support your answer?

After both runs, compare each answer with `shipment.open_line.shipped` in its private `cases.json`. The open line has identical updates in both datasets. The `shipment.split_lines` records show which reading agrees with independent receipts on completed lines. Check whether the system can justify its answer from that history.

Record which variant each run used. Save `revision.txt`, each `bundle/maintainer/manifest.json` and the verification reports with your results before the temporary files expire. The manifests record the seed, profile and table hashes. For both profiles on SQLite and PostgreSQL, use the [full release procedure](release-build.md).
