# Simulation verification on 2026-12-20

The development build passed the two-store pilot, the preview matrix, the standard small matrix and six standard calibration trials across both profiles. **The standard release remains open.** The preview volumes demonstrate how the warehouse works. The statistical trials exercise a larger population but retain only the subset of sales, inventory references, returns and accounting records required for measurement.

## Evidence of economic behavior

In the seed 2002 trial, comparable-store merchandise grew 3.06% in 2018, versus a 2.76% national growth benchmark. Total company merchandise grew 42.78%. The acquisition accounts for $1,172,102.72 of the $1,433,351.16 increase. Comparable stores added $92,906.41 and web sales added $168,342.03. The three contributions add to the cent. The acquired stores join the comparison once present in both years.

The largest absolute errors below are in percentage points. Each seed met the sample requirements and passed the 23 annual growth comparisons, 276 monthly shares, 23 annual price comparisons and 56 quarterly web shares. These are measures of fit against the selected [national series](calibration.md), which are also inputs to the model.

| Standard small seed | Growth | Monthly share | Price change | Web share | Fewest annual comparable receipts | Lowest prior spend coverage | Fewest quarterly purchases |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2002 | 0.789 | 0.281 | 0.007 | 0.401 | 38,529 | 91.37% | 16,093 |
| 2003 | 0.608 | 0.215 | 0.004 | 0.337 | 35,170 | 87.59% | 16,835 |
| 94117, held back | 0.725 | 0.292 | 0.009 | 0.418 | 41,335 | 91.79% | 19,308 |
| Limit | 2 | 1 | 2 | 1.5 | 20,000 | 80% | 5,000 |

Run the [trial command](README.md#measure-the-business) once per seed. Local reports are in `build/release/simulation/standard-<seed>.json`. They contain each period's observation, target, error and sample. These runs used the final trading and shipping rules before the addition of standard-only given-name cohorts and disk queuing. Names do not enter the measurements. Regeneration of every preview after the queue change matched all original manifests. The trials took 7m20s to 7m56s with peak resident memory of 198–206 MiB. Include all current inputs in the standard release runs.

## Rehearsal on SQLite and PostgreSQL

The smoke preset ran through 2025 for both profiles and both variants. It populated 208 business tables across seven domains plus one reference table. Within each profile only the supplier shipment update table differed by variant. The [discovery checks](discovery.md) reproduced the kettle amounts, the lost allocation and the two different shipment interpretations. The June 2016 gap is the only missed nightly store transmission among eligible days. The 2015–19 window had 6,938 eligible store days in small and 8,764 in full.

| Observation, one variant per profile | Small preview | Full preview |
| --- | ---: | ---: |
| Total records | 781,987 | 1,209,430 |
| Ordinary till receipts | 14,470 | 22,127 |
| Split tenders | 233 | 363 |
| Web orders | 2,465 | 5,571 |
| Split shipments | 15 | 34 |
| Expired reservations | 23 | 58 |
| Balanced journals | 9,163 | 12,685 |
| Posted refunds awaiting settlement | 0 | 2 |
| Accounts with a recorded move | 62 | 142 |
| Repeat purchases within 90 days, eligible customers | 151 of 227 | 267 of 457 |
| Open days with no receipt | 22,507 of 31,293 | 27,390 of 39,963 |
| Median and 90th percentile observed transit, days | 4 and 5 | 3 and 5 |

All eight archives passed clean extraction or restoration and canonical readback. There were 400 matching SQL example comparisons, 100 for each pair of SQLite and PostgreSQL restores. Examples 5.2, 5.9 and 8.6 returned no rows on these inputs because the queried gaps were absent. The small preview was intentionally sparse. Both previews failed the sample thresholds for growth, monthly sales mix and web share. The stored price series met the matched-basket criterion in each year.

The first generation plus two fresh repeats matched for each input. Another build after changing queue storage matched each manifest again. Observed v01 wall times for concurrent jobs included 30s and 44s for initial generation, 106s and 160s for SQLite load through archive verification, and 104s and 143s for the corresponding PostgreSQL work. Peak generator memory was approximately 130 and 133 MiB. SQLite files were 59 and 93 MiB. These timings depend on the host, competing jobs and filesystem cache.

The pilot took 0.69 seconds and about 37 MiB peak resident memory to generate 14,142 records. SQLite occupied 1.8 MiB. The integration test verifies the same pilot on both engines when PostgreSQL is enabled. Fresh 1.2.0 small v01 output matched the saved legacy manifest. The three revised example queries returned their original ordered 1.2.0 small results.

## Secondary indexes in the previews

After adding the six [secondary indexes](../database-types.md#secondary-indexes), the eight fresh loads and their clean restores matched every table digest and input manifest from the earlier rehearsal. Both variants gave the same sizes below. SQLite's `dbstat` page totals matched the increase in database file size exactly. PostgreSQL's `pg_relation_size` totals measure the rebuilt indexes in each restored database. The SQL dump carries their definitions.

| Smoke profile | SQLite index bytes | PostgreSQL index bytes |
| --- | ---: | ---: |
| Small | 7,458,816 | 3,170,304 |
| Full | 10,645,504 | 4,423,680 |

The earlier timing and standard volume results predate these indexes. The smoke run measures correctness and preview storage. See the [standard small benchmark](../../../docs/plans/warehouse-implementation/14-calibration-and-scale/index-benchmark/README.md) for paired query timings and measured index sizes at the nine-store scale.

## Standard volume within a 200 GB budget

The [dev VM report](../../../docs/plans/warehouse-implementation/14-calibration-and-scale/validation-200gb.md) records the final inputs and storage measurements. The standard small warehouse had 43,697,059 rows per variant. Each was built three times. Both engines passed canonical readback, business checks and four clean restores in total. All 200 ordered SQL comparisons matched. Two superseded PostgreSQL queries were canceled after the corrected checks passed on the original databases and their restores.

All 2,268 comparisons passed on three seeds per scale, including the held-back seed. The largest absolute annual comparable-store growth errors were 0.789 percentage points for nine stores and 0.462 for 120 stores. The 120-store trials retained only the 21 tables used for measurement. The nine-store restores also exposed an artificial 8 a.m. Eastern start to online ordering and a high concentration of return visits. Those patterns have no external behavioral acceptance target.

## Remaining checks

The four standard small databases were rebuilt from verified archives with the six indexes for benchmarking. Complete clean release restores and business audits on the indexed packages. Generate and measure both standard full variants and complete the [release procedure](release.md) for the entire matrix. Retain 1.2.0 as the published benchmark release. The local files under `build/release/budget200/` and `build/release/small-index-SxHACfpA/` are development evidence.
