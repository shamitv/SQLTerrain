"""Build and extract an Alder House analyst archive with a fixed member list."""

import argparse
from contextlib import closing
import os
from pathlib import Path
import shutil
import tarfile
from tempfile import TemporaryDirectory

from tools.release_queries import CONTRACT
from tools.warehouse_contract import _require

DOCS = ("README.md", "database-types.md", "analyst/README.md", "analyst/catalog.json")
PAYLOAD = {"sqlite": "warehouse.sqlite", "postgresql": "warehouse.sql"}


def docs(contract=CONTRACT):
    return {name: (contract / ("analyst-quick-start.md" if name == "README.md" else name)).read_bytes()
            for name in DOCS}


def build(engine, source, archive, *, contract=CONTRACT):
    if os.path.lexists(archive):
        raise FileExistsError(archive)
    with TemporaryDirectory(prefix=".analyst-", dir=archive.parent) as scratch:
        root = Path(scratch)
        for name, value in docs(contract).items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
        pending = root / "archive.tar.gz"
        with tarfile.open(pending, mode="w:gz", compresslevel=3) as output:
            for name in DOCS:
                output.add(root / name, arcname=name, recursive=False)
            output.add(source, arcname=PAYLOAD[engine], recursive=False)
        os.link(pending, archive)


def extract(engine, archive, destination, *, contract=CONTRACT):
    ordinary = docs(contract)
    expected = (*DOCS, PAYLOAD[engine])
    destination.mkdir(parents=True, exist_ok=False)
    with tarfile.open(archive, mode="r:gz") as source:
        for name in expected:
            member = source.next()
            _require(member is not None and member.isfile() and member.name == name,
                     f"{archive}: unexpected member while extracting {name}")
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with closing(source.extractfile(member)) as stream, target.open("xb") as output:
                shutil.copyfileobj(stream, output)
            if name in ordinary:
                _require(target.read_bytes() == ordinary[name], f"{archive}: ordinary file differs: {name}")
        _require(source.next() is None, f"{archive}: unexpected extra archive member")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "extract"))
    parser.add_argument("engine", choices=PAYLOAD)
    parser.add_argument("archive", type=Path)
    parser.add_argument("path", type=Path, help="source database on build or clean extraction directory")
    args = parser.parse_args()
    if args.action == "build":
        build(args.engine, args.path, args.archive)
    else:
        extract(args.engine, args.archive, args.path)


if __name__ == "__main__":
    main()
