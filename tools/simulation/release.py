"""Build and rehearse the 2.0.0 release. PostgreSQL uses libpq settings and fresh databases."""

import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from .. import load_warehouse as loader, package_release as package
from ..generate_warehouse import generate
from ..release_evidence import digest, dump_metadata
from ..verify_database_pairs import PRIVATE_TOKENS
from ..warehouse_contract import _read_json, _require
from ..warehouse_metadata import validate_index_inventory
from .market import ROOT
from .schema import VERSION

PROFILES = ("small", "full")
VARIANTS = ("v01", "v02")
HORIZON = {"from": "2002-01-01", "through": "2025-12-31"}
KETTLE = [["2016-05-31", 10000, 1000, 9000], ["2016-06-01", 9000, 1000, 9000]]
REPO = ROOT.parents[1]
REBUILD_FILES = ("analyst/catalog.json", "analyst/README.md", "maintainer/manifest.json",
                 "maintainer/dispatches.jsonl")


def progress(message):
    print(message, file=sys.stderr, flush=True)


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(data, indent=2, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8") as stream:
        stream.write(encoded)


def _ordinary(data):
    folded = data.lower()
    for token in (*PRIVATE_TOKENS, "4817", "KTL-100", "event_quantity", "running_quantity"):
        _require(token.lower().encode() not in folded, f"private case token exposed: {token}")


def _bundle(path, preset, profile, variant):
    analyst = path / "analyst"
    _require({file.name for file in analyst.iterdir()} == {"README.md", "catalog.json"},
             f"{path}: unexpected analyst files")
    for name in ("README.md", "catalog.json"):
        _require((analyst / name).read_bytes() == (ROOT / "analyst" / name).read_bytes(),
                 f"{path}: ordinary documentation differs")
    bundle = loader.Bundle(path)
    data = bundle.manifest
    _require(data["catalog_version"] == VERSION and data["profile"] == profile
             and data["variant"] == variant and data["seed"] == 2002 and data["coverage"] == HORIZON
             and data["simulation"]["preset"] == preset and data["simulation"]["scale_percent"] == 100,
             f"{path}: unexpected release input")
    return bundle


def _source_files():
    # Include local edits, approved inputs and examples. Keep credentials and build artifacts out.
    for folder, allowed in (("tools", (".py",)), ("tests", (".py",)), ("docs/examples", (".md",)),
                            ("contract", (".csv", ".json", ".jsonl", ".md", ".sql", ".tsv", ".txt"))):
        for path in sorted((REPO / folder).rglob("*")):
            name = path.relative_to(REPO)
            if (path.is_file() and not path.is_symlink() and path.suffix in allowed
                    and not any(part.startswith(".") for part in name.parts)):
                yield name


def _clean_build(path, preset, profile, variant):
    with TemporaryDirectory(prefix="alder-rebuild-") as scratch:
        for name in _source_files():
            target = Path(scratch) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / name, target)
        subprocess.run([sys.executable, "-E", "-B", "-m", "tools.generate_warehouse",
                        "--output-dir", str(path.resolve()), "--preset", preset,
                        "--profile", profile, "--variant", variant, "--seed", "2002",
                        "--catalog-version", VERSION], cwd=scratch, check=True)


def build_input(root, preset, profile, variant, run):
    path = root / "work" / run / profile / variant
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        if run == "second":
            _clean_build(path, preset, profile, variant)
        else:
            generate(path, profile, 2002, variant, VERSION, preset=preset, progress=progress)
    _bundle(path, preset, profile, variant).preflight()
    if run != "base":
        baseline = root / "work/base" / profile / variant
        for name in REBUILD_FILES:
            _require(digest(path / name) == digest(baseline / name), f"{path}: changed {name}")


def _walkthrough(connection, postgres):
    guide = (ROOT / "analyst-quick-start.md").read_text()
    query = guide.split("```sql\n", 1)[1].split("```", 1)[0]
    rows = [[str(v) if v is not None else None for v in row] for row in connection.execute(query)]
    _require(rows and rows == sorted(rows), "quick start source list missing or out of order")
    query = (ROOT / "tutorial/kettle.sql").read_text()
    factor = 100 if postgres else 1
    kettle = [[str(day), *(int(v * factor) for v in cents)] for day, *cents in connection.execute(query)]
    _require(kettle == KETTLE, "2016 kettle example changed")
    return {"quick_start": rows, "tutorial": kettle}


def inspect(connection, bundle, schema):
    from .audit import audit

    report = loader.inspect_database(connection, bundle, schema)
    _ordinary(json.dumps(report["metadata"]).encode())
    if schema:
        connection.execute("SET LOCAL search_path = warehouse, pg_catalog")
    report.update(_walkthrough(connection, bool(schema)))
    report["audit"] = audit(connection, bool(schema), bundle.manifest)
    if bundle.manifest["simulation"]["preset"] == "standard":
        _require(report["audit"]["calibration"]["passed"], "historical calibration outside tolerance")
    return report


def _new_database():
    name = "alder_" + secrets.token_hex(8)
    subprocess.run(["createdb", "--template=template0", "--encoding=UTF8", name], check=True)
    progress(f"Created {name}")
    return name


def _archive(root, preset, key):
    return root / ("analyst" if preset == "standard" else "preview") / f"alder-house-{VERSION}-{key}.tar.gz"


def load_pair(root, preset, profile, variant, engine):
    """Read back every table before packaging and again from a clean archive restore."""
    bundle = _bundle(root / "work/base" / profile / variant, preset, profile, variant)
    key = f"{engine}-{profile}-{variant}"
    sqlite = engine == "sqlite"
    payload = root / "work/loaded" / (key + (".sqlite" if sqlite else ".sql"))
    archive = _archive(root, preset, key)
    clean = root / "work/unpacked" / key
    reports = root / "maintainer/reports"
    for path in (payload, archive, clean, reports / f"{key}.json", reports / f"{key}.restored.json"):
        if path.exists():
            raise FileExistsError(path)
    payload.parent.mkdir(parents=True, exist_ok=True)
    archive.parent.mkdir(parents=True, exist_ok=True)
    if sqlite:
        destination = str(payload)
        original = loader.load_sqlite(bundle, payload, inspect, progress)
    else:
        destination = _new_database()
        original = loader.load_postgres(bundle, "dbname=" + destination, "warehouse", inspect, progress)
        subprocess.run(["pg_dump", "--schema=warehouse", "--no-owner", "--no-acl",
                        "--file", str(payload), "--dbname", destination], check=True)
    package.build(engine, payload, archive, contract=ROOT)
    package.extract(engine, archive, clean, contract=ROOT)
    extracted = clean / package.PAYLOAD[engine]
    _require(digest(payload) == digest(extracted), f"{key}: archived payload differs")
    if sqlite:
        restored_destination = str(extracted)
        restored = loader.verify_database(bundle, extracted, "", "warehouse", inspect)
    else:
        ddl, copied = dump_metadata(extracted, VERSION)
        _require(copied == sorted(bundle.tables), f"{key}: COPY inventory differs")
        _ordinary(ddl)
        restored_destination = _new_database()
        subprocess.run(["psql", "-X", "-q", "--set=ON_ERROR_STOP=1", "--single-transaction",
                        "--dbname", restored_destination, "--file", str(extracted)], check=True)
        restored = loader.verify_database(bundle, None, "dbname=" + restored_destination, "warehouse", inspect)
        original["ddl_sha256"] = restored["ddl_sha256"] = sha256(ddl).hexdigest()
    _require(original == restored, f"{key}: restored database evidence differs")
    common = {"archive": str(archive.relative_to(root)), "archive_sha256": digest(archive)}
    _save(reports / f"{key}.json", dict(original, destination=destination, **common))
    _save(reports / f"{key}.restored.json", dict(restored, destination=restored_destination, **common))


def _report(root, preset, profile, variant, engine, bundle):
    key = f"{engine}-{profile}-{variant}"
    reports = root / "maintainer/reports"
    original = _read_json(reports / f"{key}.json")
    restored = _read_json(reports / f"{key}.restored.json")
    destination = restored.pop("destination")
    _require(destination != original.pop("destination") and original == restored,
             f"{key}: clean restore verification differs")
    expected = [{k: entry[k] for k in ("table", "row_count", "sha256")} for entry in bundle.entries.values()]
    archive = _archive(root, preset, key)
    _require(original["engine"] == engine and original["engine_version"]
             and original["tables"] == expected and original["tutorial"] == KETTLE
             and original["manifest_sha256"] == digest(bundle.manifest_path)
             and original["archive"] == str(archive.relative_to(root)) and original["archive_sha256"] == digest(archive),
             f"{key}: database report differs from release inputs")
    if preset == "standard":
        _require(original["audit"]["calibration"]["passed"], f"{key}: failed calibration")
    validate_index_inventory(original["metadata"], engine, VERSION)
    _ordinary(json.dumps(original["metadata"]).encode())
    return original, destination


def _coverage(sqlite_path, database):
    from contextlib import closing
    import sqlite3
    from .coverage import coverage

    with loader._postgres("dbname=" + database) as connection:
        connection.execute("SET TRANSACTION READ ONLY")
        loader._postgres_session(connection)
        connection.execute("SET LOCAL search_path = warehouse, pg_catalog")
        remote = coverage(connection)
    with closing(sqlite3.connect(Path(sqlite_path).resolve().as_uri()+"?mode=ro", uri=True)) as sqlite:
        local = coverage(sqlite)
    _require(local == remote, "source coverage differs between engines")
    return local


def _examples(sqlite_path, database, preset):
    from .examples import verify_examples

    with loader._postgres("dbname=" + database) as connection:
        result = verify_examples(Path(sqlite_path), connection, "warehouse")
    # These questions find missing records. Complete coverage can return no rows.
    allowed = {"5.2", "5.9", "8.6"}
    if preset == "smoke":
        allowed.add("7.10")
    _require(result["count"] == result["matched"] == len(result["examples"]) == 100
             and result["errors"] == [] and set(result["empty"]) <= allowed,
             f"SQL examples matched {result['matched']}/{result['count']}, "
             f"empty {result['empty']}, errors {result['errors']}")
    return result


def verify(root, preset):
    """Require the complete release matrix before writing a release manifest."""
    maintainer = root / "maintainer"
    manifest = maintainer / "release-manifest.json"
    if manifest.exists():
        raise FileExistsError(manifest)
    accepted, definitions, examples = [], {}, {}
    for profile, variant in product(PROFILES, VARIANTS):
        for run in ("base", "first", "second"):
            path = root / "work" / run / profile / variant
            _require(path.is_dir(), f"{path}: missing build")
            build_input(root, preset, profile, variant, run)
        bundle = _bundle(root / "work/base" / profile / variant, preset, profile, variant)
        if variant == "v02":
            other = _bundle(root / "work/base" / profile / "v01", preset, profile, "v01")
            changed = {name for name, entry in bundle.entries.items() if entry != other.entries[name]}
            _require(changed == {"supplier_shipment_update"}, "ordinary records differ between variants")
        business = sum(table["domain"] != "reference" and bundle.entries[name]["row_count"] > 0
                       for name, table in bundle.tables.items())
        if preset == "standard":
            _require(business >= 200, "fewer than 200 populated business tables")
        pair, destinations = {}, {}
        for engine in package.PAYLOAD:
            report, destinations[engine] = _report(root, preset, profile, variant, engine, bundle)
            visible = report["metadata"], report.get("ddl_sha256")
            _require(definitions.setdefault(engine, visible) == visible, f"{engine}: analyst metadata differs")
            pair[engine] = (report["audit"], report["quick_start"], report["tutorial"])
            accepted.append({"engine": engine, "engine_version": report["engine_version"],
                             "profile": profile, "variant": variant, "tables": len(report["tables"]),
                             "business_tables": business, "rows": sum(e["row_count"] for e in report["tables"]),
                             "input_manifest_sha256": report["manifest_sha256"],
                             "file": report["archive"], "bytes": (root / report["archive"]).stat().st_size,
                             "sha256": report["archive_sha256"]})
        _require(pair["sqlite"] == pair["postgresql"], f"{profile}/{variant}: engine evidence differs")
        pair_examples = _examples(destinations["sqlite"], destinations["postgresql"], preset)
        pair_examples["coverage"] = _coverage(destinations["sqlite"], destinations["postgresql"])
        examples[f"{profile}-{variant}"] = pair_examples
    source = maintainer / "source.tar.gz"
    with tarfile.open(source, mode="x:gz") as archive:
        for name in _source_files():
            archive.add(REPO / name, arcname=str(name), recursive=False)
    for profile, variant in product(PROFILES, VARIANTS):
        inputs = maintainer / "inputs" / profile / variant
        inputs.mkdir(parents=True)
        for name in ("manifest.json", "dispatches.jsonl"):
            shutil.copyfile(root / "work/base" / profile / variant / "maintainer" / name, inputs / name)
        _save(maintainer / "reports" / f"examples-{profile}-{variant}.json", examples[f"{profile}-{variant}"])
    shutil.copytree(ROOT / "tutorial", root / "tutorial")
    shutil.copyfile(ROOT / "maintainer/release.md", maintainer / "README.md")
    _save(manifest, {"catalog_version": VERSION, "preset": preset, "seed": 2002, "horizon": HORIZON,
                     "release": VERSION if preset == "standard" else None, "clean_repetitions": 2,
                     "archives": accepted, "maintainer_source_sha256": digest(source)})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--preset", choices=("smoke", "standard"), default="standard")
    parser.add_argument("--step", choices=("all", "generate", "repeat", "sqlite", "postgres", "verify"), default="all")
    parser.add_argument("--profile", choices=("both", *PROFILES), default="both")
    parser.add_argument("--variant", choices=("both", *VARIANTS), default="both")
    args = parser.parse_args(argv)
    complete = args.profile == args.variant == "both"
    if args.step == "verify" and not complete:
        parser.error("--step verify requires both profiles and both variants")
    root = args.root.resolve()
    for data in package.docs(ROOT).values():
        _ordinary(data)
    for profile, variant in product(PROFILES, VARIANTS):
        if args.profile not in ("both", profile) or args.variant not in ("both", variant):
            continue
        case = root, args.preset, profile, variant
        progress(f"{profile}/{variant} {args.preset} {args.step}")
        if args.step in ("all", "generate"):
            build_input(*case, "base")
        if args.step in ("all", "repeat"):
            _bundle(root / "work/base" / profile / variant, args.preset, profile, variant)
            for run in ("first", "second"):
                build_input(*case, run)
        if args.step in ("all", "sqlite"):
            load_pair(*case, "sqlite")
        if args.step in ("all", "postgres"):
            load_pair(*case, "postgresql")
    if complete and args.step in ("all", "verify"):
        verify(root, args.preset)


if __name__ == "__main__":
    main()
