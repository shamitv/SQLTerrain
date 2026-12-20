# Phase 15 status

Implementation state: In progress

[Plan](plan.md) · [Checklist](to-do.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

## 2026-12-20 · 15.1–15.4

Use the new release CLI with clean destinations. Preview archives exercise the complete delivery path. Only the standard preset can pass the publication gate.

The smoke matrix generated all four inputs three times each. Both engines loaded and restored both profiles and variants. The two preview sizes contained 781,987 and 1,209,430 rows. All 400 ordered SQL comparisons agreed. See the [verification notes](../../../../contract/v2/maintainer/verification.md). The offline source archive reproduced the small v01 preview manifest. The [capacity estimate](../14-calibration-and-scale/capacity.md) exceeds available local storage at the expected basket size. All 73 tests passed with PostgreSQL enabled. All eight preview archives and the maintainer source archive matched the final manifest. The dedicated development server stopped after verification.

Provide enough storage for the standard matrix, compare canonical records and recheck every restore. Keep 1.2.0 as the published release. [Release procedure](../../../../contract/v2/maintainer/release.md)

## 2026-12-20 · 15.1–15.4

The [200 GB run](../14-calibration-and-scale/validation-200gb.md) verified both standard small variants on SQLite and PostgreSQL. Each has 43,697,059 rows. All 74 tests passed. The corrected stock check and fresh complete readbacks supersede two canceled PostgreSQL restore queries. The dedicated cluster stopped cleanly. See `build/release/budget200/reports/validation.json`. Next provide storage for full standard repeat generation, all engine and package checks and the complete publication gate. Keep 1.2.0 as the release.

## 2026-12-20 · 15.2–15.4

The [2.0 index review](index-review.md) compared 100 worked queries and internal SQL with the [209-table catalog inventory](index-coverage.md). The four saved small restore reports agree on key order. Of 279 foreign keys, 63 have a complete leading key on the child table. The strongest candidates support shipment, receiving and order time lookups.

No database runs, index changes or release policy changes were made. The next release check still needs capacity for the full standard pair, both engines and fresh restores.

## Indexed rehearsal

**2026-12-20 · 15.2–15.4 · In progress.** Implemented [ranks 1–6](index-review.md#first-candidates-on-both-engines) after bulk insertion. The database, dump and report checks enforce the six definitions in addition to constraint indexes. The [coverage inventory](index-coverage.md) now records 65 complete foreign key prefixes on child tables.

- All 78 tests passed with `WAREHOUSE_TEST_POSTGRES=1 python3 -B -m unittest discover -s tests -v`. The tests include wrong or missing indexes, extra objects, stale reports and the unchanged 1.2.0 rules.
- Ran `tools.simulation.release` with the smoke preset through generation, two repeats, loading, restoration and verification. Local evidence is in `build/release/v2-index-preview-Z4Mj9jFM/maintainer/`. All eight archive hashes and the source archive hash matched `release-manifest.json`. The manifest retains `release: null`.
- SQLite 3.46.1 and PostgreSQL 16.15 agreed on both profiles and variants. All 16 original and restored reports matched the corresponding earlier input manifests and 209 table digests. All 400 ordered example results matched across engines and against `build/release/simulation/rehearsal/`. The discovery checks, kettle amounts and within-engine metadata comparisons passed.
- The validators rejected all eight earlier restore inventories and four earlier PostgreSQL dumps without the six indexes. The isolated test server was stopped.

Rebuild the standard small databases from verified inputs. Complete the standard full pair, measure [14.4](../14-calibration-and-scale/to-do.md) costs and repeat the [release checks](../../../../contract/v2/maintainer/release.md) with adequate storage for all eight indexed packages.

## 2026-12-20 · 15.2–15.4 · Standard small rebuild

Rebuilt both small variants from the four checksum-verified pre-index packages. Each held 43,697,059 rows. The [paired runs](../14-calibration-and-scale/index-benchmark/README.md) matched every expected ordered result on all 3,200 executions. The SQLite data hashes and all 209 PostgreSQL data sections per variant matched the original inputs. Re-exporting PostgreSQL in UTC reproduced the original timestamp text. The indexed metadata, PostgreSQL DDL, quick start, kettle results and ordinary documents passed their comparisons.

The [package checksums](../14-calibration-and-scale/index-benchmark/packages.json) cover the four indexed archives under `build/release/small-index-SxHACfpA/analyst/`. The review confirmed all four original archive hashes, all four indexed archive and payload hashes, the ordinary files and both PostgreSQL dump definitions. The private PostgreSQL server stopped after benchmarking. The run directory retains the cluster, SQLite files, UTC dumps, query plans and startup instructions. The earlier release evidence is unchanged.

The review also replayed the 100 examples once on each of the four retained SQLite copies. All 400 ordered results matched the earlier references. PostgreSQL review used the saved observations, metadata and dumps. These checks leave the original timing samples unchanged.

Complete fresh indexed release restores and business audits for both profiles. Standard full generation and the publication gate remain open.
