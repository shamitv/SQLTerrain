# Phase 11 checklist

[Plan](plan.md) · [Status](status.md)

- [x] **11.1** Build the calendar.
- [x] **11.2** Generate shopping visits.
- [x] **11.3** Forecast and replenish.
- [ ] **11.4** Separate plans from outcomes. Validate the largest run. The current forward queue is bounded by time and is reconstructed on retry.

**2026-12-20 · 11.1–11.4** Both previews covered 24 calendar years. `tests/test_simulation.py` exercises closure, daylight saving time, a delayed lot and a competing hold. The SQL audit recomputes lot balances and every reported ordinary close. Rebuilding all four previews after the queue change produced identical manifests.

**2026-12-20 · 11.3–11.4** Verified indexed receipt lookups on all four SQLite previews. Keep 11.4 open until the largest run is measured.

**2026-12-20 · 11.2–11.4** The revised query caught a wrong billed quantity and a missing match. The standard small hourly histogram also confirmed a fixed 8 a.m. Eastern start for online ordering. Review the demand model separately from the release checks.

**2026-12-20 · 11.3–11.4** The three full trials finished with peak process memory of 762–768 MiB. Retain the full export check under 11.4.
