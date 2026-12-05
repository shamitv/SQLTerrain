# Phase 3 history handoff to Phase 4

Use the 38-table `1.1.0` catalog as the starting point for domain expansion. The [history build guide](history-build.md) gives the generator and verifier commands. The [scenario register](scenarios.json) records each case's business question, competing readings, coverage, witness keys, controls, and independent observation. The [Phase 2 handoff](../../v1/maintainer/reference-handoff.md) gives the original portable witnesses. Keep the scenario register and all worked results with maintainer materials.

## Bundles and repeat checks

| Profile | Local bundles | Tables | Rows per variant |
| --- | --- | ---: | ---: |
| `small` | `build/history/small/v01` and `build/history/small/v02` | 38 | 1,208,783 |
| `full` | `build/history/full/v01` and `build/history/full/v02` | 38 | 36,479,511 |

All four builds use seed `2002`. The small repeats matched their respective manifests, analyst files, and dispatch evidence. Each full variant was generated and checked at full volume. Both pairs have byte-identical analyst materials within the profile. Fresh legacy `1.0.0` runs for both small variants matched their Phase 2 outputs.

The local reports `build/history/small-evidence.json` and `build/history/full-evidence.json` include row counts, manifest SHA-256 values, and business checks. The small report records both replay mutations. The modified copies passed portable validation before the history check detected one missing or one unexpected replay. The copies were disposable. The accepted bundles retain their original observations.

The full audit checked 4,331,198 store receipts, 693,074 web orders, 52,945 balanced journals, and 960 monitored store items. Both profiles matched the same seven exceptions. The 24 unit tests also passed.

## Results to preserve

| Case | Reconciliation from the emitted records |
| --- | --- |
| Supplier reports | The same `2, 3` messages on the open order line yield **5** units under the sum of message quantities and **3** under the last logical update. Closed split lines reconcile to independent destination receipts. Single-delivery controls and the unchanged partner and out-of-period lines distinguish scope. |
| Replay | The completed peer has three intake rows, two source-qualified logical messages, and eight independently received units. Raw arrival sums are 11 in `v01` and 14 in `v02`, three higher than their logical-message sums. The physically latest arrival is a copy of the first logical update. |
| Tutorial | The May and June kettle sales each reconcile to $90.00. The tier is Silver before the change and Gold at the exact boundary. Store 17 missed its entire June 2 feed and the kettle has an observed zero on June 4. Six receipts for number 4817 join to 12 rows by bare number and six by source and number. The May sale's merchandise falls by $90.00 under sale-period attribution and the $97.20 refund posts in June. |
| Mapping and promotions | Raw item `R70108` survives the unresolved import and two affected sales. A later matching import resolves it to `APR-040` while the ordinary regional control mapped all along. Blank source promotion codes occur with positive and zero discounts. Explicit `NONE` rows settle without discounts. |
| Acquired sales and lost allocation | Tax-adjusted tenders support net for discounted acquired-store receipts and both readings on undiscounted controls. The older basket still has $85.00 in merchandise and supports two allocations with first-line net of $50.00 or $55.00. The added tables carry no per-line allocation evidence for this receipt. |
| Store collection and return | Two collected orders issue two and one units respectively. A third reservation has no stock issue. A partial return at a different store follows the original web order and posts a balanced $40.00 refund. |

Start **04.1** with the expanded domain inventory. Keep the source grains, fixed tutorial, partner controls, and seven expected anomalies intact as new tables add joins. Recheck the lost basket against each newly exposed path so the allocations remain indistinguishable.
