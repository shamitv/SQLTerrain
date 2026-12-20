# Phase 06 checklist

- [x] **06.1** Repeat each profile and realization build and compare checksums, shared schema, and full-profile table counts.
- [x] **06.2** Run tutorial, discovery, and phase 05 parity checks on all eight loads. Record shipment discrepancies and the open-line result, sales-feed coverage and overlap, and evidence for both the resolvable and underdetermined discount cases.
- [x] **06.3** Follow the ordinary analyst quick start and engine-specific load instructions from a fresh destination. Verify the worked sales example using the separate tutorial.
- [x] **06.4** Assemble analyst, tutorial, and maintainer materials. Compare the pair’s exposed DDL and ordinary docs, inspect exported comments, views, names, and package contents for disclosed solutions, and exercise the full rebuild recipe and manifests.
- [x] **06.5** Record package locations, exact release inputs, eight sets of observed results, and any limitations in the maintainer release evidence and phase status.

See the [plan](./plan.md) and [status](./status.md).

The [Phase 05 handoff](../../../../contract/v1.2/maintainer/database-handoff.md) provided the eight load targets used in **06.2**.

The [release build guide](../../../../contract/v1.2/maintainer/release-build.md) describes archive creation and acceptance.

The [release handoff](../../../../contract/v1.2/maintainer/release-handoff.md) records the completed checks. The 2026-12-12 review of **06.4–06.5** confirmed that all eight Alder House archives still match the manifest after the SQLTerrain rename.

**2026-12-12 · 06.3–06.4.** Verified all 100 worked queries from [Level 1](../../../examples/difficulty_1.md) through [Level 10](../../../examples/difficulty_10.md) on both engines, profiles and variants. All eight analyst archives still match the release manifest. Recheck the examples alongside the next catalog change.

**2026-12-13 · 06.4–06.5.** Checked the README introduction against the 1.2.0 release handoff. Recheck the table count when the catalog changes.

**2026-12-13 · 06.3–06.4.** Verified the README counts for documented scenarios and worked queries. Recheck them when the scenario register, expansion cases or example set changes.

**2026-12-13 · 06.3–06.4.** Reviewed all 100 staff requests against their queries and interpretations. Confirmed five corporate and five operational requests per level, 38 working links and matching results for all 400 cross-engine comparisons. Repeat the role, scope and database checks when examples or source tables change.

**2026-12-13 · 06.3–06.4.** Verified the README amounts, counts and links for the [dispatch dashboard](../../../examples/difficulty_9.md#1-validate-web-sales-on-the-dispatch-dashboard) and [refund confirmations](../../../examples/difficulty_10.md#8-decide-when-support-can-confirm-a-refund). Recheck the figures and section links when these queries, headings or release inputs change.

**2026-12-20 · 06.2–06.5** The original packaging defaults and published figures remain on 1.2.0. Version 2.0 supplies separate ordinary documents. Examples 5.7, 8.8 and 10.2 now aggregate before joining. All three matched their previous results on 1.2.0 small v01 and the 2.0 preview. The preview produced 400 matching cross-engine comparisons. Continue the new work in [Phase 15](../15-simulation-release/status.md).

**2026-12-20 · 06.3–06.4.** Verified examples 5.9, 7.7 and 8.8 against their previous SQL on all four retained 1.2.0 SQLite databases and all four 2.0 previews. Keep the cross-engine replay in [Phase 15](../15-simulation-release/status.md).

**2026-12-20 · 06.3–06.4.** Verified 10.6 against its previous SQL on four 1.2.0 SQLite databases, four 2.0 previews and the 2.0 standard small v01 restore. Repeat the PostgreSQL comparison in [Phase 15](../15-simulation-release/status.md).

**2026-12-20 · 06.4** The [dump tests](../../../../tests/test_sim_index_dump.py) cover both policies. Use the versioned check again on the standard 2.0 exports.

**2026-12-20 · 06.3–06.5.** Verified the [benchmark quick start](../../../../contract/v1.2/maintainer/benchmark-quick-start.md) from a clean checkout and the small profile of the release procedure on both engines. All [100 worked queries](../../../examples/README.md) matched across engines for each variant. Repeat these checks when the guides, examples or catalog change.
