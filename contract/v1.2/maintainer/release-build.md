# Maintain the Alder House 1.2.0 release

This procedure builds eight analyst archives. It checks both profiles and both variants on SQLite and PostgreSQL, then verifies a fresh extraction or restore of each archive. For one small SQLite pair, use `contract/v1.2/maintainer/benchmark-quick-start.md` in the source tree.

## Prepare a clean build

Run the blocks in order in the same Bash session at the root of a clean Git checkout. The final step archives the recorded commit. To audit an earlier release, start from the revision in its manifest.

Use Python 3.11 or later with America/New_York time zone data, SQLite 3.37 or later and psycopg 3 with libpq. Configure libpq for a dedicated PostgreSQL server with a role that can create databases. Put matching, patched `createdb`, `pg_dump` and `psql` clients on the command path. The original release used PostgreSQL 16.15.

Allow space for three copies of each portable input, the databases, dumps, archives and extracted files. Use a filesystem that supports hard links. The commands leave eight PostgreSQL databases in place. Choose an unused database prefix and fresh directories so earlier evidence stays intact.

```bash
set -eu
revision=$(git rev-parse HEAD)
inputs=build/expansion
work=build/release/work
release=build/release/1.2.0
reports="$work/reports"
db_prefix=alder_120
mkdir -p build/release
mkdir "$inputs" "$work" "$release"
mkdir "$reports" "$work/payloads" "$release/analyst"
```

## Generate and compare the inputs

For each profile and variant, generate a baseline under `$inputs` and two repeats under `$work`. The 1.2.0 catalog covers January 1, 2002 through December 31, 2025. Keep the paired reconciliation reports private. The final release check compares both repeats with the baseline manifests and table hashes.

```bash
python3 -m tools.expansion_schema --check
for profile in small full; do
  for variant in v01 v02; do
    for root in "$inputs" "$work/first" "$work/second"; do
      python3 -m tools.generate_warehouse --catalog-version 1.2.0 \
        --profile "$profile" --seed 2002 --variant "$variant" \
        --output-dir "$root/$profile/$variant"
    done
  done
  python3 -m tools.verify_expansion --event "$inputs/$profile/v01" \
    --running "$inputs/$profile/v02" > "$inputs/$profile-evidence.json"
done
```

## Load, package and restore each database

The loader verifies the records as it loads them. Each engine, profile and variant gets its own report prefix. The case verifier writes both `.cases.observed.json` and `.cases.json` under `$reports`. All report files must be new.

```bash
build_release_archive() {
  local engine=$1 profile=$2 variant=$3
  local prefix="$engine-$profile-$variant" bundle="$inputs/$profile/$variant"
  local archive="$release/analyst/alder-house-1.2.0-$prefix.tar.gz"
  local target="$work/unpacked/$prefix" payload
  local -a connection

  if [[ $engine == sqlite ]]; then
    payload="$work/payloads/$prefix.sqlite"
    connection=(--sqlite "$payload")
  else
    local database="${db_prefix}_${profile}_${variant}"
    createdb --encoding=UTF8 --template=template0 "$database"
    local -x PGDATABASE="$database"
    payload="$work/payloads/$prefix.sql"
    connection=(--postgres)
  fi

  python3 -m tools.load_warehouse load --bundle "$bundle" "${connection[@]}" \
    --report "$reports/$prefix.json"
  python3 -m tools.verify_release_cases "${connection[@]}" --variant "$variant" \
    --expected "$inputs/$profile-evidence.json" --output "$reports/$prefix.cases.json"

  if [[ $engine == postgresql ]]; then
    pg_dump --dbname="$database" --schema=warehouse --no-owner --no-privileges --file="$payload"
  fi
  python3 -m tools.package_release build "$engine" "$archive" "$payload"
  python3 -m tools.package_release extract "$engine" "$archive" "$target"

  if [[ $engine == sqlite ]]; then
    connection=(--sqlite "$target/warehouse.sqlite")
  else
    createdb --encoding=UTF8 --template=template0 "${database}_restore"
    PGDATABASE="${database}_restore"
    psql -X --set=ON_ERROR_STOP=1 --single-transaction \
      --dbname="$PGDATABASE" --file="$target/warehouse.sql"
  fi
  python3 -m tools.load_warehouse verify --bundle "$bundle" "${connection[@]}" \
    --report "$reports/$prefix.restored.json"
}

for profile in small full; do
  for variant in v01 v02; do
    build_release_archive sqlite "$profile" "$variant"
    build_release_archive postgresql "$profile" "$variant"
  done
done
```

Inspect each extracted directory under `$work/unpacked`. Follow its `README.md` to run the source system query on the extracted `warehouse.sqlite` or the corresponding `${db_prefix}_${profile}_${variant}_restore` database. Check that the four ordinary documents and the single database payload are the only files.

## Verify the tutorial and assemble the release

Run the independent walkthrough in `contract/v1.2/tutorial/README.md` from the same checkout. Append `> "$reports/tutorial-results.txt"` to the last line of the final Python command so only the two kettle rows go into that file. Both net amounts should be 9,000 cents.

```bash
python3 -m tools.release_evidence --input "$inputs" --work "$work" \
  --output "$release" --source-revision "$revision"
```

Check `$release/maintainer/release-manifest.json` for the revision, input digests, parity results and eight archive hashes. Regeneration preserves canonical table and manifest hashes. Archive timestamps and PostgreSQL session guards can change archive bytes.

Distribute only the selected analyst packages from `$release/analyst`. Keep the tutorial separate. The portable inputs, reports, dispatch observations, source archive and release manifest belong with maintainers.
