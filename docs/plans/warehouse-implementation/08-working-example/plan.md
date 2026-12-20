# Phase 08 · Working example

[Checklist](to-do.md) · [Status](status.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

**08.1 Make a small pilot.** Use a short 2023 window, two stores, one supplier, one family of towels and a few accounts. Start with a purchase order, a receiving record and stock lots. Use a minimal reviewed catalog until Phases 09 and 10 deliver production inputs.

**08.2 Follow the money and units.** Sell two $10 towels online for pickup. Reserve both, collect both and return one to the other store after month close. Record its condition, restock decision, refund, journal and independent settlement. Include an uncollected reservation and a normal cash sale as controls.

**08.3 Exercise the build path.** Use stable draws keyed by seed, entity, event and field. Keep ordinary draws independent of the discovery variant. Reuse disk staging in `reference_bundle.py`. Compare a clean run with an interrupted run followed by a fresh retry, and repeat with a different batch size.

**Handoff check.** Both engines show $20 of May web merchandise, no duplicate store sale, two units issued, one unit restocked if saleable, and a $10 June merchandise reversal. Check tax separately. Removing the clearing confirmation must change payment evidence while leaving the journal intact. Record elapsed time, peak memory and temporary disk use.

## Review on 2026-12-20

**08.1–08.3** Two stores trade in May and June 2023. Their towels share a style and vendor. Both guest and identified receipts use the retail engine. The broader catalog, calendar and protected observations stay available for regression checks.

One online purchase followed through a later return and processor confirmation. [Next phase](../09-catalog-and-suppliers/plan.md)
