import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.package_release import build, docs, extract
from tools.warehouse_contract import ContractError


class AnalystPackageTests(unittest.TestCase):
    def test_archive_uses_neutral_names_and_only_ordinary_docs(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            payload = root / "small-v01.sqlite"
            payload.write_bytes(b"database sample")
            archive = root / "release.tar.gz"
            build("sqlite", payload, archive)
            with self.assertRaises(FileExistsError):
                build("sqlite", payload, archive)
            with tarfile.open(archive) as packed:
                self.assertEqual(packed.getnames(), [*docs(), "warehouse.sqlite"])
            extract("sqlite", archive, root / "clean")
            self.assertEqual((root / "clean/warehouse.sqlite").read_bytes(), payload.read_bytes())
            with self.assertRaisesRegex(ContractError, "unexpected member"):
                extract("postgresql", archive, root / "wrong-engine")

    def test_failed_build_leaves_a_fresh_destination(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "release.tar.gz"
            with self.assertRaises(FileNotFoundError):
                build("sqlite", root / "missing.sqlite", archive)
            self.assertEqual(list(root.iterdir()), [])
