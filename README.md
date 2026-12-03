# DemoDataWarehouse

DemoDataWarehouse will generate a synthetic data warehouse for Alder House, a fictional omnichannel retailer. In 2002, the retailer counted stock monthly and collected till receipts after each store closed. The planned dataset follows that business through online sales, an acquisition, and in-store pickup, by which point its warehouse has hundreds of related tables and several ways to describe a sale.

The project is for analysts and data engineers who want to practice answering questions against that kind of history. For example, **can an analyst compare net sales across the year the retailer changed how it recorded discounts?** The same column survives the change, and its interpretation depends on when and where a sale occurred.

This repository currently contains the project brief. The eventual generator will describe the logical schema and synthetic sample records independently of the database engine, so the same business history can be loaded into different systems. The technical precedent is [Chinook Database](https://github.com/lerocha/chinook-database#development).

Read the [warehouse design brief](docs/warehouse-design.md) for the retailer’s timeline, the grains of its core tables, and a worked example of the discount change.
