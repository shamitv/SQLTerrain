# Phase 12 · Operations and finance

[Checklist](to-do.md) · [Status](status.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

**12.1 Record each sale once.** Apply the valid offer, item price, quantity, currency, tax and tender. Support cash change and split tenders. Preserve the selling channel through later fulfillment. Use exact minor units and the source’s discount convention. Capture web payment evidence separately from store tenders.

**12.2 Fulfill by site.** Choose eligible shipping sites by stock, distance, service and cutoff. Model picking, packing, carrier acceptance, split shipments, delivery attempts and delayed or missing proof. For collection, reserve first and issue stock only on pickup. Release expired holds. Reconcile each ordered unit to its current state.

**12.3 Follow returns.** Vary return likelihood and delay by item and channel. Link each returned unit to the original line. Check intake condition at the accepting site, then restock, quarantine or write off. Distinguish a refund instruction, a posted credit and a processor settlement. Retain unresolved cases at the cutoff.

**12.4 Close the books.** Match supplier orders, received quantities and invoices. Generate tender clearing, journal lines and settlement batches at the level finance records. A return after close posts in the later open period. Compare grouped tender, bank and journal records independently.

**Handoff check.** For each channel reconcile units, net merchandise, tax, cash and returns before and after joining one-to-many records. Balance every journal. Exercise split and unsplit orders, an expired pickup, a failed delivery, a partial refund and a payment still pending on December 31, 2025. Future promises can remain open.

## Review on 2026-12-20

**12.1–12.4** Collection transfers physical stock only at handover. Shipment allocations drive issues, parcels, scans and charges. Books recognize each web unit on transfer and each refund on posting. Settlements can remain open.

**2026-12-20 · 12.3–12.4** Group refunds by the return ID on the refund record and look up each return header by its primary key. Keep the checks for missing instructions, unmatched invoices and pending settlements.

Units and money reconciled independently at each operational step. [Next phase](../13-historical-evidence/plan.md)

**2026-12-20 · 12.3–12.4** Keep pending payments in the reconciliations through the reporting cutoff.
