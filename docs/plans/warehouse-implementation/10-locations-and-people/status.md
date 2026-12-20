# Phase 10 status

Implementation state: Complete

[Plan](plan.md) · [Checklist](to-do.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

## 2026-12-20 · 10.1–10.4

Check the opening calendar, service area, localities and dated memberships. Real city, state and ZIP tuples come from a fixed snapshot. The street lines, account holders and moves are fictional.

The postal input covers 239 localities. Small preview checks identified 62 moves, 20 name changes and 36 shared households. Both accounts numbered 4817 remained distinct. See `tools/simulation/customer_checks.py`, `tests/test_sim_people.py` and the people source notes. The standard directory of 12,000 customers used 13 birth cohorts and produced 1,631 distinct initial given names including 68 profiles with accents. In small v01 the dated name and address joins preserved a $59.98 payment once on both engines. See the [worked observation](../14-calibration-and-scale/capacity.md#check-customer-history).

Keep the service network and place reference aligned. Recheck moves and gifts on each reference build. [Next phase](../11-demand-and-supply/plan.md)

## 2026-12-20 · 10.1–10.4

The [bounded run](../14-calibration-and-scale/validation-200gb.md) matched real city, state and ZIP tuples and counted 55,429 scheduled shop days across both variants’ shared history. Of 948,577 identified store receipts, 858,561 matched the home ZIP in effect on the day. Review this geographic concentration before tuning travel behavior.
