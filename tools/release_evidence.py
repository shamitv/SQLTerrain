"""Verify the Phase 6 record and write the local release manifest."""

import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

from tools.load_warehouse import Bundle
from tools.package_release import docs
from tools.verify_database_pairs import PRIVATE_TOKENS, verify_database_pairs
from tools.warehouse_contract import ContractError, _require
from tools.warehouse_sql import index_ddl, index_definitions


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def compare_rebuilds(source, work, profile, variant):
    baseline_path = source / profile / variant
    baseline = Bundle(baseline_path)
    manifest = baseline.manifest
    _require(manifest["catalog_version"] == "1.2.0" and manifest["seed"] == 2002
             and manifest["profile"] == profile and manifest["variant"] == variant
             and manifest["coverage"] == {"from": "2002-01-01", "through": "2025-12-31"},
             f"{baseline_path}: release input differs")
    business = sum(baseline.entries[name]["row_count"] > 0 and table["domain"] != "reference"
                   for name, table in baseline.tables.items())
    _require(len(baseline.tables) == 201 and business == 200, "unexpected populated table counts")
    relative = ("analyst/catalog.json", "analyst/README.md", "maintainer/manifest.json",
                "maintainer/dispatches.jsonl")
    hashes = {name: digest(baseline_path / name) for name in relative}
    for repetition in ("first", "second"):
        path = work / repetition / profile / variant
        for name, expected in hashes.items():
            _require(digest(path / name) == expected, f"{path}: changed {name}")
        Bundle(path).preflight()
    return {"profile": profile, "variant": variant, "repetitions": 2, "business_tables": business,
            "generator_version": manifest["generator_version"],
            "manifest_sha256": hashes["maintainer/manifest.json"]}


def dump_metadata(path, catalog_version="1.2.0"):
    """Compare the exported SQL outside COPY data and check the allowed relation inventory."""
    statements = []
    copies = []
    allowed_objects = {b"SCHEMA", b"TABLE", b"CONSTRAINT", b"FK CONSTRAINT"}
    # Match each pg_dump header to its own statement, regardless of dump order.
    remaining = {
        f"-- Name: {name}; Type: INDEX; Schema: warehouse; Owner: -\n".encode():
            (index_ddl(name, table, columns, "postgresql", schema_sql="warehouse") + ";\n").encode()
        for name, (table, columns) in index_definitions(catalog_version).items()
    }
    pending = None
    reading_data = False
    with path.open("rb") as stream:
        for line in stream:
            if reading_data:
                if line == b"\\.\n":
                    reading_data = False
                continue
            if pending is not None and line.strip() not in (b"", b"--"):
                _require(line == pending, f"{path}: expected {pending!r}, found {line!r}")
                pending = None
            elif line in remaining:
                pending = remaining.pop(line)
            elif line.startswith(b"-- Name: "):
                identity = re.fullmatch(rb"-- Name: .+; Type: (.+); Schema: (?:warehouse|-); Owner: -\n", line)
                _require(identity is not None and identity[1] in allowed_objects,
                         f"{path}: unexpected object metadata {line!r}")
            elif re.match(rb"\s*CREATE\s+(?:UNIQUE\s+)?INDEX\b", line, re.IGNORECASE):
                raise ContractError(f"{path}: unexpected index statement {line!r}")
            if line.startswith(b"COPY "):
                table = re.fullmatch(rb"COPY warehouse\.([a-z0-9_]+) \(.+\) FROM stdin;\n", line)
                _require(table is not None, f"{path}: unexpected COPY target")
                copies.append(table[1].decode())
                reading_data = True
            if not line.startswith((b"\\restrict ", b"\\unrestrict ")):
                statements.append(line)
    _require(not reading_data, f"{path}: truncated COPY")
    _require(pending is None, f"{path}: missing index statement {pending!r}")
    _require(not remaining, f"{path}: missing index definitions {list(remaining)!r}")
    return b"".join(statements), sorted(copies)


def evidence(source, work, output, revision):
    reports_dir = work / "reports"
    pairs = verify_database_pairs(source, reports_dir)
    rebuilds, archives = [], []
    expected_tables = sorted(Bundle(source / "small/v01").tables)
    visible = [*docs().values()]
    for profile in ("small", "full"):
        paired_dump = None
        for variant in ("v01", "v02"):
            rebuilds.append(compare_rebuilds(source, work, profile, variant))
            same_case = {}
            for engine in ("sqlite", "postgresql"):
                prefix = f"{engine}-{profile}-{variant}"
                archive = output / "analyst" / f"alder-house-1.2.0-{prefix}.tar.gz"
                retained = json.loads((reports_dir / f"{prefix}.json").read_text())
                restored = json.loads((reports_dir / f"{prefix}.restored.json").read_text())
                _require(restored == retained, f"{prefix}: clean archive database differs from retained database")
                for suffix in (".cases.json", ".cases.observed.json"):
                    current = (reports_dir / f"{prefix}{suffix}").read_bytes()
                    _require(suffix not in same_case or same_case[suffix] == current,
                             f"{prefix}: {suffix} differs across engines")
                    same_case[suffix] = current
                archives.append({"file": str(archive.relative_to(output)), "bytes": archive.stat().st_size,
                                 "sha256": digest(archive), "engine": engine, "engine_version": retained["engine_version"],
                                 "profile": profile, "variant": variant, "tables": len(retained["tables"]),
                                 "rows": sum(row["row_count"] for row in retained["tables"]),
                                 "input_manifest_sha256": retained["manifest_sha256"]})
            ddl, copied = dump_metadata(work / "unpacked" / f"postgresql-{profile}-{variant}" / "warehouse.sql")
            _require(copied == expected_tables, "exported COPY inventory differs")
            if paired_dump is not None:
                _require(paired_dump == ddl, f"{profile}: paired PostgreSQL exported definitions differ")
            paired_dump = ddl
            visible.append(ddl)
    for token in (*PRIVATE_TOKENS, "4817", "alder_small_a", "alder_small_b", "alder_full_a", "alder_full_b"):
        _require(all(token.encode() not in value for value in visible), f"private identifier exposed: {token}")
    tutorial_result = (reports_dir / "tutorial-results.txt").read_text()
    _require(tutorial_result.splitlines() == ["('2016-05-31', 10000, 1000, 9000)",
                                             "('2016-06-01', 9000, 1000, 9000)"], "tutorial did not reproduce")
    return {"release": "1.2.0", "source_revision": revision, "catalog_version": "1.2.0", "seed": 2002,
            "horizon": {"from": "2002-01-01", "through": "2025-12-31"},
            "rebuilds": rebuilds, "analyst_archives": archives, "paired_metadata": pairs,
            "tutorial_output": tutorial_result.splitlines()}


def publish(source, work, output, revision):
    manifest = evidence(source, work, output, revision)
    maintainer = output / "maintainer"
    tutorial = output / "tutorial"
    maintainer.mkdir()
    shutil.copytree(Path("contract/v1.2/tutorial"), tutorial)
    shutil.copytree(work / "reports", maintainer / "reports")
    (maintainer / "inputs").mkdir()
    for profile in ("small", "full"):
        shutil.copyfile(source / f"{profile}-evidence.json", maintainer / "inputs" / f"{profile}-evidence.json")
        for variant in ("v01", "v02"):
            baseline = Bundle(source / profile / variant)
            shutil.copyfile(baseline.manifest_path, maintainer / "inputs" / f"{profile}-{variant}.manifest.json")
            shutil.copyfile(baseline.manifest_path.parent / "dispatches.jsonl",
                            maintainer / "inputs" / f"{profile}-{variant}.dispatches.jsonl")
    shutil.copyfile(Path("contract/v1.2/maintainer/release-build.md"), maintainer / "README.md")
    source_archive = maintainer / "source.tar.gz"
    subprocess.run(["git", "archive", "--format=tar.gz", f"--output={source_archive}", revision], check=True)
    with tarfile.open(source_archive) as source_tar:
        names = set(source_tar.getnames())
        _require({"tools/generate_warehouse.py", "tools/verify_release_cases.py", "tools/release_evidence.py",
                  "contract/v1.2/analyst/catalog.json", "contract/v1.2/tutorial/kettle.sql"} <= names,
                 "maintainer source archive is incomplete")
    manifest["maintainer_source_sha256"] = digest(source_archive)
    with (maintainer / "release-manifest.json").open("x") as stream:
        json.dump(manifest, stream, indent=2)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("build/expansion"))
    parser.add_argument("--work", type=Path, default=Path("build/release/work"))
    parser.add_argument("--output", type=Path, default=Path("build/release/1.2.0"))
    parser.add_argument("--source-revision", required=True)
    args = parser.parse_args()
    publish(args.input, args.work, args.output, args.source_revision)


if __name__ == "__main__":
    main()
