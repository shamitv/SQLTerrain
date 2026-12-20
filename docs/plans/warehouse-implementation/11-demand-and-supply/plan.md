# Phase 11 · Demand and supply

[Checklist](to-do.md) · [Status](status.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

**11.1 Build the calendar.** Start each day with prior balances, open orders, scheduled receipts, holidays, business hours, campaigns and store disruptions. Key events by UTC instant, dependency order and stable ID. Assign trading dates in the relevant local zone. Keep the 2002–2025 horizon inclusive.

**11.2 Generate shopping visits.** Estimate traffic from store maturity, local calendar, channel, campaigns and seasonal demand. Start with a negative binomial count model that allows extra variation between days. Draw visits within local hours, then choose repeat customers by purchase history and travel distance. Choose a main product by need and popularity. Add related items with probabilities that depend on category and price.

**11.3 Forecast and replenish.** Use earlier demand, lead times and safety stock to decide when to order. Round to supplier packs. Set promises before drawing delays, partial deliveries, inspection outcomes and actual receipts. Allocate available lots in receipt order. When stock runs out, permit substitutions, a different site, backorders or lost demand as appropriate.

**11.4 Separate plans from outcomes.** Extend the event logic in `reference_population.py` and `expansion_supply.py`. Never read future realized sales to fill a shortage. Keep missed purchases internal unless a business system observed them. Persist pending events and process them in bounded batches. Move duplicate detection and checks that read entire tables onto disk before the first full run.

**Handoff check.** Compare a normal week with a delayed delivery. The delay must affect availability and subsequent sales or substitutions. Check that available stock excludes holds, physical stock changes only on movements and no unit is sold twice. Test opening day, midnight, a holiday closure and a retired product.

## Review on 2026-12-20

**11.1–11.4** Route visits through local sessions, campaigns and the dated range. A rolling forecast uses completed issues. Partial supplier deliveries, holds and transfers affect availability. Pending customer events use a private SQLite queue read in groups of 256. Supplier arrivals use a short forward calendar.

**2026-12-20 · 11.3–11.4** Materialize invoice matches during the receipt audit so SQLite can index the receiving ID and line number. Preserve each match and the existing warehouse schema.

Seasonal visits, stock-aware orders and forecast-driven replenishment. [Next phase](../12-operations-and-finance/plan.md)

**2026-12-20 · 11.2–11.4** Count violations for the stock reconciliation. A successful check must inspect the entire join. A first-row limit led PostgreSQL to rescan invoice matches for each receipt.

**2026-12-20 · 11.3–11.4** Measure queue behavior on the full timeline separately from storage and duplicate detection across all exported tables.
