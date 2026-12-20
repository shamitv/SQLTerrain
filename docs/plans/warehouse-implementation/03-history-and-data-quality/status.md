# Phase 03 status

Implementation state: Complete

**Prerequisite.** The v1 catalog identifies sources and grains. Phase 02 delivered both verified profile pairs and their [reference evidence](../../../../contract/v1/maintainer/reference-handoff.md).

**Next action.** Start **04.1** with the [Phase 03 handoff](../../../../contract/v1.1/maintainer/history-handoff.md).

**Blockers.** No additional blocker is known.

## Work log

- **2026-12-03** — Wrote the [phase plan](./plan.md) and [checklist](./to-do.md) against the warehouse brief. All implementation items remain open.
- **2026-12-03** — Reviewed 03.1 and added feed replays, late item mappings, and ambiguous promotion codes to the scenario register requirements. Start 03.1 after phase 02 hands off the reference dataset.
- **2026-12-03** — Revised 03.1 and 03.3–03.5 in the [plan](./plan.md) and [checklist](./to-do.md). The fixed examples disclosed their answers, so the handoff now calls for paired shipment feeds, tender reconciliations and a receipt with two defensible line-discount allocations. This session revised the requirements. Start 03.1 after phase 02.
- **2026-12-04** — Received the [reference handoff](../../../../contract/v1/maintainer/reference-handoff.md) for 03.1, including reproducible small and full variants, witness keys, and row-level checks. Start the dated scenario register.
- **2026-12-05** — 03.1 registered 12 cases and seven expected exceptions. The catalog validator accepts 38 tables in `1.1.0`; all 33 `1.0.0` table definitions compare equal. Both profile sizes are in scope for verification. Extend generation in 03.2 and 03.3.
- **2026-12-05** — 03.2 and 03.3 added explicit history generation, ordinary adjacent tier intervals, and evidence for intake replay, late mapping, legacy promotions, pickup, and a cross-channel return. Both small variants published 1,208,783 rows across 38 tables and passed disk-backed portable validation. Full build and small repeats are underway. Reconcile the emitted records in 03.4.
- **2026-12-05** — 03.4 and 03.5 compared the small repeats and verified 89,337 store receipts, 171 ordinary tier transitions, the $40.00 partial web refund, and exactly seven registered exceptions. Both controlled replay mutations passed the portable checker and failed the history audit. The default small build also matched the Phase 02 catalog, manifest, and physical dispatch evidence. All 24 unit tests passed. Finish full-volume validation and reconciliation.
- **2026-12-05** — 03.4 separately checked the release horizon and source windows. Six small-profile receipts for local account number 4817 join to twelve rows by bare number and six by source and number. Both small `1.0.0` variants matched their Phase 02 manifests, ordinary files, and physical dispatch evidence. Finish the full acceptance pair.
- **2026-12-05** — 03.4 reran the small acceptance checks after adding a full journal-balance audit and original-channel checks on returns. The common rows had 16,300 balanced journals, 702 store return lines, and one web return line. Continue with the full pair after portable validation.
- **2026-12-05** — 03.2–03.5 accepted the full pair after disk-backed validation and the history verifier. Each full variant contains 36,479,511 rows across 38 tables. The verifier checked 4,331,198 store receipts and 52,945 balanced journals, matched all seven registered exceptions, and recovered 5 versus 3 shipped units. Both small repeats matched, and 24 unit tests passed. The [handoff](../../../../contract/v1.1/maintainer/history-handoff.md) records both profiles and their evidence. Start 04.1.

**2026-12-20 · 03.3–03.5** The twelve historical cases still apply. The 2.0 checks scope counts to historical identifiers. All restored preview pairs preserved the unidentified allocation and supplier results. The kettle tutorial returned $90 twice. Continue the new work in [Phase 13](../13-historical-evidence/status.md).
