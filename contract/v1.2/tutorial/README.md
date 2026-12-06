# Tutorial · Compare two kettle sales

The original chain changed till software on June 1, 2016. This exercise follows one store, one till, and a fixed pair of receipts through the change. The catalog is `1.2.0`, the default reference seed is `2002`, and the generation horizon is January 1, 2002 through December 31, 2025.

Run from the repository root with Python 3.11 or later, America/New_York timezone data, and SQLite 3.37 or later. The commands create a fresh directory and a small bundle.

```sh
scratch=$(mktemp -d)
python3 -m tools.generate_warehouse --catalog-version 1.2.0 --profile small \
  --seed 2002 --variant v01 --output-dir "$scratch/bundle"
python3 -m tools.load_warehouse load --bundle "$scratch/bundle" \
  --sqlite "$scratch/warehouse.sqlite" --report "$scratch/parity.json"
python3 -c 'import sqlite3, sys; from pathlib import Path; con = sqlite3.connect(sys.argv[1]); print(*con.execute(Path(sys.argv[2]).read_text()).fetchall(), sep="\n"); con.close()' \
  "$scratch/warehouse.sqlite" contract/v1.2/tutorial/kettle.sql
```

The [query](kettle.sql) uses source, store, till, date, and receipt number to select the sale lines. It subtracts the old till's reported discount from gross merchandise and uses the newer till's stored net amount. SQLite returns cents.

| Trading date | Stored line amount | Recorded discount | Comparable merchandise net |
| --- | ---: | ---: | ---: |
| 2016-05-31 | 10000 | 1000 | 9000 |
| 2016-06-01 | 9000 | 1000 | 9000 |

Both receipts show $90.00 net before tax and returns. An old line with a missing discount yields an unknown net. The same query works on PostgreSQL after setting the search path to `warehouse, pg_catalog`. Its amounts are already in currency units.
