# Phase 11 status

Implementation state: In progress

[Plan](plan.md) · [Checklist](to-do.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

## 2026-12-20 · 11.1–11.4

Route visits through local sessions, campaigns and the dated range. A rolling forecast uses completed issues. Partial supplier deliveries, holds and transfers affect availability. Pending customer events use a private SQLite queue read in groups of 256. Supplier arrivals use a short forward calendar.

Both previews covered 24 calendar years. `tests/test_simulation.py` exercises closure, daylight saving time, a delayed lot and a competing hold. The SQL audit recomputes lot balances and every reported ordinary close. Rebuilding all four previews after the queue change produced identical manifests.

Measure the largest run before increasing defaults. Retry an interrupted build from its seed. [Next phase](../12-operations-and-finance/plan.md)

## 2026-12-20 · 11.3–11.4

`EXPLAIN QUERY PLAN` confirmed that `tools/simulation/audit.py` now probes an index for each receipt. All four SQLite audits matched the saved previews. The audit rejected an altered invoice quantity in a disposable pilot copy. Next measure the largest run under 11.4.

## 2026-12-20 · 11.2–11.4

PostgreSQL 16.15 used a nested loop over 93,115 invoice matches with the first-row limit. On temporary copies the count took 1.08 seconds before collecting planner statistics and 0.83 seconds afterward. It returned zero, one and two failures as a quantity was changed and then another receipt link removed. See `tests/test_simulation.py` and `build/release/budget200/logs/countcheck.log`. Next compare the updated checks on the clean restores and review the hourly order distribution.

## 2026-12-20 · 11.3–11.4

The [200 GB validation](../14-calibration-and-scale/validation-200gb.md) processed the entire 120-store calendar three times. The revised stock check passed on the four nine-store restores and took 20–23 seconds on PostgreSQL. The next check is to persist and verify the entire 120-store history at all grains.
