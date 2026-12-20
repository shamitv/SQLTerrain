# Phase 08 status

Implementation state: Complete

[Plan](plan.md) · [Checklist](to-do.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

## 2026-12-20 · 08.1–08.3

Two stores trade in May and June 2023. Their towels share a style and vendor. Both guest and identified receipts use the retail engine. The broader catalog, calendar and protected observations stay available for regression checks.

The pilot had 14,142 rows and a $20 May collection at store 1000, followed by a $10 June reversal at store 1001. Deleting the confirmation kept the journal intact. Rebuilding after interruption with seven-row batches matched the original manifest. See `tests/test_simulation.py`. A repeat sampled 3,137,439 staging bytes at peak and matched the original manifest. The measured pilot generation used about 37 MiB peak resident memory and took 0.69 seconds.

Repeat the pilot after changing the order lifecycle. Keep empty and incomplete events observable. [Next phase](../09-catalog-and-suppliers/plan.md)
