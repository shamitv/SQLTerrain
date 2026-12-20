# Phase 15 checklist

[Plan](plan.md) · [Status](status.md)

- [ ] **15.1** Repeat the builds. Repeat the full standard pair and compare each table digest. Small passed.
- [ ] **15.2** Test both engines. Run all 100 queries against the indexed standard databases for both profiles and variants.
  - **2026-12-20 · 15.2** Both indexed small pairs matched all 100 [ordered answers](../14-calibration-and-scale/index-benchmark/README.md). Repeat on fresh release restores, including full.
- [ ] **15.3** Inspect the analyst experience. Compare the six index definitions, exported metadata and ordinary text for the standard matrix.
  - **2026-12-20 · 15.3** Small metadata, dump DDL and ordinary package contents agreed within each engine. Check the full packages and compare across profiles.
- [ ] **15.4** Test delivery. Package and restore all eight indexed standard databases and verify the complete release.
  - **2026-12-20 · 15.4** All four indexed small [benchmark packages](../14-calibration-and-scale/index-benchmark/packages.json) passed archive, payload and ordinary file checks. Clean release restores and the full business audits remain open.
  - 2026-12-20 · 15.2–15.4. The [indexed rehearsal](status.md#indexed-rehearsal) passed on both engines. Earlier standard small results predate the six indexes. Reuse the verified portable inputs in fresh destinations.

**2026-12-20 · 15.1–15.4** The smoke matrix generated all four inputs three times each. Both engines loaded and restored both profiles and variants. The two preview sizes contained 781,987 and 1,209,430 rows. All 400 ordered SQL comparisons agreed. See the [verification notes](../../../../contract/v2/maintainer/verification.md). The offline source archive reproduced the small v01 preview manifest. The [capacity estimate](../14-calibration-and-scale/capacity.md) exceeds available local storage at the expected basket size. All 73 tests passed with PostgreSQL enabled. All eight preview archives and the maintainer source archive matched the final manifest. The dedicated development server stopped after verification.

**2026-12-20 · 15.1–15.4** Three small builds per variant, four verified clean restores, identical ordinary metadata and 200 matching query results are recorded in the [run report](../14-calibration-and-scale/validation-200gb.md). All four tasks await the full standard matrix.
