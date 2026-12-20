# What fits in 200 GB on the development VM

This is maintainer evidence for tasks **14.3–14.4** and **15.1–15.4** on 2026-12-20. Both profiles used the standard traffic rate of 100% from January 2002 through December 2025. The budget applies to new files, including intermediate copies, the dedicated database cluster and its write-ahead log. Previous releases occupy separate directories.

## What was measured

| Profile | Scope | What the observations establish |
| --- | --- | --- |
| Small | Nine stores, one distribution center, 180 SKUs, 24 suppliers and 12,000 customers | Complete portable inputs for both variants at seed 2002, repeatability and database verification. |
| Full | 120 stores, 6,000 SKUs, 240 suppliers and 150,000 customers | The simulator processes the full business calendar. The trial retains only the tables used to measure historical fit. |

The three seeds are 2002, 2003 and 94117. The last was held back during tuning. A second discovery variant or another engine repeats the same commercial history, so neither counts as another statistical sample. National statistics used in calibration also drive the simulator. Agreement measures the fit to those inputs. It cannot establish how real customers would behave.

## Nine-store business history

The two initial builds and four independent rebuilds each produced **43,697,059 rows in 209 tables**. The second repeat for each variant used a fresh source copy. The validator hashed the data files, then compared the table counts and digests, manifests, dispatches, catalog and ordinary documentation before reclaiming repeat data. The only table with different records between variants was `supplier_shipment_update`.

| Observation | Result for either variant |
| --- | ---: |
| Populated business tables across seven domains | 208 |
| Departments / categories / subcategories | 5 / 14 / 30 |
| Introduced / retired products | 180 / 34 |
| Open days / open days without a sale | 54,760 / 823 |
| All store receipts / ordinary till 03 receipts | 1,925,904 / 1,925,886 |
| Split tenders / tenders still clearing | 32,685 / 422 |
| Web orders / split shipments | 377,039 / 3,768 |
| Pickup reservations / collected / expired | 53,754 / 49,925 / 3,732 |
| Refunds / awaiting settlement | 148,793 / 126 |
| Balanced journals | 165,813 |

The 18 other receipts preserve the original historical cases. The ordinary till settled $86,536,377.16 including tax. Deposits of $86,519,219.68 and $17,157.48 still clearing account for the full amount. Debits and credits each totaled $98,639,618. The 2016 kettle amounts and the unallocatable $85 receipt survived restoration. The two shipment histories support five and three units respectively on the same open line.

The directory contained 1,631 distinct initial given names, 11,758 distinct initial full names, 1,118 changes of name, 3,340 changes of address and 1,996 shared households. Store and distribution sites were in the Northeast. All 312,073 detailed order addresses used known city, state and ZIP combinations and covered all 50 states plus DC. Another 11,212 web orders predated detailed addresses. The remaining 53,754 were for pickup. People and street lines are synthetic. This check does not establish mail deliverability.

## Realism findings

- Receipts per open store day had a median of 31 and a 90th percentile of 63. The corresponding basket sizes were two and three units. Recorded regular prices had a median of $16.33 and a 90th percentile of $49.76.
- Observed parcel transit had a median of four days and a 90th percentile of five days. Another 517 parcels lacked a delivery scan. Observed store returns had a median of 12 days and a 90th percentile of 31. For web returns those figures were 17 and 36 days.
- Of 11,576 identified customers with 90 days of follow-up, 10,058 purchased again on a later day within that window (86.89%). The calculation excluded 268 customers with incomplete follow-up and 1,101,156 guest purchases. Home and store ZIPs matched for 858,561 of 948,577 identified store receipts (90.51%). Review how frequently the simulator reuses local accounts before using these rates as behavioral benchmarks.
- All 377,039 orders occurred between 8 a.m. and midnight Eastern. Hourly counts ranged from 23,323 to 23,838 during that window. The fixed window in `tools/simulation/engine.py` and constant within-day arrival rate make the pattern artificial, especially for nationwide sales. A future revision should model orders throughout the day in customer local time and recheck delivery cutoffs, daylight saving changes and historical fit.
- Among 696,309 recorded daily store and SKU balances, 0.96% showed zero stock. The annual shares ranged from 0.72% in 2025 to 1.52% in 2013. A missing balance does not count as zero. There were 12,415 reported nights out of 12,416 eligible store days in 2015–19. The documented June 2016 gap accounts for the difference.

## Historical fit

All **2,268 comparisons** met the sample floors and tolerances. Each profile and seed contributed 23 annual comparable-store growth rates, 276 monthly shares, 23 December price changes and 56 quarterly online shares. All 138 annual changes reconciled exactly. There were no incomplete store years in the comparable cohorts, ambiguous December prices or unallocated refunds.

The first four numeric measures below are the largest absolute errors in percentage points. The last three are the smallest observed samples or coverage.

| Profile | Seed | Growth | Monthly mix | Price change | Online share | Annual receipts | Matched prior spend | Quarterly purchases |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Small | 2002 | 0.789 | 0.281 | 0.007 | 0.401 | 38,529 | 91.37% | 16,093 |
| Small | 2003 | 0.608 | 0.215 | 0.004 | 0.337 | 35,170 | 87.59% | 16,835 |
| Small | 94117 | 0.725 | 0.292 | 0.009 | 0.418 | 41,335 | 91.79% | 19,308 |
| Full | 2002 | 0.462 | 0.105 | 0.002 | 0.512 | 322,422 | 97.24% | 231,902 |
| Full | 2003 | 0.205 | 0.115 | 0.002 | 0.450 | 334,364 | 97.19% | 239,816 |
| Full | 94117 | 0.292 | 0.090 | 0.002 | 0.514 | 330,076 | 96.76% | 231,781 |
| Limit or minimum | | 2 | 1 | 2 | 1.5 | 20,000 | 80% | 5,000 |

In the 120-store reference history, recognized online merchandise was zero through 2010 and $1,080,829.48 in the launch year, 2011. Online share targets start in 2012. In 2018, sales at 60 eligible stores grew 2.804% against 2.759% for the benchmark. Company sales grew 47.181%. The $21,899,152.10 increase comprised $1,186,754.14 from comparable stores, $18,189,397.45 from acquisition and $2,523,000.51 from web. No acquired sales were required to hit the comparable-store target.

The [measurement rules](../../../../contract/v2/maintainer/calibration.md) describe eligibility, seasonal weights, basket coverage and timing. The current nine-store trials exactly reproduced all three prior statistical reports. The loaded reference seed provides a direct comparison of the trial projection with the complete warehouse.

## Storage and time

The run used `build/release/budget200/` on `i3tiny1`. The starting filesystem had 894.83 GB available. GB here means one billion bytes. Environment variables `TMPDIR`, `TMP`, `TEMP` and `SQLITE_TMPDIR` pointed to the run’s `tmp/` directory. The two portable work areas, projected SQLite trials and isolated PostgreSQL data directory also stayed beneath the run directory.

The monitor sampled allocated bytes and change in filesystem free space during each job, normally every ten seconds. It used the larger reading to include temporary files unlinked while open. Unrelated writes on the same volume can contribute to that second measure. A 174 GB stop threshold left room for writes between samples. The monitor sampled disk use without imposing an operating-system quota. Individual component peaks occurred at different times.

| Measured component | Size |
| --- | ---: |
| Largest observed validation directory | 123.71 GB |
| Largest observed drop in volume free space | 128.51 GB |
| Remaining budget at that reading | 71.49 GB |
| Three simultaneous full projections, retained tables only | 38.06 GB |
| Canonical JSON lines per small variant | 8.70 GB |
| SQLite database per variant | 4.30 GB |
| PostgreSQL SQL export per variant | 3.67 GB |
| Four compressed analyst archives together | 1.91 GB |

The two small base builds took 48m06s and 48m27s with a peak of about 159 MiB per generator. SQLite load through clean extraction and verification took 49m11s to 55m31s. The three full trials each took 3h14m to 3h21m with peak process memory of 762–768 MiB. These are concurrent runs with competing work on the VM. In particular, the full trials retain just the 21 relations in `tools.simulation.trial.OBSERVED` during measurement. Their cost cannot predict storage for a complete 120-store release.

## Delivery and verification

Both variants passed on SQLite 3.46.1 and PostgreSQL 16.15. Each of the four archives contained the four ordinary documents and one database or SQL payload. The extracted payload matched the original. Canonical readback of every table matched the input manifest on initial load and after clean restoration. Within each engine, ordinary metadata matched between variants. The PostgreSQL schema sections matched too.

On the two pairs of clean restores, **200 of 200 ordered SQL comparisons matched**. Examples 5.2, 5.9 and 8.6 returned no rows on both engines in both variants. The queried gaps were absent. The shipment discovery exercise is checked independently of those 100 examples. All 74 automated tests passed with PostgreSQL enabled, including a regression test for an incorrect billed quantity or missing receipt match.

The standard run exposed two expensive query plans.

- PostgreSQL optimized the previous stock checks for the first failing row. It repeatedly scanned invoice matches and shipment issues when there were no errors. Counting violations gave a hash join for shipment issues. The original PostgreSQL jobs had already loaded, verified, exported, restored and read back all tables when they reached that slow restore check. We ran the final validator from the beginning of readback on all four PostgreSQL databases, verified equality of original and restored results, extracted both SQL packages again and checked the hashes. Only then did we cancel the two redundant read-only statements. The two original command logs end with a cancellation. The completed checks are in `reports/pg-*-initial.json`, `reports/pg-*-restored.json` and `reports/checked-small-*.json`. PostgreSQL inserts took 35m51s–36m43s per input. The final complete readback and audit took 31m41s–31m57s per database, including 20–23 seconds for stock.
- Example 10.6 now looks up each distinct movement by key and checks the return line and location in the sum. The first pair took 110.51 seconds before revision and 1.37 seconds afterward with identical ordered answers. Example 9.10 took 131 seconds during one restore comparison and 1.46 seconds when repeated on that pair after PostgreSQL collected table statistics. The answers matched. These observations include both engines and result comparison, with concurrent work on the VM.

The dedicated PostgreSQL cluster stopped after verification. The run retained about 85.66 GB for inspection, including the databases, portable inputs, archives and evidence. Temporary repeat builds and the projected trial databases were reclaimed.

## Reproduce the checks

The local evidence root is `build/release/budget200/`. The files `reports/periods.csv` and `reports/annual-changes.csv` contain period-level results and annual contributions in cents. The source snapshot, evidence summary and resource logs are in `reports/source.tar.gz`, `reports/validation.json` and `logs/`. Only the four packages in `small/analyst/` have analyst-facing contents. The snapshot and reports belong with maintainers.

Use a fresh directory under `build/` and a dedicated PostgreSQL cluster on the same budgeted volume. The following commands reproduce the statistical trials sequentially. For an operational run, follow the [release procedure](../../../../contract/v2/maintainer/release.md) with `--profile small --preset standard` for both variants. Use `--step generate`, then `--step sqlite` and `--step postgres`. For the two independent rebuilds, compare each table and manifest before reclaiming each scratch directory. Run `tools.simulation.examples` against the paired destinations in the restored reports. Monitor the whole working set, including the server. The commands themselves do not enforce a quota.

```sh
run=$(mktemp -d "$PWD/build/check-XXXXXXXX")
mkdir "$run/tmp"
export TMPDIR="$run/tmp" SQLITE_TMPDIR="$run/tmp" TEMP="$run/tmp" TMP="$run/tmp"
for profile in small full; do
  for seed in 2002 2003 94117; do
    python3 -m tools.simulation.trial --profile "$profile" --seed "$seed" \
      --preset standard --scale 100 --output "$run/$profile/$seed.json" || exit 1
  done
done
```

**Release status.** The full 120-store portable bundles, database loads, metadata comparisons and four clean restores remain unverified at standard volume. [Reserve a larger volume](capacity.md) for those tasks and the complete release procedure. This bounded run did not invoke the publication gate. Version 1.2.0 remains the verified benchmark release.
