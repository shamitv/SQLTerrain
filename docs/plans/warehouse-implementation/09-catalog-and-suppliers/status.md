# Phase 09 status

Implementation state: Complete

[Plan](plan.md) · [Checklist](to-do.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

## 2026-12-20 · 09.1–09.4

Separate LLM-assisted wording from structured product rules. Use immutable reviewed files for offline builds. Dated prices, supplier changes and a clearance period govern trading.

The focused catalog tests reject invalid materials and exercise dated quotes and retirements. A full catalog pass at seed 2002 produced 5,997 unique ordinary SKU names and 238 ordinary suppliers in addition to the protected records. See `tests/test_sim_catalog.py` and `contract/v2/maintainer/content/approved.json`.

Review samples again before approving another content version. Keep the source mapping gap for the acquired till. [Next phase](../10-locations-and-people/plan.md)

## 2026-12-20 · 09.1–09.4

The bounded run recorded both variants in `build/release/budget200/reports/physical-profile.json`. The department counts were 39 kitchen, 36 dining, 36 bed and bath, 35 home decor and 34 storage SKUs. The two variants share the same catalog. Repeat the hierarchy check on the next content revision.
