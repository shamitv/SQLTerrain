# 100 worked SQL examples

Each level pairs ten requests from Alder House staff with SQL and an explanation of the results. Choose a skill to practice or use the queries to check a warehouse load.

All 100 queries return the same results on both small SQLite variants of release 1.2.0. To test whether a system can discover a rule that differs between datasets, use the [benchmark quick start](../../contract/v1.2/maintainer/benchmark-quick-start.md). Keep these worked answers outside the system’s context.

## Run the examples on release 1.2.0

- **From a checkout**, follow the [kettle tutorial](../../contract/v1.2/tutorial/README.md) to build a small SQLite database. In the same shell, open it with `sqlite3 -readonly "$scratch/warehouse.sqlite"`.
- **With an analyst archive**, follow the [archive quick start](../../contract/v1.2/analyst-quick-start.md) to open SQLite or restore PostgreSQL and set the session options.

SQLite returns money in integer cents and PostgreSQL returns decimal currency amounts. See the [database types](../../contract/v1.2/database-types.md) for details.

## Choose a skill

| Level | What to practice |
| --- | --- |
| [1 · Explore one table](difficulty_1.md) | Select columns, sort rows and list distinct values. |
| [2 · Filter records](difficulty_2.md) | Match text, set date ranges and test for missing values. |
| [3 · Summarize groups](difficulty_3.md) | Count records, calculate totals and filter groups with `HAVING`. |
| [4 · Join tables](difficulty_4.md) | Follow keys across tables and join the same table in two roles. |
| [5 · Find gaps](difficulty_5.md) | Check for missing matches with outer joins and `NOT EXISTS`. |
| [6 · Build measures in stages](difficulty_6.md) | Use common table expressions to combine totals and calculate percentages. |
| [7 · Rank and compare rows](difficulty_7.md) | Use window functions to handle ties and trace sequences of events. |
| [8 · Reconstruct history](difficulty_8.md) | Match records by effective date and check for gaps in coverage. |
| [9 · Compare levels of detail](difficulty_9.md) | Check how joins affect counts and amounts when one sale has multiple shipments. |
| [10 · Audit transactions](difficulty_10.md) | Reconcile independent records and explain what the evidence can establish. |
