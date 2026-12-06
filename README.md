# DemoDataWarehouse

DemoDataWarehouse generates a synthetic data warehouse for Alder House, a fictional omnichannel retailer. In 2002, the retailer counted stock monthly and collected till receipts after each store closed. The dataset follows that business through online sales, an acquisition, and in-store pickup, by which point its warehouse has hundreds of related tables and several ways to describe a sale.

The project is for analysts and data engineers who want to practice answering questions against that kind of history. For example, **can an analyst compare net sales across the year the retailer changed how it recorded discounts?** The same column survives the change, and its interpretation depends on when and where a sale occurred.

The warehouse also supplies data for external tests of talk-to-data systems. A system will have the database and ordinary table descriptions. To explain how many units a partner shipped, for example, it will need to inspect partial shipments, check which rows describe the same order line, and reconcile the partner’s feed with receipts at the destination. The release includes two datasets with the same schema and documentation where that analysis leads to different conclusions.

The [v1 logical catalog](contract/v1/analyst/catalog.json) and [portable record contract](contract/v1/portable-records.md) define the first connected slice independently of the database engine. The [reference build guide](contract/v1/maintainer/reference-build.md) reproduces the small and full reference profiles and both discovery variants. The technical precedent is [Chinook Database](https://github.com/lerocha/chinook-database#development).

The [historical build guide](contract/v1.1/maintainer/history-build.md) reproduces both profiles with the extended `1.1.0` catalog, including intake arrivals, legacy promotion fields, and store collection records.

The [expanded build guide](contract/v1.2/maintainer/expansion-build.md) reproduces both variants of the `1.2.0` warehouse, with 200 populated business tables across the seven retail domains.

The [database load guide](contract/v1.2/maintainer/database-loading.md) shows how to create and verify SQLite and PostgreSQL warehouses from the same expanded bundles.

The [1.2.0 release handoff](contract/v1.2/maintainer/release-handoff.md) lists the analyst archives, separate tutorial, and maintainer evidence.

Read the [warehouse design brief](docs/warehouse-design.md) for the retailer’s timeline and the worked discount example. Contributors can follow the [six-phase implementation plan](docs/plans/warehouse-implementation/README.md) and the [repository instructions](AGENTS.md) for designing discovery cases and keeping phase records current.
