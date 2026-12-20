# Phase 12 checklist

[Plan](plan.md) · [Status](status.md)

- [x] **12.1** Record each sale once.
- [x] **12.2** Fulfill by site.
- [x] **12.3** Follow returns.
- [x] **12.4** Close the books.

**2026-12-20 · 12.1–12.4** Full smoke v01 and v02 each had 22,127 ordinary receipts, 1,789 posted refunds, 34 split dispatches and four outstanding web charges. The pilot distinguished a posted reversal from its settlement. See `tools/simulation/financial_checks.py` and `tests/test_sim_operations.py`.

**2026-12-20 · 12.3–12.4** Confirmed unchanged refund and invoice reconciliations on four SQLite previews. The pilot rejected missing refund instructions and incorrect invoice quantities.

**2026-12-20 · 12.3–12.4** Both standard small variants matched on both engines. All 165,813 journals balanced. Of 148,793 refunds, 126 were awaiting settlement.
