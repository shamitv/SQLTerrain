# Phase 15 · Simulation release

[Checklist](to-do.md) · [Status](status.md) · [Simulation guide](../../../../contract/v2/maintainer/README.md)

**15.1 Repeat the builds.** Generate each of small and full with each discovery variant twice in fresh directories using seed 2002. Compare canonical table counts, digests, manifests and approved input versions. Keep at least 200 populated business tables across seven domains. Derive the expected inventory from the new contract.

**15.2 Test both engines.** For each of four inputs, load SQLite and PostgreSQL. Compare canonical records, constraints, metadata and independent SQL results. Exercise effective dates, join multiplicity, the tutorial and the complete discovery register. Recheck all 100 worked queries across the eight databases. Refresh documentation and example totals where ordinary data changed.

**15.3 Inspect the analyst experience.** Review catalog text, generated names, SQL comments, views, indexes, file names and archive contents. Within each engine the pair must expose identical schema and ordinary documentation. Keep scenario IDs, interpretations, generation rules, reference inputs and reconciliation results with maintainers.

**15.4 Test delivery.** Build the eight analyst archives, then extract or restore every one in a clean destination. Repeat the quick start, readback, statistical checks and discovery queries. Verify that the source archive and approved inputs can reproduce the release offline. Keep the tutorial separate.

**Handoff check.** Publish the release evidence only after all eight clean restores pass, calibration reports cover every required period, and the earlier-release replay checks still pass. Record remaining source limitations, elapsed time, storage, version identifiers and the next maintenance action. Benchmark teams retain responsibility for prompts and scoring.

## Review on 2026-12-20

**15.1–15.4** Use the new release CLI with clean destinations. Preview archives exercise the complete delivery path. Only the standard preset can pass the publication gate.

Repeat builds, both engines, eight fresh restores and separate analyst and maintainer files. [Release procedure](../../../../contract/v2/maintainer/release.md)

**2026-12-20 · 15.1–15.4** The [bounded validation](../14-calibration-and-scale/validation-200gb.md) covers the small standard matrix. Retain per-table evidence before reclaiming independent copies. Keep the full publication gate unchanged.

**2026-12-20 · 15.2–15.4** Adopt ranks 1–6 from the [index review](index-review.md) for 2.0.0. Require exactly those nonunique indexes in the live databases, PostgreSQL dumps, clean restores and saved reports. Keep the same names and column order across profiles and variants. The [indexed rehearsal](status.md#indexed-rehearsal) passed. Repeat the database and archive checks for both standard profiles, including fresh small builds from the verified portable inputs.

**2026-12-20 · 15.2–15.4** The [standard small benchmark](../14-calibration-and-scale/index-benchmark/README.md) uses paired copies of both variants and produces four indexed packages. Check the source and indexed archive hashes against [packages.json](../14-calibration-and-scale/index-benchmark/packages.json). Keep the unindexed baselines separate from release inputs. Require fresh release restores and full audits before publication.
