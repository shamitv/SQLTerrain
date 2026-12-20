"""Fast release rehearsal with actual 2.0 tables, retained fixtures and an isolated audit."""

import json
from pathlib import Path
import shutil
import tarfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.reference_bundle import publish
from tools.simulation import examples, release
from tools.simulation.config import resolve
from tools.warehouse_contract import ContractError


class SimulationReleaseTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.base = self.root / "work/base/small/v01"
        self.case = self.root, "smoke", "small", "v01"

    def emit(self):
        rows = json.loads((release.REPO / "contract/v1/maintainer/fixtures/discovery/common-rows.json").read_text())

        def populate(spool):
            for table, data in rows.items():
                for row in data:
                    spool.add_row(table, row)
            return []

        build = {"catalog_version": release.VERSION, "generator_version": "simulation-2.0.0",
                 "seed": 2002, "profile": "small", "variant": "v01", "coverage": release.HORIZON,
                 "simulation": resolve("small", "smoke")}
        publish(self.base, release.ROOT / "analyst", build, populate)

    def test_sqlite_preview_reopens_actual_archive_and_checks_both_walkthroughs(self):
        self.emit()
        audits = []

        def audit(connection, postgres, manifest):
            audits.append((postgres, manifest["profile"]))
            count, = connection.execute("SELECT COUNT(*) FROM store_sale_receipt").fetchone()
            return {"receipts": count, "calibration": {"passed": False}}

        with patch.dict("sys.modules", {"tools.simulation.audit": SimpleNamespace(audit=audit)}), \
                patch.object(release, "progress"):
            release.main(["--root", str(self.root), "--preset", "smoke", "--profile", "small",
                          "--variant", "v01", "--step", "sqlite"])
        self.assertEqual(audits, [(False, "small"), (False, "small")])
        bundle = release.loader.Bundle(self.base)
        report, location = release._report(*self.case, "sqlite", bundle)
        self.assertGreater(report["audit"]["receipts"], 0)
        self.assertTrue(report["quick_start"])
        self.assertEqual(report["tutorial"], release.KETTLE)
        self.assertEqual(len(report["tables"]), len(bundle.tables))
        self.assertEqual(Path(location).name, "warehouse.sqlite")
        self.assertFalse((self.root / "analyst").exists())
        archive = self.root / report["archive"]
        with tarfile.open(archive) as source:
            self.assertEqual(source.getnames(), [*release.package.DOCS, "warehouse.sqlite"])
            self.assertIn(b"2.0.0", source.extractfile("database-types.md").read())
        with self.assertRaises(FileExistsError):
            release.load_pair(*self.case, "sqlite")

        # The original and restored reports can agree and still predate the six indexes.
        read_json = release._read_json

        def stale_report(path):
            value = read_json(path)
            metadata = value["metadata"]
            metadata["objects"] = [row for row in metadata["objects"] if row[0] != "index" or row[3] is None]
            for table in metadata["tables"].values():
                table["indexes"] = [row for row in table["indexes"] if row[2] != "c"]
            return value

        with patch.object(release, "_read_json", side_effect=stale_report):
            with self.assertRaisesRegex(ContractError, "missing indexes"):
                release._report(*self.case, "sqlite", bundle)

        with archive.open("ab") as stream:
            stream.write(b"altered")
        with self.assertRaisesRegex(ContractError, "differs from release inputs"):
            release._report(*self.case, "sqlite", bundle)

    def test_preflight_checks_repeats_and_rejects_wrong_preset_or_altered_inputs(self):
        self.emit()
        first = self.root / "work/first/small/v01"
        shutil.copytree(self.base, first)
        release.build_input(*self.case, "first")
        with self.assertRaisesRegex(ContractError, "unexpected release input"):
            release.build_input(self.root, "standard", "small", "v01", "base")
        (first / "maintainer/dispatches.jsonl").write_bytes(b"extra dispatch")
        with self.assertRaisesRegex(ContractError, "changed maintainer/dispatches"):
            release.build_input(*self.case, "first")
        (self.base / "maintainer/tables/source_system.jsonl").write_bytes(b"")
        with self.assertRaisesRegex(ContractError, "SHA-256 mismatch"):
            release.build_input(*self.case, "base")

    def test_private_docs_and_partial_matrix_cannot_pass_verification(self):
        with self.assertRaisesRegex(ContractError, "private case"):
            release._ordinary(b"Notes for the Running_Quantity data")
        with self.assertRaisesRegex(ContractError, "missing build"):
            release.verify(self.root, "smoke")
        self.assertFalse((self.root / "maintainer/release-manifest.json").exists())
        allowed = set(release._source_files())
        self.assertIn(Path("tools/simulation/release.py"), allowed)
        self.assertIn(Path("contract/v2/maintainer/market.csv"), allowed)
        self.assertNotIn(Path(".env"), allowed)
        self.assertTrue(all(p.parts[0] in {"contract", "tools", "tests", "docs"} for p in allowed))

    def test_empty_example_allowance_and_mismatch_diagnostics(self):
        result = {"count": 100, "matched": 100, "errors": [], "empty": ["5.2", "5.9", "8.6"],
                  "examples": {name: {} for name, _ in examples.queries()}}
        with patch.object(release.loader, "_postgres"), patch.object(examples, "verify_examples", return_value=result):
            release._examples("clean.sqlite", "clean_pg", "standard")
            result["empty"].append("7.10")
            release._examples("clean.sqlite", "clean_pg", "smoke")
            with self.assertRaisesRegex(ContractError, "7.10"):
                release._examples("clean.sqlite", "clean_pg", "standard")
            result["errors"].append({"example": "1.2", "error": "amount differs"})
            with self.assertRaisesRegex(ContractError, "7.10.*amount differs"):
                release._examples("clean.sqlite", "clean_pg", "smoke")
