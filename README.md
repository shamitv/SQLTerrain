# SQLTerrain

SQLTerrain is a synthetic retail data warehouse for testing how well text-to-SQL systems understand a complex schema and uncover business rules hidden in the data. Its 200 business tables trace the history of Alder House, a fictional retailer that opened a web shop, acquired a regional chain, and introduced in-store pickup between 2002 and 2025.

Alder House kept the column name `line_amount` when it changed how its tills recorded discounts. Even a join on the right keys can overstate revenue when one order line ships from several locations.

**How many units has the supplier reported shipping so far on this open order line?** The answer differs across two datasets that share the same schema and documentation. To see which interpretation fits each dataset, compare the supplier’s updates for completed order lines with the receiving team’s independent counts.

## Get started

Release **1.2.0** includes 200 populated business tables across seven retail domains. Both datasets are available in small and full profiles on SQLite and PostgreSQL. SQLTerrain verifies that the same records support the same conclusions on both engines. Benchmark teams choose their prompts, run their systems, and score the results.

- [Try the tutorial](contract/v1.2/tutorial/README.md) to build a small SQLite warehouse and compare two kettle sales across the 2016 till upgrade.
- [Open an analyst archive](contract/v1.2/analyst-quick-start.md) to explore the tables, keys, and source systems on either engine.
- [Prepare a benchmark](contract/v1.2/maintainer/release-handoff.md) by giving each system an analyst archive and keeping the tutorial and maintainer evidence separate.

## Reproduce the warehouse

Use the [expanded build guide](contract/v1.2/maintainer/expansion-build.md) to generate both datasets, the [database load guide](contract/v1.2/maintainer/database-loading.md) to load and verify them, and the [release guide](contract/v1.2/maintainer/release-build.md) to package them.

Earlier versions document how the warehouse grew. The [v1 logical catalog](contract/v1/analyst/catalog.json), [portable record contract](contract/v1/portable-records.md), and [reference build guide](contract/v1/maintainer/reference-build.md) cover the first connected tables. The [historical build guide](contract/v1.1/maintainer/history-build.md) covers the arrival records, legacy promotion fields, and store collection records added in 1.1.0. The technical precedent is [Chinook Database](https://github.com/lerocha/chinook-database#development).

Read the [warehouse design brief](docs/warehouse-design.md) for the retailer’s timeline and the worked discount example. Contributors can follow the [six-phase implementation plan](docs/plans/warehouse-implementation/README.md) and the [repository instructions](AGENTS.md) for designing discovery cases and keeping phase records current.
