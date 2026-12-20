# Phase 14 · Calibration and scale

[Checklist](to-do.md) · [Status](status.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

**14.1 Freeze the comparison.** Record series releases, periods, units, classifications and missing-data rules before tuning. The following bands are engineering targets in percentage points. Review each measured error separately. The national series approximate a broader market than Alder House.

| Indicator | Comparison from loaded records | Proposed tolerance |
| --- | --- | --- |
| Comparable-store growth | Annual change in net sales for stores trading throughout both years, against annual growth in [US furniture and home furnishings sales](https://fred.stlouisfed.org/series/MRTSSM442USN). | Within 2 points each eligible year. |
| Seasonality | Each month’s share of annual comparable sales against the same month’s share of unadjusted market sales. | Within 1 point for each eligible month. |
| Price changes | December-to-December change in a basket of equivalent goods against [household furnishings and operations CPI](https://fred.stlouisfed.org/data/CUUR0000SAH3). Use prior December weights and document replacements. | Within 2 points each eligible year. |
| Online adoption | Quarterly online share of merchandise sales against the [Census e-commerce share](https://fred.stlouisfed.org/data/ECOMPCTNSA). Count pickups as web sales. | Within 1.5 points after rollout. |

For the calibration runs, start with at least 20,000 comparable receipts per year for growth and seasonality, 5,000 purchases per quarter for online share, and matches covering 80% of prior basket spending for prices. These are the acceptance minimums. Link successive annual baskets as products retire. The [October 2025 price observation is missing](https://fred.stlouisfed.org/data/CUUR0000SAH3). Do not fill it with a fabricated reading.

**14.2 Separate growth drivers.** From 2003, compare locations under ownership throughout both years. Count reported temporary closures as zero activity and distinguish missing feeds. Normalize till definitions. Recognize store sales at checkout and web units at shipment or pickup for this comparison. Use merchandise after discounts, exclude sales tax and deduct each return once in its posting period against the original channel. Reconcile total change to comparable stores, new and acquired locations, exits and web. Keep acquisition effects outside the target. Require zero online sales before 2011. Report the 2011 launch year separately and begin quarterly targets in 2012.

For a target online share of 15%, $85 of forecast store sales would imply $15 of online sales. Translate that dollar goal into expected demand using typical online basket values. Verify the realized dollar share after fulfillment and returns.

**14.3 Tune the causes.** Fit price changes first, then visit rates, seasonal weights and channel choice. Do not apply inflation twice to nominal sales. Rerun stock allocation, fulfillment and finance after changing inputs. Never edit individual transactions to hit a target. Report each miss and adjust assumptions or volume before publishing.

**14.4 Size the profiles.** Start with fewer active stores, products and customers for development. Keep both standard profiles across all eras and allow larger configurations. Measure generation, load, verification, peak memory, temporary and final disk, and representative query times. Confirm that `ExpansionRows.once` and `verify_expansion.py` use bounded memory as the simulation grows. Set the defaults from measured costs and coverage.

**Handoff check.** Freeze denominators, sample minimums and tolerances before validation. Test the reference seed and independent seeds including one held back. Small samples must be flagged and cannot pass as verified. Increase volume if a required target lacks enough data. Record actual versus target, absolute error, eligible count and pass or fail by period at each supported scale.

Also inspect receipts per open store day including zeros, order times, price and basket distributions, 90-day repeat visits, stockouts, and median and 90th-percentile delivery and return times. Separate guests and incomplete follow-up. Treat the variants’ shared ordinary records as one statistical sample.

## Review on 2026-12-20

**14.1–14.4** Use frozen, unadjusted monthly sales, December CPI and quarterly online shares. Measure comparable cohorts independently of openings, acquisition and web. Trial projections are development evidence only.

Loaded-record measures, independent seeds, tolerances and profile resource estimates. [Next phase](../15-simulation-release/plan.md)

**2026-12-20 · 14.3–14.4** The [200 GB run](validation-200gb.md) confirms the fixed sample floors and tolerances across both scales. Keep full-chain simulation timings separate from full-chain warehouse and archive sizing.

**2026-12-20 · 14.4** The [index review](../15-simulation-release/index-review.md#cost-and-release-implications) distinguishes storage for SQLite index pages from PostgreSQL index builds during restore. Retain the existing full profile measurement requirement.

**2026-12-20 · 14.4** Include the six indexes in standard storage, load, restore and query measurements for both profiles. Use the [preview sizes](../../../../contract/v2/maintainer/verification.md#secondary-indexes-in-the-previews) only for smoke inputs.

**2026-12-20 · 14.4** For the [standard small comparison](index-benchmark/README.md), rebuild the verified pre-index databases, clone each one, then add the six indexes to the clone. Keep queries in difficulty order and alternate which copy runs first. Check the SQL hashes before timing and ordered results after each execution. Keep the standard full cost measurements open.
