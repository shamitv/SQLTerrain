# Phase 10 checklist

[Plan](plan.md) · [Status](status.md)

- [x] **10.1** Build the network.
- [x] **10.2** Create fictional households.
- [x] **10.3** Verify geography.
- [x] **10.4** Keep identities distinct.

**2026-12-20 · 10.1–10.4** The postal input covers 239 localities. Small preview checks identified 62 moves, 20 name changes and 36 shared households. Both accounts numbered 4817 remained distinct. See `tools/simulation/customer_checks.py`, `tests/test_sim_people.py` and the people source notes. The standard directory of 12,000 customers used 13 birth cohorts and produced 1,631 distinct initial given names including 68 profiles with accents. In small v01 the dated name and address joins preserved a $59.98 payment once on both engines. See the [worked observation](../14-calibration-and-scale/capacity.md#check-customer-history).

**2026-12-20 · 10.1–10.4** The standard small inputs had nine shops, one distribution center, 12,000 profiles, 1,118 name changes, 3,340 address changes and 312,073 recorded order addresses across all 50 states and DC.
