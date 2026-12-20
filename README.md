# SQLTerrain

SQLTerrain is a synthetic retail warehouse for benchmarking text-to-SQL systems. Ask the same question against two databases with identical schemas and documentation to test whether a system can infer business rules from the records.

**[Prepare a benchmark with two small SQLite databases](contract/v1.2/maintainer/benchmark-quick-start.md)** from a fresh checkout. The guide uses **1.2.0**, the verified benchmark release.

## Same schema, different answers

> How many units has the supplier reported shipping so far on an open purchase order line?

The supplier sent identical updates for the open line in both datasets. There’s no receipt for that line yet. On completed orders, the receiving team recorded what actually arrived. Comparing those counts with earlier updates from the same supplier reveals why the same messages can mean different quantities shipped.

Some questions test whether a system recognizes missing evidence. An import lost the discount split between two items on an old receipt. The payment and tax records establish the merchandise total, but neither item’s exact net price can be recovered.

These are two of more than a dozen documented scenarios. SQLTerrain verifies the warehouse on SQLite and PostgreSQL. **Benchmark teams choose their prompts, run their systems and score the results.** Give each run only its own database and ordinary documentation. Keep this repository, worked examples and verification reports with the evaluator.

## Get started

Release 1.2.0 follows Alder House, a fictional homewares retailer, from 2002 through 2025. Its **200 business tables across seven domains** cover stores, the web shop, a regional acquisition and in-store pickup. One additional reference table identifies the source systems.

| Choice | What it controls | For a first comparison |
| --- | --- | --- |
| Profile | Data volume. Small has 1,212,456 rows per database and full has 36,506,316. Both span the same years. | Use small for both runs. |
| Engine | SQLite stores money in cents. PostgreSQL uses decimal currency amounts. | Use SQLite for both runs. |
| Variant | How the supplier records shipment updates. The schema and ordinary documentation stay the same within each engine. | Run once on each variant. |

- [Open an analyst archive](contract/v1.2/analyst-quick-start.md) if you already have a package. Its README explains how to open SQLite or restore PostgreSQL.
- [Try the tutorial](contract/v1.2/tutorial/README.md) to build one small SQLite warehouse and compare two kettle sales across the 2016 till upgrade.
- [Browse 100 worked SQL examples by skill](docs/examples/README.md), from simple lookups to reconciling orders with settlements. Each level has five corporate and five retail operations requests.
- [Rebuild all eight archives](contract/v1.2/maintainer/release-build.md) for both profiles, variants and engines. The archives are local build outputs.

## Why DDL alone is insufficient

SQL’s data definition language (DDL) describes tables, keys and constraints. A foreign key tells you how to join two tables. It can’t tell you how often that join will repeat a sale or which records establish that a refund went through.

The two worked examples below illustrate problems that occur in **both** variants. They use the full history in the small profile of release 1.2.0. All figures are in USD.

### 1. A join on the right keys overstates web sales by $185,812.25

**Business Intelligence Analyst**

> I’m preparing the executive dashboard. Can I use our dispatch report to show the total value of online orders?

An `INNER JOIN` between `web_order_line` and `outbound_shipment_line` can use the complete foreign key, including both the order ID and line number. Summing `net_merchandise_amount` after that join counts the full value of an order line once for every matching shipment line.

| Calculation | Merchandise value |
| --- | ---: |
| Count each web order line once | $2,670,665.00 |
| Sum order line amounts after the inner join | $2,856,477.25 |
| **Net overstatement** | **$185,812.25** |

Two errors partially cancel out. The join counts **742 order lines twice**, adding $186,012.25. It also drops **three lines** worth $200.00 because they have no dispatch record. Shoppers collected two of those lines in stores.

For the dashboard, count shipment lines per order line first. Use a `LEFT JOIN` to attach those counts to the order lines so each contributes its value exactly once.

[See the SQL that measures both errors](docs/examples/difficulty_9.md#1-validate-web-sales-on-the-dispatch-dashboard)

### 2. Does a posted refund mean the customer was paid?

**Operational Risk Manager**

> Can I let support tell shoppers they’ve been paid as soon as finance posts a refund?

All **703 refunds** have a matching journal credit. To check whether the payment also settled, follow each refund’s payment instructions to its settlement records. Total the credits and settlements separately for each refund, then compare both amounts with the refund register.

| Evidence on file | Refunds | Refund value |
| --- | ---: | ---: |
| Matching journal credit and settlement | 2 | $137.20 |
| Matching journal credit, no settlement record | 701 | $62,892.18 |
| **Total** | **703** | **$63,029.38** |

Support can confirm that finance posted the refund. For the **701 refunds without settlement records**, the warehouse cannot establish whether the shopper received the money. Those payouts remain unverified.

[See the SQL that reconciles refunds with journal credits and settlements](docs/examples/difficulty_10.md#8-decide-when-support-can-confirm-a-refund)

## Try the retail simulation

The [2.0.0 simulation](contract/v2/maintainer/README.md) is in development. Its catalog has 208 business tables and one reference table. It follows merchandise from a supplier order through a customer purchase to delivery, a possible return and final payment. Stores trade in the Northeast. The web shop expands nationwide. Households can move, products retire and suppliers deliver late. The simulation uses real US localities, fictional street lines and a reviewed catalog that builds offline.

Run the [two-store pilot](contract/v2/maintainer/README.md#run-the-pilot) to inspect a May pickup and June refund. The smoke preset covers all 24 years at lower volume. The [calibration guide](contract/v2/maintainer/calibration.md) explains how the standard profiles are measured. The [remaining release checks](contract/v2/maintainer/verification.md#remaining-checks) include building both standard full variants and verifying fresh restores.

## Reproduce the warehouse

The [1.2.0 release handoff](contract/v1.2/maintainer/release-handoff.md) records the verified inputs and results, including worked answers. Use the [expanded build guide](contract/v1.2/maintainer/expansion-build.md) to generate both datasets and the [database load guide](contract/v1.2/maintainer/database-loading.md) to load and verify them on either engine.

Earlier versions document how the warehouse grew. The [v1 logical catalog](contract/v1/analyst/catalog.json), [portable record contract](contract/v1/portable-records.md), and [reference build guide](contract/v1/maintainer/reference-build.md) cover the first connected tables. The [historical build guide](contract/v1.1/maintainer/history-build.md) covers the arrival records, legacy promotion fields, and store collection records added in 1.1.0. The technical precedent is [Chinook Database](https://github.com/lerocha/chinook-database#development).

Read the [warehouse design brief](docs/warehouse-design.md) for the retailer’s timeline and the worked discount example. Contributors can follow the [implementation roadmap](docs/plans/warehouse-implementation/README.md) and the [repository instructions](AGENTS.md) for designing discovery cases and keeping phase records current.
