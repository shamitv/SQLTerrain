# Phase 07 checklist

[Plan](plan.md) · [Status](status.md)

- [x] **07.1** Preserve earlier builds.
- [x] **07.2** Define what one row means.
  - 2026-12-20 review. The [catalog check](../15-simulation-release/index-review.md#what-the-existing-keys-cover) found 209 primary and two alternate keys. Preserve all of them when reviewing physical indexes.
- [x] **07.3** Lock the inputs.

**2026-12-20 · 07.1–07.3** A fresh small v01 1.2.0 manifest matched the retained reference. The pilot loaded both engines and rejected duplicate keys, unknown references, changed inputs and overlapping dates. See `tests/test_simulation.py` and `tools/simulation/schema.py`.

**2026-12-20 · 07.1–07.2** The [indexed rehearsal](../15-simulation-release/status.md#indexed-rehearsal) preserved every portable manifest and table digest. Keep the same keys for standard loads.
