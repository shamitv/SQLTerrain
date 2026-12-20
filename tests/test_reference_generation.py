import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.generate_warehouse import V1, generate, read_json
from tools.reference_bundle import publish
from tools.reference_examples import emit_reports, ordinary_partner_dispatches, reserved_dispatches
from tools.reference_population import Draws, Inventory, received_nightly_feed
from tools.verify_reference import Bundle, _shipment_evidence, check_repeat


FIXTURES = V1 / "maintainer/fixtures/discovery"


class ReferenceGenerationTest(unittest.TestCase):
    def test_store_wide_nightly_feed_gap(self):
        self.assertFalse(received_nightly_feed(17, date(2016, 6, 2)))
        self.assertTrue(received_nightly_feed(17, date(2016, 6, 1)))
        self.assertTrue(received_nightly_feed(17, date(2016, 6, 3)))
        self.assertTrue(received_nightly_feed(24, date(2016, 6, 2)))

    def test_reject_inputs_before_creating_output(self):
        with TemporaryDirectory() as directory:
            parent = Path(directory) / "absent"
            for arguments in (
                {"profile": "unknown"}, {"profile": "small", "seed": 2**63},
                {"profile": "full", "variant": "unknown"}, {"profile": "full", "catalog_version": "99.0.0"},
            ):
                with self.subTest(**arguments), self.assertRaises(ValueError):
                    generate(parent / "bundle", **arguments)
                self.assertFalse(parent.exists())

    def test_draws_are_anchored_to_identity(self):
        draws = Draws(2002)
        keys = [(17, "2016-05-31", slot) for slot in range(3)]
        encoded = b'[2002,"store_sale",[17,"2016-05-31",0],"day"]'
        expected = int.from_bytes(hashlib.sha256(encoded).digest()[:8], "big")
        forward = {key: draws.value("store_sale", key, "day") for key in keys}
        backward = {key: draws.value("store_sale", key, "day") for key in reversed(keys)}
        self.assertEqual(forward, backward)
        self.assertEqual(forward[keys[0]], expected)
        self.assertNotEqual(forward[keys[0]], Draws(2003).value("store_sale", keys[0], "day"))

    def test_fifo_across_lots_and_return(self):
        inventory = Inventory()
        inventory.receive(17, "KTL-100", "LT-1", 2)
        inventory.receive(17, "KTL-100", "LT-2", 3)
        self.assertEqual(list(inventory.take(17, "KTL-100", 3)), [("LT-1", 2), ("LT-2", 1)])
        inventory.receive(17, "KTL-100", "LT-1", 1)
        self.assertEqual(list(inventory.take(17, "KTL-100", 3)), [("LT-2", 2), ("LT-1", 1)])
        self.assertEqual(inventory.quantities[17, "KTL-100"], 0)
        with self.assertRaisesRegex(ValueError, "insufficient stock"):
            list(inventory.take(17, "KTL-100", 1))

    def test_abort_after_files_then_retry_without_replacing_bundle(self):
        shared = read_json(FIXTURES / "common-rows.json")
        updates = read_json(FIXTURES / "shipment-updates.json")["v01"]
        recipe = read_json(V1 / "maintainer/profiles.json")

        def populate(spool):
            for name, rows in {**shared, "supplier_shipment_update": updates}.items():
                for row in rows:
                    spool.add_row(name, row)
            return []

        build = {"catalog_version": "1.0.0", "generator_version": "test-1", "profile": "small", "seed": 2002,
                 "variant": "v01", "coverage": recipe["coverage"]}
        with TemporaryDirectory() as directory:
            root = Path(directory)
            original, retry = root / "original", root / "retry"
            self.assertEqual(publish(original, V1 / "analyst", build, populate), (33, 168))
            before = Bundle(original).manifest_digest()

            def interrupt(stage):
                if stage == "Validating portable tables":
                    files = list(root.glob(".retry.staging-*/bundle/maintainer/tables/*.jsonl"))
                    self.assertEqual(len(files), 33)
                    raise KeyboardInterrupt

            with self.assertRaises(KeyboardInterrupt):
                publish(retry, V1 / "analyst", build, populate, progress=interrupt)
            self.assertFalse(retry.exists())
            self.assertFalse(list(root.glob(".retry.staging-*")))
            self.assertEqual(publish(retry, V1 / "analyst", build, populate), (33, 168))
            check_repeat(Bundle(original), Bundle(retry))
            with self.assertRaises(FileExistsError):
                publish(original, V1 / "analyst", build, populate)
            self.assertEqual(Bundle(original).manifest_digest(), before)

    def test_emitted_partner_evidence_uses_receiving_and_scope_controls(self):
        shared = read_json(FIXTURES / "common-rows.json")
        templates = read_json(FIXTURES / "shipment-updates.json")["v01"]
        recipe = read_json(V1 / "maintainer/profiles.json")
        scope = recipe["shipment_scope"]
        with TemporaryDirectory() as directory:
            for variant, reading, expected in (("v01", "sum", 5), ("v02", "latest", 3)):
                with self.subTest(variant=variant):
                    choice = recipe["variants"][variant]

                    def populate(spool):
                        for name, rows in shared.items():
                            for row in rows:
                                spool.add_row(name, row)
                        physical = reserved_dispatches(templates, choice) + ordinary_partner_dispatches(spool, 2002)
                        emit_reports(spool, physical, scope, choice["rule"])
                        return physical

                    build = {"catalog_version": "1.0.0", "generator_version": "test-1", "profile": "small", "seed": 2002,
                             "variant": variant, "coverage": recipe["coverage"]}
                    target = Path(directory) / variant
                    publish(target, V1 / "analyst", build, populate)
                    evidence = _shipment_evidence(Bundle(target), scope)
                    self.assertEqual(evidence["supported_reading"], reading)
                    self.assertEqual(evidence["open_line"]["shipped"], expected)
                    self.assertEqual(len(evidence["outside_scope_controls"]), 3)
from datetime import date
