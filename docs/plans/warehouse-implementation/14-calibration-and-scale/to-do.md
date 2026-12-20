# Phase 14 checklist

[Plan](plan.md) · [Status](status.md)

- [x] **14.1** Freeze the comparison.
- [x] **14.2** Separate growth drivers.
- [x] **14.3** Tune the causes. Verify final demand and channel parameters on additional seeds at both scales.
- [ ] **14.4** Size the profiles. Measure generation, load, restore and query costs for a 209-table standard full build. The projection measures the simulation and calibration subset.
  - 2026-12-20 review. The [small table counts](../15-simulation-release/index-coverage.md) support qualitative comparisons only. Full database sizes and query costs remain open.
  - **2026-12-20 · 14.4** The [preview measurements](../../../../contract/v2/maintainer/verification.md#secondary-indexes-in-the-previews) cover both variants. Measure the indexed standard small and full databases before revising capacity estimates.
  - **2026-12-20 · 14.4** The [standard small benchmark](index-benchmark/README.md) measured index storage and paired query costs on both engines. The review matched all 400 sample rows to the raw observations. Keep the full profile and end-to-end indexed release sizing open.

**2026-12-20 · 14.1–14.4** Projected standard-small trials at seeds 2002, 2003 and 94117 passed all 378 comparisons per seed with maximum comparable-growth error of 0.789 percentage points. Preview volume is below the sample floors. See the [measured errors and resources](../../../../contract/v2/maintainer/verification.md). The [local storage estimate](capacity.md) projects 1,090 GiB for selected sales tables under the $40 basket assumption. This volume had 834 GiB free.

**2026-12-20 · 14.3–14.4** All six standard trials qualified on every point. The [measurements](validation-200gb.md) include 2,268 comparisons, 138 balanced year-over-year changes and the remaining behavioral assumptions. The largest observed filesystem change was 128.51 GB.
