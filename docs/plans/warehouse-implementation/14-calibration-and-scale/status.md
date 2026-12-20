# Phase 14 status

Implementation state: In progress

[Plan](plan.md) · [Checklist](to-do.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

## 2026-12-20 · 14.1–14.4

Use frozen, unadjusted monthly sales, December CPI and quarterly online shares. Measure comparable cohorts independently of openings, acquisition and web. Trial projections are development evidence only.

Projected standard-small trials at seeds 2002, 2003 and 94117 passed all 378 comparisons per seed with maximum comparable-growth error of 0.789 percentage points. Preview volume is below the sample floors. See the [measured errors and resources](../../../../contract/v2/maintainer/verification.md). The [local storage estimate](capacity.md) projects 1,090 GiB for selected sales tables under the $40 basket assumption. This volume had 834 GiB free.

Use a larger release volume or stage and verify one pair at a time on separate volumes. Measure the full standard profile across the same seeds before approving it. [Next phase](../15-simulation-release/plan.md)

## 2026-12-20 · 14.3–14.4

The [bounded run](validation-200gb.md) exercised seeds 2002, 2003 and 94117 at both standard scales. Maximum comparable-store growth errors were 0.789 points in small and 0.462 in full. The current small trials reproduced their prior statistics. See `build/release/budget200/reports/periods.csv` and `annual-changes.csv` for every point and contribution. The online ordering window and local customer concentration warrant separate review. Next measure all 209 tables for the full profile on a larger release volume. Keep Phase 15 open.

## 2026-12-20 · 14.4

The [static index review](../15-simulation-release/index-review.md#first-candidates-on-both-engines) used recorded small restore counts to compare the number of entries that candidate indexes would add. No new resource measurements were taken. The full standard build still needs storage and query measurements across all 209 tables.

**2026-12-20 · 14.4** Across both variants, SQLite index pages added 7,458,816 bytes to small and 10,645,504 to full in the smoke run. Restored PostgreSQL indexes occupied 3,170,304 and 4,423,680 bytes respectively. See the [measurement method](../../../../contract/v2/maintainer/verification.md#secondary-indexes-in-the-previews). Earlier standard costs predate these indexes. Measure the indexed standard matrix with Phase 15 once storage permits.

## 2026-12-20 · 14.4 · Standard small benchmark

The [paired benchmark](index-benchmark/README.md) covered all 100 examples before and after indexing. Summed median times averaged across the variants fell from 27.159 to 26.685 seconds on SQLite and from 34.576 to 33.850 seconds on PostgreSQL. Indexes added 281.13 MiB and 77.54 MiB per database respectively. The [individual observations](index-benchmark/samples.csv) include warm-ups, three timed runs, plans' index names and ordered answer digests.

The review matched all 3,200 timings to the four original logs in `build/release/small-index-SxHACfpA/bench/` and checked the SQL hashes against the current examples. The [runner](index-benchmark/run.py) now flags a missing SQL hash map or incomplete set of answers before timing. The variant label controls the order of execution. Check the source manifests to identify each database.

Review the 6.6 join plans before changing the example or physical definitions. Measure full profile costs separately. Neither these small timings nor the calibration trials establish full warehouse performance.
