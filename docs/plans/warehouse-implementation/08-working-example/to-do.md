# Phase 08 checklist

[Plan](plan.md) · [Status](status.md)

- [x] **08.1** Make a small pilot.
- [x] **08.2** Follow the money and units.
- [x] **08.3** Exercise the build path.

**2026-12-20 · 08.1–08.3** The pilot had 14,142 rows and a $20 May collection at store 1000, followed by a $10 June reversal at store 1001. Deleting the confirmation kept the journal intact. Rebuilding after interruption with seven-row batches matched the original manifest. See `tests/test_simulation.py`. A repeat sampled 3,137,439 staging bytes at peak and matched the original manifest. The measured pilot generation used about 37 MiB peak resident memory and took 0.69 seconds.
