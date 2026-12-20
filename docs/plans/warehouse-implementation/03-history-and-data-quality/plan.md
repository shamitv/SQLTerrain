# Phase 03 · Historical behavior and data quality

Extend the connected reference dataset from phase 02 into one warehouse that contains all four eras of Alder House. Preserve what the source recorded, including enough context to explain disagreements between reports. The [warehouse design brief](../../../warehouse-design.md) defines the cases below.

## Work and deliverables

1. Build a dated scenario register for maintainers against the phase 01 catalog. Record the cause, source, affected grain, effective window, example keys, competing interpretations, and expected analytical result. Preserve the named tutorial records across realizations. Use other stores, sources, and periods for discovery cases.
2. Add era-aware generation rules. Generate store receipts and monthly counts in the early years, then loyalty versions, web orders, and nightly stock only from their source or store start dates. Apply the till cutover to original-chain stores, retain acquired-chain source keys, and introduce pickup and cross-channel returns in the final era.
3. Generate the cases below along with unaffected comparison records. Keep the source amounts, dates, and identifiers available alongside the evidence an analyst needs to reconcile them.
4. Verify the generated logical records before a database is loaded. Match expected exceptions to their exact keys, period, and symptom. Check the rest of the dataset against its declared rules. As a control, remove an expected exception and introduce an unexpected one in disposable test copies. Each change must make the appropriate check fail.

## Required observations

| Case | Evidence from generated records |
| --- | --- |
| Till cutover | For the original chain, the May 31, 2016 kettle line stores $100 gross and a $10 discount. The June 1 line stores $90 net and a $10 discount. Comparable net sales equal $90 each. A separate older promotional line with missing discount yields unknown net sales. |
| Loyalty history | A member’s May 31 purchase joins to Silver. At the June 1 change boundary the member joins to Gold exactly once. Check the sale timestamp against the inclusive start and exclusive end of each tier version. |
| Missing close | For store 17 and the example kettle, June 1 and June 3, 2016 have closing rows. The missed June 2 feed produces a gap. A separate observed zero balance lets an analyst distinguish an empty shelf from a missing observation. |
| Acquisition | Customer number 4817 occurs in two source systems for different people. A join on the bare number conflates them. Source-qualified keys preserve both accounts and the mapping evidence supports separate identities. |
| Late return | Trace a June refund to a May sale after May closed. Show the change in May net sales when attributed to the sale month and show the June ledger entry for the same refund. |

Add representative feed problems as the source systems expand. For a replayed shipment feed, retain the two arrivals and enough source identity to count the shipment once. For a late product mapping, preserve the unresolved source item in the original load and its later match. For a legacy promotion code, distinguish a blank from an explicit no-promotion value where the source allows it. Give each case a cause, affected rows, and an expected reconciliation in the scenario register.

## What the records must let an analyst discover

Generate two reproducible realizations with identical analyst-visible schema and ordinary documentation. In both, an analyst can ask how many units a partner has reported shipping on an open order line. For a selected source and time window, one feed reports units in each shipment event and the other reports units shipped to date on that line. The following are maintainer checks for the warehouse inputs.

- **Shipment quantities.** Use several completed lines with multiple partial shipments to one destination, alongside single-shipment lines and an unaffected source or period. For example, when 2 units and then 3 units leave the warehouse, the two viable source encodings are events of 2 and 3 or events of 2 and 5. In both realizations the destination records receipt of 5 units independently from the outbound feed. Group by source and period, resolve any replayed events, and compare the sum and the last reported quantity per line with receipts after closure. Both readings fit a single shipment. Across split lines, only one reconciles in each realization, and the supported reading reverses. The analyst-visible names, comments, and guides must work equally well for either realization.
- **An open order line.** In that same partner feed and period, preserve one line for at least 5 ordered units with dispatch observations of 2 and then 3 in both realizations. Its goods are in transit, with no destination receipt or separate shipped total yet. Applying the convention inferred from completed peers yields 5 units reported shipped for the incremental feed and 3 for the cumulative feed. The received quantity is a separate question.
- **Acquired-store sales.** Provide ordinary discounted and undiscounted sales across the acquired tills and an unaffected source or period. For comparable, fully settled receipts, account for taxes, tender splits and change. Reconcile receipt lines to the tender amounts under both gross and net readings of the recorded line amount. Undiscounted receipts fit either. Multiple discounted receipts show which reading reconciles in the relevant source and period.
- **Lost discount allocation.** Include a fully settled receipt with at least two eligible lines whose discounts were lost and only the aggregate discount recoverable from the receipt and tenders. Demonstrate two different allocations that respect each line’s price, yield the same settlement, and give the requested line different net values. Check all analyst-visible records, including promotion and accounting detail, for evidence that would resolve the allocation. The receipt total is recoverable and the exact line net is unknown.

## Exit and handoff

Repeat each small-profile realization with the same inputs. Retain the comparison groups, competing query results, and independent receipts or tenders that establish each conclusion. Keep the evidence and generator rules in the maintainer handoff to phase 04. Ordinary rows and source descriptions must suffice to reproduce the findings.

Track the work in the [checklist](./to-do.md) and [status record](./status.md). Follow the [update procedure](../README.md) after each work session.

## Phase 02 handoff

**2026-12-04 · 03.1.** The [verified v1 reference pairs](../../../../contract/v1/maintainer/reference-handoff.md) supply build recipes, fixed witness identifiers, independent receipts and tenders, and results for both profile sizes. Begin the scenario register with the small pair, including the store-wide scope of store 17’s missed stock close.

## Implementation records

**2026-12-05 · 03.1.** The [scenario register](../../../../contract/v1.1/maintainer/scenarios.json) records the four eras, competing interpretations, independent observations, and exact expected exception keys. The additive `1.1.0` catalog keeps existing table definitions and adds five intake and fulfillment tables. Acceptance repeats both small variants and verifies each full variant once.

**2026-12-05 · 03.2 and 03.3.** Select the versioned extension with `--catalog-version 1.1.0`. Ordinary tier transitions and legacy codes use stable coordinates. Both variants share the added intake, item mapping, promotion, reservation, pickup, and cross-channel return records. The [build guide](../../../../contract/v1.1/maintainer/history-build.md) gives the acceptance commands.

**2026-12-05 · 03.4.** The [history verifier](../../../../tools/verify_history.py) checks exact observed exception keys and independently reconciles shipments, tender, tier, stock, and journal records. Common tables are checked after their hashes match across the variants. Both variants' logical shipment messages are reconciled separately. The replay controls reseal a modified table in disposable copies and pass portable validation before the history audit rejects each change.

**2026-12-05 · 03.4 and 03.5.** Check the manifest horizon independently of source activation. Profile the account collision at receipt grain with both bare-number and source-qualified joins. Both legacy `1.0.0` small manifests and analyst packages match their Phase 02 outputs.

**2026-12-05 · 03.4.** Verify each journal balances and each return line refers to one original channel. Check web returns against the 2020 store-counter start and match the named partial refund to its originating web line and its journal.

**2026-12-05 · 03.2–03.5.** Both `1.1.0` profile pairs passed portable validation and business reconciliation. The small repeats matched, and the full variants each contain 36,479,511 rows. The [Phase 04 handoff](../../../../contract/v1.1/maintainer/history-handoff.md) records the recipes, verified results, and scenario keys that the expansion must preserve.

**2026-12-20 · 03.3–03.5** The twelve historical cases still apply. The 2.0 checks scope counts to historical identifiers. All restored preview pairs preserved the unidentified allocation and supplier results. The kettle tutorial returned $90 twice. Continue the new work in [Phase 13](../13-historical-evidence/status.md).
