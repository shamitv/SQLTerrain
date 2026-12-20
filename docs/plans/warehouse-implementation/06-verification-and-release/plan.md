# Phase 06 · Verify and package the first release

Deliver a versioned SQLTerrain warehouse for exploration and external text-to-SQL benchmarks. Maintainers verify properties of the data and its documentation. The external test owner handles prompting, system execution, and scoring.

## Work order

1. Regenerate each profile and realization twice into fresh directories using the same version, seed, and horizon. Compare checksums within each repeated build. Check the shared logical structure and the count of at least 200 populated business tables for each full realization under phase 04’s counting rule.
2. Verify both realizations of both profiles on SQLite and PostgreSQL. For all eight loaded databases, repeat the named examples, the discovery checks below, and the phase 05 parity checks. Write the discovery queries against the business tables independently of generator code and compare their results with the maintainer expectations after execution.
3. Write an analyst quick start covering access, source-system descriptions, vocabulary, and how to inspect tables. Give tutorial users a separate walkthrough from generation to the first sales comparison, with the default seed, horizon, worked queries and expected results.
4. Package each analyst input as a database or loadable business data with ordinary documentation. Keep instructions and descriptions identical across the pair. Deliver worked examples separately. Give maintainers the logical catalog, source manifests, generator inputs, full rebuild recipe, reference queries, and evidence for each realization. Extract each package into a clean directory and inspect its contents and linked materials as its recipient would see them.

## Business acceptance cases

| Query | Expected result for the documented records |
| --- | --- |
| Compare sales of the $100 kettle across the original chain’s till cutover. | The May 31, 2016 row stores $100 and the June 1 row stores $90. Each yields $90 net before tax and returns. Old receipts with unknown discounts retain an unknown net amount. |
| Join the loyalty member’s sales to the tier effective at the sale time. | The May 31 sale belongs to Silver. The member’s new Gold version takes effect June 1. |
| Inspect store 17’s kettle stock around the missed June 2 close. | June 1 and June 3 have observations. June 2 has no closing observation. |
| Look up local customer number 4817 after the acquisition. | The source-qualified lookup distinguishes the two people. |
| Trace the late return and an order split between locations. | The sale-period report revises May and the refund posts in June. After aggregating shipment allocations to order-line grain, the order revenue equals its original line total. |

## Discovery checks on the loaded rows

- Use the same business question and scope for each realization. “How many units does this partner report shipped to date on the open line, and how can completed deliveries corroborate that figure?” Profile the candidate keys, event counts per order line, and the effect of joining shipment events directly to receipt lines in the selected period. Aggregate each side to the same grain before comparing totals.
- On multiple completed, partially shipped lines, compare the sum of event quantities and the latest event quantity with the independently recorded units received. Only the sum should reconcile in one realization and only the latest in the other. Record the signed discrepancy and affected-line count for the wrong reading in each case, and show that both readings agree for ordinary single-shipment controls. Use unaffected sources or periods to establish the scope of the finding.
- Apply the supported reading to the open line, which has no destination receipt yet. The maintainer example has at least five units ordered and the same two reported event values, 2 followed by 3, in both realizations. The reported quantity shipped to date is five under the incremental convention and three under the cumulative convention. Keep those expected answers in the maintainer evidence.
- Check the acquired stores’ discounted sales against independent tender amounts on comparable receipts, and retain examples where an undiscounted sale fits either reading. For multi-line receipts with lost line-level discount detail, give two distinct allocations that both satisfy the observed receipt total and all available line evidence. Record the amount that remains knowable at receipt grain and why an exact allocation to a line is unsupported.
- Check which sales tables cover the acquired stores’ migration. For the same store and trading period, identify receipts exclusive to each feed and receipts present in both. Quantify what each table alone misses and how much appending both overstates sales. The deduplicated set must reconcile to the independently settled receipts.

## Acceptance and handoff

Record the exact release inputs, engine versions, parity reports, and discovery evidence per load. Confirm that each realization yields the same business conclusions on both engines. Compare the pair’s exposed DDL and ordinary documentation within each engine, then inspect shared views, comments, examples, and file names for disclosed case keys or interpretations. Release evidence must also cover reproducing the tutorial in a fresh directory and rebuilding the full warehouse from its recipe.

Track [work items](./to-do.md) and [status](./status.md) using the [after-work update procedure](../README.md).

## Phase 05 handoff

**2026-12-06 · 06.1–06.2.** The [database handoff](../../../../contract/v1.2/maintainer/database-handoff.md) supplies four SQLite files and four PostgreSQL databases, their matching manifests, the recheck commands, and the ordinary type guide. Start with repeat generation for 06.1. Use the eight retained databases for the independent SQL and parity repeat in 06.2.

## Release implementation

**2026-12-06 · 06.1–06.5.** Build two fresh repetitions of all four inputs. Publish one analyst archive per engine, profile, and variant. Use a neutral SQLite filename or a schema-scoped PostgreSQL SQL export and a common quick start. Keep the tutorial and maintainer evidence beside the analyst archive directory. The [release build guide](../../../../contract/v1.2/maintainer/release-build.md) records the commands.

**2026-12-06 · 06.3.** The tutorial is generated independently from the archive checks. SQLite quick start was exercised through its documented Python connection and equivalent schema inspection. PostgreSQL quick start was exercised with the local patched 16.15 client.

**2026-12-06 · 06.2.** The independent SQL observations matched across engines for all four input datasets. All eight retained databases matched the portable manifests and had equal metadata within both engine pairs.

**2026-12-06 · 06.1 and 06.4–06.5.** Both fresh repeats matched all four accepted manifests and table hashes. The eight clean archive destinations matched retained database parity and metadata. The [release handoff](../../../../contract/v1.2/maintainer/release-handoff.md) records the deliverables and evidence.

**2026-12-12 · 06.4–06.5.** The [project overview](../../../../README.md) uses SQLTerrain for the project and Alder House for the retailer. The 1.2.0 archive names, contents, and release handoff remain unchanged.

**2026-12-12 · 06.3–06.4.** Keep the [ten levels of worked SQL](../../../examples/difficulty_1.md) in the repository, separate from the analyst archives and the fixed kettle tutorial. Each level pairs ten retail questions with independent read-only queries and explanations. Check the Markdown links, run the examples on the eight retained loads and compare results across engines after accounting for storage units and date formats. Repeat those checks when the examples or their source tables change.

**2026-12-13 · 06.4–06.5.** The [project overview](../../../../README.md) now explains how teams can test schema understanding and the ability to infer business rules from records. The analyst archives and release handoff are unchanged.

**2026-12-13 · 06.3–06.4.** The [README](../../../../README.md) describes the range of documented scenarios and links to the worked SQL examples separately. A single business rule can figure in several queries. The examples remain outside the analyst archives.

**2026-12-13 · 06.3–06.4.** Each [worked SQL level](../../../examples/difficulty_1.md) pairs five corporate requests with five from retail operations. Give each requester a job title, a decision and a first-person question. Check that the query covers the requested dates, quantities and population, that any limit serves the decision, and that the explanation distinguishes what the records establish from what needs follow-up. Keep the ten levels independent of the fixed tutorial and analyst archives.

**2026-12-13 · 06.3–06.4.** The [README examples](../../../../README.md#why-ddl-alone-is-insufficient) use the full history of the 1.2.0 small profile. Check the dispatch comparison against the original order lines and the refund groups against the register in both datasets on both engines. Keep missing settlement evidence distinct from a failed payment.

**2026-12-20 · 06.2–06.5** The original packaging defaults and published figures remain on 1.2.0. Version 2.0 supplies separate ordinary documents. Examples 5.7, 8.8 and 10.2 now aggregate before joining. All three matched their previous results on 1.2.0 small v01 and the 2.0 preview. The preview produced 400 matching cross-engine comparisons. Continue the new work in [Phase 15](../15-simulation-release/status.md).

**2026-12-20 · 06.3–06.4.** Examples 5.9, 7.7 and 8.8 now look up distinct checkout order IDs, total sales credits by period and restrict the invoice comparison to four month-ends. Preserve ordered answers across both profiles and variants. The 1.2.0 release handoff is unchanged.

**2026-12-20 · 06.3–06.4.** For [example 10.6](../../../examples/difficulty_10.md#6-check-that-restocked-returns-reach-inventory), look up each confirmed movement by ID and sum it once only when the return, line and location agree. Keep missing movements separate from confirmed quantities that sum to zero.

**2026-12-20 · 06.4** Keep the original 1.2.0 dump inventory. The [shared check](../../../../tools/release_evidence.py#L48) requires approved standalone index headers and statements only when Phase 15 passes 2.0.0.

**2026-12-20 · 06.3–06.5.** The [benchmark quick start](../../../../contract/v1.2/maintainer/benchmark-quick-start.md) prepares one small SQLite pair from a checkout. Verify each extracted database against its own manifest and compare the ordinary files and metadata across the pair. Give each run the same question and keep reports and variant labels private. The [full release procedure](../../../../contract/v1.2/maintainer/release-build.md) still covers all eight archives. Recheck both routes when the packaging commands change.
