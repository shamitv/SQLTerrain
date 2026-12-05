# Build and check the historical bundles

Use Python 3.11 or later with America/New_York timezone data. The `1.1.0` catalog adds shipment intake arrivals, source item imports, retained promotion fields, reservations, and pickups. The generator uses the [same profile recipe](../../v1/maintainer/profiles.json) and the [dated scenario register](scenarios.json). Specify catalog `1.1.0` to generate the historical slice. The default catalog is still `1.0.0` for the Phase 2 build recipes.

From the repository root, generate both variants under both profiles with the following commands. Each build uses seed `2002`, stages files beside its destination, and checks keys, references, counts, and file digests before publication.

```sh
for profile in small full; do
  for variant in v01 v02; do
    python3 -m tools.generate_warehouse --catalog-version 1.1.0 --profile "$profile" \
      --seed 2002 --variant "$variant" --output-dir "build/history/$profile/$variant"
  done
done
for variant in v01 v02; do
  python3 -m tools.generate_warehouse --catalog-version 1.1.0 --profile small \
    --seed 2002 --variant "$variant" --output-dir "build/history/repeat/small/$variant"
done
```

Verify the emitted records and keep the reports with maintainer materials:

```sh
python3 -m tools.verify_history --event build/history/small/v01 --running build/history/small/v02 \
  --repeat-event build/history/repeat/small/v01 --repeat-running build/history/repeat/small/v02 \
  --exercise-controls > build/history/small-evidence.json
python3 -m tools.verify_history --event build/history/full/v01 --running build/history/full/v02 \
  > build/history/full-evidence.json
```

The two variants share the catalog and ordinary guide in `analyst/`. The portable tables, manifests, physical dispatch evidence, and reports serve the maintainers and database loaders. The scenario register stays with the source contract. A new run requires a fresh destination.
