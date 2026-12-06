# Maintain the Alder House 1.2.0 release

The release manifest records the source revision, build inputs, and hashes for the eight analyst archives. The maintainer source archive contains the logical contract, generator, guides, reference SQL, and release tools. The inputs directory contains the four canonical manifests, dispatch observations, and the independent comparisons from the portable builds. Keep that material with the maintainer evidence when distributing analyst archives.

## Rebuild the data

From the source tree, use Python 3.11 or later with America/New_York timezone data. Build and verify each profile and dataset into a fresh directory. The manifest records the generator version and the inclusive January 1, 2002 through December 31, 2025 historical window.

```sh
for run in first second; do
  for profile in small full; do
    for variant in v01 v02; do
      python3 -m tools.generate_warehouse --catalog-version 1.2.0 \
        --profile "$profile" --seed 2002 --variant "$variant" \
        --output-dir "build/release/work/$run/$profile/$variant"
    done
  done
done
```

Walk the process in `contract/v1.2/maintainer/expansion-build.md` to generate accepted portable reconciliation reports and in `contract/v1.2/maintainer/database-loading.md` to load both engines. Use those four verified portable bundles under `build/expansion` and their corresponding physical databases to check the release. The release evidence verifier compares the fresh builds with those accepted manifests and recomputes the table digests.

## Recheck an engine and archive

Set `profile` and `variant` for each of the four portable inputs. Use `prefix=sqlite-$profile-$variant` or `prefix=postgresql-$profile-$variant`. Write canonical readback reports to `build/release/work/reports/$prefix.json` using `python3 -m tools.load_warehouse verify`. Run the case verifier with the same connection.

```sh
python3 -m tools.verify_release_cases --sqlite path/to/warehouse.sqlite \
  --expected "build/expansion/$profile-evidence.json" --variant "$variant" \
  --output "build/release/work/reports/$prefix.cases.json"
```

Use `--postgres` and libpq connection settings for PostgreSQL. Both the raw SQL observations and their conclusions are saved. Run the ordinary PostgreSQL quick start with a fresh UTF-8 database to exercise each restore. Export PostgreSQL with `pg_dump --schema=warehouse --no-owner --no-acl`. The SQLite database file can be packaged directly after verified readback.

```sh
archive="build/release/1.2.0/analyst/alder-house-1.2.0-$prefix.tar.gz"
target="build/release/work/unpacked/$prefix"
python3 -m tools.package_release build "$engine" "$archive" "$payload"
python3 -m tools.package_release extract "$engine" "$archive" "$target"
```

Set `engine` to `sqlite` or `postgresql` and `payload` to the verified SQLite file or PostgreSQL export. Re-run `load_warehouse verify` on each extracted or restored database, with the matching portable bundle, to produce `build/release/work/reports/$prefix.restored.json`. Follow `contract/v1.2/tutorial/README.md` from a fresh directory and save its printed rows as `build/release/work/reports/tutorial-results.txt`.

After both builds and all eight checks pass, run the command below from the Git checkout. Use the recorded release source revision when auditing an existing release.

```sh
python3 -m tools.release_evidence --source-revision "$(git rev-parse HEAD)"
```

Archive hashes describe these release files. Regenerating the same inputs preserves the canonical table and manifest hashes. Archive timestamps and PostgreSQL export session guards can produce different archive bytes on a subsequent run.
