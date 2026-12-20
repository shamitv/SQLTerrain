# Compare two kettle sales

Alder House changed the till software on June 1, 2016. The [kettle query](kettle.sql) follows the same item across that change. This exercise uses SQLTerrain 2.0.0 with the reference seed of 2002.

For a quick tutorial, use the development preset with Python 3.11 or later, SQLite 3.37 or later and America/New_York time zone data. Run these commands at the repository root.

```sh
scratch=$(mktemp -d)
python3 -m tools.generate_warehouse --catalog-version 2.0.0 --preset smoke \
  --profile small --seed 2002 --variant v01 --output-dir "$scratch/bundle"
python3 -m tools.load_warehouse load --bundle "$scratch/bundle" --sqlite "$scratch/warehouse.sqlite"
python3 -c 'import sqlite3, sys; from pathlib import Path; con = sqlite3.connect(sys.argv[1]); print(*con.execute(Path(sys.argv[2]).read_text()).fetchall(), sep="\n"); con.close()' \
  "$scratch/warehouse.sqlite" contract/v2/tutorial/kettle.sql
```

If you already have a database, run the query directly. On PostgreSQL, first set `search_path` to `warehouse, pg_catalog`. The query identifies each receipt by source, store, till, local trading date and number.

| Trading date | Stored line amount | Recorded discount | Merchandise net |
| --- | ---: | ---: | ---: |
| 2016-05-31 | $100 | $10 | $90 |
| 2016-06-01 | $90 | $10 | $90 |

The earlier till records the gross price, so subtract its positive discount. The newer till already includes the discount in the amount. Both net amounts exclude sales tax and returns. SQLite reports each net amount as 9,000 cents and PostgreSQL reports 90.00 dollars.
