"""Verify Phase 5 load reports and paired analyst metadata."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from tools.load_warehouse import Bundle
from tools.warehouse_contract import _read_json, _require


TYPE_GUIDE = Path(__file__).resolve().parents[1] / "contract/v1.2/database-types.md"


PRIVATE_TOKENS = (
    "PO-2107-05", "PO-210809-D06", "R70108", "AR-210712-1730", "WB-220414-18",
    "unresolved_item_import", "repeated_shipment_arrival",
)


def verify_database_pairs(portable_root, reports_root):
    comparisons = []
    ordinary_reference = None
    type_guide = TYPE_GUIDE.read_bytes()
    for profile in ("small", "full"):
        bundles = [portable_root / profile / variant for variant in ("v01", "v02")]
        evidence = _read_json(portable_root / f"{profile}-evidence.json")
        ordinary = []
        expected_loads = []
        for path, variant in zip(bundles, ("v01", "v02")):
            analyst = path / "analyst"
            _require({file.name for file in analyst.iterdir()} == {"README.md", "catalog.json"},
                     f"{path}: unexpected analyst package contents")
            ordinary.append({name: (analyst / name).read_bytes() for name in ("README.md", "catalog.json")})
            bundle = Bundle(path)
            manifest_hash = sha256(bundle.manifest_path.read_bytes()).hexdigest()
            _require(manifest_hash == evidence["manifest_sha256"][variant], f"{path}: changed accepted manifest")
            tables = [{field: entry[field] for field in ("table", "row_count", "sha256")}
                      for entry in bundle.entries.values()]
            expected_loads.append((manifest_hash, tables))
        if ordinary_reference is None:
            ordinary_reference = ordinary[0]
        _require(ordinary[0] == ordinary[1] == ordinary_reference, f"{profile}: ordinary documentation differs")
        for engine in ("sqlite", "postgresql"):
            reports = []
            for (manifest_hash, tables), variant in zip(expected_loads, ("v01", "v02")):
                path = reports_root / f"{engine}-{profile}-{variant}.json"
                report = _read_json(path)
                _require(report["engine"] == engine and bool(report["engine_version"])
                         and report["manifest_sha256"] == manifest_hash and report["tables"] == tables,
                         f"{path}: load parity differs from its accepted manifest")
                reports.append(report)
            metadata = reports[0]["metadata"]
            _require(metadata == reports[1]["metadata"], f"{engine} {profile}: paired metadata differs")
            metadata_bytes = json.dumps(metadata, ensure_ascii=False, sort_keys=True).encode()
            visible = [metadata_bytes, type_guide, *ordinary_reference.values()]
            for token in PRIVATE_TOKENS:
                _require(all(token.encode() not in value for value in visible),
                         f"{engine} {profile}: private case token exposed: {token}")
            comparisons.append({
                "profile": profile, "engine": engine,
                "engine_versions": [report["engine_version"] for report in reports],
                "rows_per_database": sum(entry["row_count"] for entry in reports[0]["tables"]),
                "tables": len(reports[0]["tables"]),
                "paired_metadata_sha256": sha256(metadata_bytes).hexdigest(),
                "ordinary_files": {name: sha256(data).hexdigest() for name, data in
                                   {**ordinary_reference, TYPE_GUIDE.name: type_guide}.items()},
            })
    return comparisons


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portable-root", type=Path, required=True)
    parser.add_argument("--reports-root", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify_database_pairs(args.portable_root, args.reports_root), indent=2))


if __name__ == "__main__":
    main()
