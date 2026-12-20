# Phase 13 · Historical evidence

[Checklist](to-do.md) · [Status](status.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

**13.1 Apply dated recording rules.** Run the physical simulation throughout. Project only the fields and relationships available at the time. Replace sample limits in `expansion_rows.py` and `expansion.py` with eligibility by source, process, store and date. Measure eligible, captured and missing records separately. Check each dated rule as its producer lands in Phases 09–12. This phase verifies their interaction.

| Dates | Expected evidence |
| --- | --- |
| 2002–2008 | Till records, purchasing, receiving and monthly stock counts. |
| 2009–2014 | Loyalty, nightly feeds by site and web orders from 2011. Store 17 begins its nightly feed in 2014. |
| 2015–2019 | June 2016 till change, acquisition in 2018, local identities and late item mappings. |
| 2020–2025 | Store collection, cross-channel returns, split fulfillment, feed overlap and unsettled events. |

**13.2 Preserve the tutorial.** Keep the original pair of $90 kettle sales and the local tier boundary. Check the late return and the missing June 2 transmission against the June 4 observed zero. Never manufacture a missing close from the movement ledger.

**13.3 Test discovery with independent records.** Retain the same supplier question in both variants. Use multiple ordinary and partial deliveries plus separately observed receipts. In maintainer checks the open line must still yield 5 or 3 units. Confirm that the $85 basket still allows both $10/$5 and $5/$10 discount splits after every new join.

**13.4 Audit new evidence.** For each new case, document its question, scope, plausible readings, distinguishing observation and controls. Profile candidate keys by source and period. Inspect mappings, movements, promotions, refunds, descriptions and history tables for accidental answers. Keep unknown facts unknown where no record settles them.

**Handoff check.** Run the case register and ordinary coverage checks on both profiles, variants and engines. Scope exact fixture counts to the protected examples. Verify that an added duplicate shipment, a backfilled close or a leaked discount split makes the relevant check fail in a disposable test.

## Review on 2026-12-20

**13.1–13.4** Keep historical records separate from ordinary products. Derive eligible and captured days from dated feeds and opening schedules. Keep ingestion conventions, reconciliation and unresolved allocations private.

**2026-12-20 · 13.1** Materialize intake and reservation identifiers during the coverage checks. Preserve duplicate observations and the existing rollout dates.

Original discovery cases and measurable source coverage throughout the simulation. [Next phase](../14-calibration-and-scale/plan.md)

**2026-12-20 · 13.1–13.4** Compare the recorded business evidence independently of agreement on the 100 SQL examples.
