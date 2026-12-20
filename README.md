# SQLTerrain

SQLTerrain is a synthetic retail warehouse for testing whether text-to-SQL systems can infer business rules from data and verify their answers. Its **200 business tables across seven domains** trace the history of Alder House, a fictional retailer that opened a web shop, acquired a regional chain and introduced in-store pickup between 2002 and 2025.

## Why DDL alone is insufficient

SQL’s data definition language (DDL) describes tables, keys and constraints. A foreign key tells you how to join two tables. It can’t tell you how often that join will repeat a sale or which records establish that a refund went through.

Both examples use the full history in the **small profile of release 1.2.0**. The figures are in USD and hold for both datasets.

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

## Same schema, different answers

SQLTerrain includes **more than a dozen documented scenarios**. Its two datasets share the same schema and ordinary documentation, yet some business rules differ. Even identical supplier updates for an open order line can mean different quantities shipped. To decide how to interpret them, compare earlier updates for completed orders with the receiving team’s independent counts.

## Get started

Release **1.2.0** provides both datasets in small and full profiles on SQLite and PostgreSQL. SQLTerrain verifies that the same records support the same conclusions on both engines. Benchmark teams choose their prompts, run their systems and score the results.

- [Try the tutorial](contract/v1.2/tutorial/README.md) to build a small SQLite warehouse and compare two kettle sales across the 2016 till upgrade.
- [Explore 100 worked SQL examples](docs/examples/difficulty_1.md) across ten levels, from simple lookups to [tracing transactions from order to settlement](docs/examples/difficulty_10.md). Each level has five requests from corporate teams and five from retail operations.
- [Open an analyst archive](contract/v1.2/analyst-quick-start.md) to explore the tables, keys, and source systems on either engine.
- [Prepare a benchmark](contract/v1.2/maintainer/release-handoff.md) by giving each system an analyst archive and keeping the tutorial and maintainer evidence separate.

## Try the retail simulation

The [2.0 development build](contract/v2/maintainer/README.md) follows merchandise from a supplier order through a customer purchase to delivery, a possible return and final payment. Stores trade in the Northeast. The web shop expands nationwide. Households can move, products retire and suppliers deliver late. The simulation uses real US localities, fictional street lines and a reviewed catalog that builds offline.

Run the [two-store pilot](contract/v2/maintainer/README.md#run-the-pilot) to inspect a May pickup and June refund. The smoke preset covers all 24 years at lower volume. The [calibration guide](contract/v2/maintainer/calibration.md) explains how the standard profiles are measured. Release 1.2.0 remains the verified benchmark release.

## Reproduce the warehouse

Use the [expanded build guide](contract/v1.2/maintainer/expansion-build.md) to generate both datasets, the [database load guide](contract/v1.2/maintainer/database-loading.md) to load and verify them, and the [release guide](contract/v1.2/maintainer/release-build.md) to package them.

Earlier versions document how the warehouse grew. The [v1 logical catalog](contract/v1/analyst/catalog.json), [portable record contract](contract/v1/portable-records.md), and [reference build guide](contract/v1/maintainer/reference-build.md) cover the first connected tables. The [historical build guide](contract/v1.1/maintainer/history-build.md) covers the arrival records, legacy promotion fields, and store collection records added in 1.1.0. The technical precedent is [Chinook Database](https://github.com/lerocha/chinook-database#development).

Read the [warehouse design brief](docs/warehouse-design.md) for the retailer’s timeline and the worked discount example. Contributors can follow the [implementation roadmap](docs/plans/warehouse-implementation/README.md) and the [repository instructions](AGENTS.md) for designing discovery cases and keeping phase records current.
