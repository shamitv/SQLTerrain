# Phase 03 status

Implementation state: In progress

**Prerequisite.** The v1 catalog identifies sources and grains. Phase 02 delivered both verified profile pairs and their [reference evidence](../../../../contract/v1/maintainer/reference-handoff.md).

**Next action.** Extend generation and emit the new witnesses in **03.2** and **03.3**.

**Blockers.** No additional blocker is known.

## Work log

- **2026-12-03** — Wrote the [phase plan](./plan.md) and [checklist](./to-do.md) against the warehouse brief. All implementation items remain open.
- **2026-12-03** — Reviewed 03.1 and added feed replays, late item mappings, and ambiguous promotion codes to the scenario register requirements. Start 03.1 after phase 02 hands off the reference dataset.
- **2026-12-03** — Revised 03.1 and 03.3–03.5 in the [plan](./plan.md) and [checklist](./to-do.md). The fixed examples disclosed their answers, so the handoff now calls for paired shipment feeds, tender reconciliations and a receipt with two defensible line-discount allocations. This session revised the requirements. Start 03.1 after phase 02.
- **2026-12-04** — Received the [reference handoff](../../../../contract/v1/maintainer/reference-handoff.md) for 03.1, including reproducible small and full variants, witness keys, and row-level checks. Start the dated scenario register.
- **2026-12-05** — 03.1 registered 12 cases and seven expected exceptions. The catalog validator accepts 38 tables in `1.1.0`; all 33 `1.0.0` table definitions compare equal. Both profile sizes are in scope for verification. Extend generation in 03.2 and 03.3.
