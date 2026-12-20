# Phase 13 status

Implementation state: Complete

[Plan](plan.md) · [Checklist](to-do.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

## 2026-12-20 · 13.1–13.4

Keep historical records separate from ordinary products. Derive eligible and captured days from dated feeds and opening schedules. Keep ingestion conventions, reconciliation and unresolved allocations private.

All four previews had the same ordinary table digests within each variant pair except for supplier updates. Separate receiving evidence supported 5 versus 3 units. Both $85 allocations survived. The test suite rejected changed receipt quantities, a backfilled observation and a leaked discount.

Require the same checks on the standard matrix. Investigate any new observations that identify the missing discount split. [Next phase](../14-calibration-and-scale/plan.md)

## 2026-12-20 · 13.1

`EXPLAIN QUERY PLAN` confirmed indexed lookups by return ID and web order ID in `tools/simulation/coverage.py`. All four SQLite preview audits matched their saved reports. In-memory pilot tests rejected missing return checks and a pickup dated before 2020. Next repeat coverage checks on the standard matrix.

## 2026-12-20 · 13.1–13.4

The [bounded run](../14-calibration-and-scale/validation-200gb.md) found one missing transmission among 12,416 eligible nights in 2015–19. Both engines preserved the five-unit and three-unit conclusions. Repeat on both full standard variants in Phase 15.
