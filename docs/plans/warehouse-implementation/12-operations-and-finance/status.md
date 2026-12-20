# Phase 12 status

Implementation state: Complete

[Plan](plan.md) · [Checklist](to-do.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

## 2026-12-20 · 12.1–12.4

Collection transfers physical stock only at handover. Shipment allocations drive issues, parcels, scans and charges. Books recognize each web unit on transfer and each refund on posting. Settlements can remain open.

Full smoke v01 and v02 each had 22,127 ordinary receipts, 1,789 posted refunds, 34 split dispatches and four outstanding web charges. The pilot distinguished a posted reversal from its settlement. See `tools/simulation/financial_checks.py` and `tests/test_sim_operations.py`.

Repeat these reconciliations after changes to tax, clearance, delivery or refund rules. Check larger volumes during Phase 15. [Next phase](../13-historical-evidence/plan.md)

## 2026-12-20 · 12.3–12.4

`tools/simulation/financial_checks.py` now scans refunds once and probes each return header. All four SQLite results matched `build/release/simulation/rehearsal/maintainer/reports/`. Removing the nine pilot refund instructions produced nine failures. Next compare PostgreSQL and standard-volume results in Phase 15.

## 2026-12-20 · 12.3–12.4

The [bounded run](../14-calibration-and-scale/validation-200gb.md) verified $86,536,377.16 in ordinary store payments against deposits and pending tenders on each engine and restore. Repeat the check on the full standard warehouse in Phase 15.
