# Phase 10 · Locations and people

[Checklist](to-do.md) · [Status](status.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

**10.1 Build the network.** Give Northeast stores, distribution sites and suppliers locations, opening dates, operating calendars and service areas. Include the 2018 acquisition and extend online shipping nationwide after the 2011 launch. Use local opening hours and delivery cutoffs, including daylight saving transitions.

**10.2 Create fictional households.** Use [Census name frequencies](https://www.census.gov/topics/population/genealogy/data.html) and [Social Security name histories](https://www.ssa.gov/oact/babynames/limits.html) for plausible repetition across generations. Use real state, city and ZIP combinations with invented streets, house numbers and units. Keep leading zeros. Never import real customer records. Include name changes, repeat surnames, accented names and apartment households.

**10.3 Verify geography.** Assess the [HUD–USPS ZIP crosswalk](https://www.huduser.gov/portal/datasets/usps_crosswalk.html) and other redistributable references. Check source dates, field coverage and reuse terms before packaging. Use a documented, verified subset for earlier years where precise history is unavailable. Keep invented addresses separate from claims about deliverability.

**10.4 Keep identities distinct.** Model housemates, moves, name changes, guests, loyalty enrollment, account collisions and dated mappings across source systems. Snapshot the order destination or pickup site at checkout when captured. A move must leave the old delivery intact.

**Handoff check.** Validate all supplied city, state and ZIP combinations. Test a shared home, a gift to another state, an unlinked order and the two accounts numbered 4817. Reconcile purchase counts and dollars before and after dated joins. A $60 purchase still counts once after two name and two address versions.

## Review on 2026-12-20

**10.1–10.4** Check the opening calendar, service area, localities and dated memberships. Real city, state and ZIP tuples come from a fixed snapshot. The street lines, account holders and moves are fictional.

Northeast store sites, synthetic households and point-in-time order destinations. [Next phase](../11-demand-and-supply/plan.md)

**2026-12-20 · 10.1–10.4** Use each shop’s own opening date for complete calendar coverage. Review destination states separately from customer residences.
