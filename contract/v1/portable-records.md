# Portable warehouse records v1

`catalog_version` identifies the version of the logical contract. `tables` lists definitions with an ordered `columns` array, `primary_key`, `unique_keys`, and `foreign_keys`. A foreign key lists ordered local `columns`, the target `table`, and ordered `references` to a declared primary or unique key. Key fields are non-null text, integers, dates, or timestamps. A foreign key with any null component has no reference to validate. A table's `coverage` is its inclusive nominal date range. A source or location can narrow it. Domain `reference` is shared infrastructure outside the seven business domains.

## Logical values

| Type | Canonical value |
| --- | --- |
| `text` | JSON string of Unicode scalar values. Excludes U+0000, which PostgreSQL text cannot retain. Preserves exact text, including empty strings and normalization form. |
| `integer` | JSON integer in the signed 64-bit range. |
| `boolean` | JSON `true` or `false`. |
| `decimal` | JSON string with the declared scale (0–38) and precision (1–38, at least the scale). An optional minus sign precedes the integral digits. Use a single zero for a zero integral part, an ASCII point and exactly the declared fractional digits when scale is positive. Positive signs, exponents, extra leading zeros, and negative zero are invalid. |
| `date` | JSON string `YYYY-MM-DD` for a Gregorian calendar date. Trading dates are local business dates. |
| `timestamp` | JSON string `YYYY-MM-DDTHH:MM:SS.ffffffZ` for a UTC instant with six fractional digits. |

Every row supplies every column. A nullable field with an unknown or absent value uses JSON `null`. A missing field is an error. Zero and empty text remain values in their own right. Duplicate JSON object fields are invalid.

## Row files and manifest

- Write `tables/<table>.jsonl` for every catalog table. Use one JSON object per line, including a final LF, and zero bytes for an empty table. Encode UTF-8 without a BOM. Emit fields in catalog column order with commas and colons and no separator spaces.
- Escape double quote and backslash. Use the short JSON escapes for backspace, tab, LF, form feed, and carriage return. Use `\u00xx` with lowercase hex for other U+0001 through U+001F controls. Emit other Unicode characters directly, including solidus. The reference Python encoder uses `ensure_ascii=False` and `separators=(",", ":")`.
- Sort rows in ascending lexicographic order by the catalog's primary-key tuple. Compare integers numerically and text by Unicode scalar values (equivalent to UTF-8 byte order for these strings). Compare fixed-format dates and timestamps chronologically, equivalently by their canonical text. Readers can re-sort decoded rows using this comparator independent of database collation. Unique-key comparisons use the same logical values.
- Write a maintainer `manifest.json` with `catalog_version`, `generator_version`, `profile`, `seed`, `variant`, `coverage`, and `tables`. `coverage` has inclusive `from` and `through` dates. `profile` is `small` or `full`, `seed` is a signed 64-bit integer, and `variant` is the opaque input identifier. Each `tables` entry provides `table`, `path` relative to the manifest, `row_count`, and lowercase hexadecimal `sha256` for the exact file bytes. List every table once, sorted by table name. Repeated publication uses the same field order and excludes invocation-specific paths or times.

Use Python 3.11 or later. From the repository root, the [encoding fixture](maintainer/fixtures/encoding/catalog.json) can be checked with:

```sh
python3 tools/warehouse_contract.py validate \
  --catalog contract/v1/maintainer/fixtures/encoding/catalog.json \
  --manifest contract/v1/maintainer/fixtures/encoding/valid/manifest.json
```

The [example receipt file](maintainer/fixtures/encoding/valid/tables/receipt_line.jsonl) has two rows and SHA-256 `97623ada5dde84c2a8459c4a08c51d34f3f1a5c1b7cd9113c0698caeb4ba6d82`. Its first row retains an exact amount, a null discount, and a local date earlier than its UTC timestamp's date. The second row checks zero and empty text. The account file includes the same local number from two sources. The [invalid fixtures](maintainer/fixtures/encoding/invalid/) exercise duplicate keys, broken references, scale, dates, an invalid representation of an unknown discount, and an undeclared type.
