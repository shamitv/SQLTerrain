# Phase 05 status

Implementation state: Complete

Prerequisite: Phase 04 delivered both verified profile pairs and their [catalog, manifests, and evidence](../../../../contract/v1.2/maintainer/expansion-handoff.md). The portable encoding and ordering rules remain the Phase 01 contract.

Next item: **06.1**, repeat generation for release verification. See the [database handoff](../../../../contract/v1.2/maintainer/database-handoff.md).

Blockers: None.

## Work log

| Date | Work and evidence | Next item |
| --- | --- | --- |
| 2026-12-03 | Wrote the [load plan](./plan.md) and [checklist](./to-do.md). Database loads and parity checks are future work. | 05.1 |
| 2026-12-03 | Revised 05.2, 05.4, and 05.5. The plan now requires eight loads, paired catalog comparisons, and a review of metadata visible to analysts. This entry records a planning review. | Start 05.1 after the phase 04 handoff. |
| 2026-12-05 | Received the [Phase 04 handoff](../../../../contract/v1.2/maintainer/expansion-handoff.md) for 05.1. Four `1.2.0` bundles passed portable validation and business reconciliation. The input catalog has 201 populated relations and a verified parent-first order. | Start 05.1. |
| 2026-12-06 | Implemented 05.1–05.3 with exact type round-trips, load preflight, fresh destinations, and SIGTERM rollback on both engines. The 32-test suite passed against SQLite 3.45.1 and the local PostgreSQL 16.15 control database. Both small SQLite loads matched their 201 per-table digests. | Complete 05.4 and 05.5. |
| 2026-12-06 | Completed 05.4–05.5. Eight databases matched their canonical manifests for every table, and all four paired metadata comparisons passed. The small databases hold 1,212,456 rows each and the full databases 36,506,316 rows each. Retained parity reports, manifest copies, the command log, and metadata comparison records under `build/database/checks/`. | Start 06.1. |
| 2026-12-06 | Reviewed 05.5 ordinary materials for the release. The type guide now uses $12.34 to illustrate integer cents. The Phase 5 acceptance reports retain the guide hash from that run. | Record the release guide hash in 06.4. |

**2026-12-20 · 05.2–05.5** The existing streaming loader accepts both catalog generations. The 2.0 audit runs separately on the same snapshot. The eight preview loads and their fresh restores passed canonical readback on SQLite and PostgreSQL. Continue the new work in [Phase 15](../15-simulation-release/status.md).

**2026-12-20 · 05.2, 05.4–05.5** The shared loader selects the index list by catalog version. The eight indexed 2.0 preview loads and their fresh restores matched all table digests. The same loader created no extra indexes for 1.2.0. The [standard run](../15-simulation-release/to-do.md) remains with Phase 15.
