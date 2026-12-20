# Six indexes on the standard small warehouse

SQLTerrain 2.0.0 · Seed 2002 · 2026-12-20 · [Index definitions](../../../../../contract/v2/database-types.md#secondary-indexes)

**With the six indexes, the sum of median query times fell by 1.74% on SQLite and 2.10% on PostgreSQL in this run.** The benefit was concentrated in selective lookups. All 3,200 executions, including warm-ups, matched the previously verified column names, row counts and ordered answers. Each set of 100 returned 701,877 rows in total. Examples 5.2, 5.9 and 8.6 were empty throughout.

[Compare all 100 examples](comparison.csv) · [Inspect individual samples and result digests](samples.csv) · [Package checksums](packages.json)

## Time for all 100 queries

Each row sums the per-query medians of three measured executions. The mean gives the two variants equal weight. Percentages use the unrounded values. A negative change means less time.

| Engine | Variant | Before | After | Change |
| --- | --- | ---: | ---: | ---: |
| SQLite | v01 | 27.299 s | 26.829 s | −1.72% |
| SQLite | v02 | 27.018 s | 26.541 s | −1.76% |
| SQLite | **Mean** | **27.159 s** | **26.685 s** | **−1.74%** |
| PostgreSQL | v01 | 34.575 s | 33.937 s | −1.85% |
| PostgreSQL | v02 | 34.576 s | 33.762 s | −2.35% |
| PostgreSQL | **Mean** | **34.576 s** | **33.850 s** | **−2.10%** |

SQLite named a new index in 23 estimated plans. Those queries went from 5.029 to 4.515 seconds combined, down 10.22%. PostgreSQL named a new index in 22 plans. Those queries went from 3.267 to 2.560 seconds, down 21.63%. The sets differ between engines. Each engine selected the same indexes in both variants. The remaining examples include [10.3](../../../../examples/difficulty_10.md#3-trace-store-payments-from-the-till-to-the-bank), which took 25% of baseline SQLite time and 36% of baseline PostgreSQL time. Its plan stayed the same.

## Where the plans mattered

These times are milliseconds per example, averaged across the two variant medians. The six indexes changed together. Plan choices help explain the measurements, but this comparison cannot isolate the effect of an individual index.

| Example | SQLite before → after | PostgreSQL before → after | Plan observation |
| --- | ---: | ---: | --- |
| [3.10 · December receipts](../../../../examples/difficulty_3.md#10-find-examples-for-returns-training) | 94.93 → 2.14 | 78.37 → 8.28 | SQLite used a covering date index on sale lines. PostgreSQL used a bitmap index scan. |
| [5.3 · Store and date coverage](../../../../examples/difficulty_5.md#3-check-coverage-before-comparing-stores) | 21.80 → 0.044 | 19.00 → 0.43 | Both used the store and trading date index on daily inventory. This is a large ratio on a small absolute cost. |
| [9.9 · Split payments](../../../../examples/difficulty_9.md#9-reconcile-split-payments-to-basket-totals) | 338.53 → 208.51 | 165.73 → 126.53 | The sale line date index helped a month of activity. This was the largest SQLite saving. |
| [3.3 · Receipt coverage](../../../../examples/difficulty_3.md#3-check-receipt-coverage-for-a-repeat-purchase-report) | 89.25 → 120.03 | 43.41 → 10.30 | SQLite added a temporary B-tree for grouping after the receipt date lookup. PostgreSQL used a bitmap index scan. |
| [6.6 · Single-unit orders](../../../../examples/difficulty_6.md#6-size-a-trial-for-single-unit-orders) | 37.00 → 132.17 | 43.15 → 54.91 | SQLite switched to scanning order lines, looking up orders and grouping with a temporary B-tree. PostgreSQL switched from a parallel hash join to a serial hash join with an index-only scan on orders. |

For a consistent difference of at least 10% **and** 10 ms in each variant, SQLite had 11 faster and three slower queries. PostgreSQL had 15 faster and one slower. This threshold helps identify cases worth inspecting. It is not a significance test.

**Investigate 6.6 first.** It was the only query meeting that slowdown threshold on both engines. It also shows how an index can change a plan even when SQLite does not name that index in the final plan. The receiving index appeared only in SQLite 9.5, which went from 239 to 262 ms. PostgreSQL never chose it for these examples. Test targeted order-line lookups before deciding whether to keep it. The published examples do not capture every warehouse workload.

## What changed between copies

Both variants have 43,697,059 rows across 209 tables. They share the same commercial history and differ in one supplier feed. Treat them as two checks on the same workload. The source was the [previous standard small run](../validation-200gb.md). The logical catalog, input settings, 209 manifest entries and all 100 SQL hashes matched the corresponding evidence. The four input archives matched their recorded SHA-256 digests.

- **SQLite 3.46.1** rebuilt each extracted snapshot with `VACUUM INTO`. The rebuilt database was copied before adding the six indexes. This keeps the compacted table layout identical within each pair. Both copies passed `PRAGMA quick_check`. The SQLite shell's `.sha3sum` over the data matched for the original, baseline and indexed database of each variant. All 209 indexed table counts matched the manifest. Both copies used the shipped defaults, including automatic indexes and no stored planner statistics.
- **PostgreSQL 16.15** restored each verified SQL dump into a fresh UTF-8 database, then ran `VACUUM ANALYZE` before cloning with `CREATE DATABASE ... TEMPLATE`. Only the clone received the extra indexes. The two copies had identical `pg_stats` contents for the warehouse. The private test server used 1 GiB of shared buffers, disabled autovacuum during the run and completed a checkpoint before timing. The initial exports displayed instants in the host time zone. The final UTC exports matched every original `COPY` section's columns, row count and data digest.

The live schema checks accepted the original constraints in every baseline and exactly six additional nonunique indexes in every indexed database. Within each engine the indexed metadata matched across variants. Both PostgreSQL dumps passed the index validator and had matching schema digests. The quick start, 2016 kettle tutorial, ordinary documents and compressed package contents passed their checks.

## Index storage

Both variants had the same index sizes. SQLite totals come from `dbstat` and PostgreSQL totals from `pg_relation_size`. The increase in database size matched the sum of all six indexes on each copy. PostgreSQL SQL exports carry only the index definitions. See [package checksums, input digests and byte counts](packages.json).

| Indexed table | SQLite MiB | PostgreSQL MiB |
| --- | ---: | ---: |
| `outbound_shipment_line` | 14.86 | 15.39 |
| `goods_receipt_line` | 5.59 | 4.73 |
| `web_order` | 18.21 | 17.84 |
| `store_sale_line` | 138.91 | 20.81 |
| `store_sale_receipt` | 85.66 | 13.09 |
| `store_inventory_daily` | 17.89 | 5.68 |
| **Total per database** | **281.13** | **77.54** |

## How the timings were measured

The [runner](run.py) reads the 100 SQL blocks in [difficulty order](../../../../examples/) without rewriting them. The host has eight logical CPUs on a Core i3-13100T and 37 GiB RAM. The database workloads ran one at a time after rebuilding, packaging and verifying the copies.

1. Open one read-only connection per copy. Disable Python SQLite statement caching and psycopg automatic preparation. Set the PostgreSQL session to UTC. Record estimated plans outside the timer.
2. For each query, warm up each copy once. Then make three measured passes on each copy. Alternate the first copy on every pass, on adjacent queries and between variants. Do not flush the operating system cache.
3. Measure from `execute` through `fetchall` using a monotonic nanosecond timer. This includes planning, execution, result transfer and Python driver decoding. Outside the timer, compare column names, row counts and ordered normalized result hashes to the independent [earlier run](../validation-200gb.md#delivery-and-verification) on every execution. Prior combined engine timings are excluded.
4. Take each query's median of three runs, then average the two variant medians. A suite time sums the 100 resulting values. Time saved is baseline minus indexed time. Speedup divides baseline by indexed time. Small changes can reflect cache state and host activity. The examples have equal weight, regardless of how often analysts might run them.

## Replay the benchmark on the retained databases

The local run directory is `build/release/small-index-SxHACfpA/`. The `analyst/` directory contains the four indexed packages. The `databases/` directory contains the SQLite comparisons and final PostgreSQL SQL exports. Raw observations and query plans are in `bench/`, with inventory and export checks in `reports/`. The earlier standard inputs and answer files are in `build/release/budget200/`.

These local files are outside Git. Match both copies to the same verified input using the manifest and archive hashes in [packages.json](packages.json). The two variants give identical answers to all 100 examples. The `--variant` flag labels the run and controls which copy goes first. It cannot identify the underlying data.

The `--reference` file is the earlier run’s verified answer report. It extends the ordinary `tools.simulation.examples` report with a `query_sha256` map keyed by query ID. To prepare a new reference, record the SHA-256 of each UTF-8 SQL string returned by `tools.simulation.examples.queries()` at the time you verify the answers. The runner checks these hashes before timing.

Run the following command from the repository root for each variant. Select a new output file for each run. For PostgreSQL, set libpq to the local test server, use `--engine postgresql` and pass database names such as `small_v01_before` and `small_v01_after` in place of the two file paths.

```sh
run=build/release/small-index-SxHACfpA
v=v01
PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" python3 docs/plans/warehouse-implementation/14-calibration-and-scale/index-benchmark/run.py \
  --engine sqlite --variant "$v" \
  --before "$run/databases/small-$v-before.sqlite" --after "$run/databases/small-$v-after.sqlite" \
  --reference "build/release/budget200/reports/examples-small-$v.json" \
  --output "$run/bench/repeat-sqlite-$v.jsonl"
```

This benchmark covers the standard small profile. The [release procedure](../../../../../contract/v2/maintainer/release.md) still requires fresh restores and full business audits for the indexed packages and the complete standard full matrix.
