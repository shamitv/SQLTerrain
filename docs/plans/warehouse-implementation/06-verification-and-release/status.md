# Phase 06 status

Implementation state: Complete

Prerequisite: Phase 05 delivered the [eight verified databases](../../../../contract/v1.2/maintainer/database-handoff.md), parity reports, and metadata comparisons. Phase 03 supplies the historical cases, paired shipment interpretations, and independent evidence. Phase 04 supplies the full-profile coverage criteria.

Release: **1.2.0**, available in the workspace. See the [release handoff](../../../../contract/v1.2/maintainer/release-handoff.md).

Blockers: None known.

## Work log

| Date | Work and evidence | Next item |
| --- | --- | --- |
| 2026-12-03 | Wrote the [release plan](./plan.md) and [checklist](./to-do.md). No release artifact or verification run exists yet. | 06.1 |
| 2026-12-03 | Revised 06.1–06.5 after reviewing the information available to an analyst. The plan specifies paired data checks, an underdetermined case, and separate analyst, tutorial, and maintainer deliveries. Implementation and release checks remain open. | Start 06.1 after the phase 05 handoff. |
| 2026-12-03 | Aligned 06.2 with the phase 04 sales-feed migration. The release check now calls for measuring incomplete and duplicate coverage against settled receipts. | Start 06.1 after phase 05. |
| 2026-12-06 | Received the Phase 05 handoff for 06.1–06.2. All eight saved loads matched the accepted manifests, and paired metadata and ordinary documentation passed. The load guide records how to access and recheck the databases. | Start 06.1. |
| 2026-12-06 | Implemented the independent SQL checks, engine-specific archives, analyst guide, and separate tutorial for 06.1–06.5. The 33-test suite passed with PostgreSQL enabled. Repeat builds, readbacks, and clean archive checks are running under `build/release/work`. | Complete the release evidence run. |
| 2026-12-06 | Exercised 06.3 from clean destinations. Four extracted SQLite files and four restored PostgreSQL databases returned ten source systems and the sale-line key through the ordinary quick start. A separately generated small bundle reproduced both 9,000-cent tutorial results. The observed case rows and conclusions also match across engines for all four input datasets. | Complete 06.1, 06.2, 06.4, and 06.5. |
| 2026-12-06 | Completed 06.2. The eight retained databases passed canonical and business readbacks. Their pair comparison is in `build/release/work/reports/pairs-retained.json`, beside each engine's observations and reconciliations. | Finish repeat generation and verify full restores. |
| 2026-12-06 | Completed 06.1 and 06.4–06.5. Eight fresh builds matched all canonical hashes, eight clean archive destinations matched the retained loads, and paired SQL export and ordinary documentation audits passed. All 34 tests passed. Release manifest and separate maintainer and tutorial materials are under `build/release/1.2.0`. | Release complete. |
| 2026-12-12 | Reviewed 06.4–06.5 for the SQLTerrain rename. The [project overview](../../../../README.md) explains the paired datasets and the role of external benchmark teams. All eight analyst archives matched the SHA-256 hashes in `build/release/1.2.0/maintainer/release-manifest.json` and contained the expected analyst documentation. | Release complete. Keep the existing 1.2.0 archive names. |
| 2026-12-12 | Completed the 06.3–06.4 review of [worked SQL examples](../../../examples/difficulty_1.md). Extracted ten distinct queries per level and checked the links. All 800 read-only executions returned rows across both profiles and variants. SQLite 3.46.1 and PostgreSQL 16.15 agreed on all 400 result pairs after normalizing money and dates and allowing for rounding in fractional results. Independent SQLite checks confirmed web totals and zero net refund shifts across periods. Both release package tests passed and all eight analyst archive hashes matched the manifest. | Release complete. Repeat the query checks when the examples or catalog change. |
| 2026-12-13 | Reviewed 06.4–06.5 after revising the [README introduction](../../../../README.md). The [release handoff](../../../../contract/v1.2/maintainer/release-handoff.md) confirms 200 business tables and different shipment interpretations under identical schema and documentation. | Release complete. Recheck the overview at the next catalog change. |
