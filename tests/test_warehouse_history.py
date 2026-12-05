import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.generate_warehouse import V1, V1_1, read_json
from tools.history_audit import _effective, _verify_intervals, match_observations, observation, registered_observations
from tools.history_examples import emit_history_examples
from tools.reference_bundle import publish
from tools.reference_examples import emit_reports, ordinary_partner_dispatches, reserved_dispatches
from tools.verify_history import _may_merchandise_adjustment, _pickup_reconciliation, _replay_reconciliation, exercise_controls, observe_arrivals
from tools.verify_reference import Bundle
from tools.warehouse_contract import ContractError, load_catalog, validate_bundle


class WarehouseHistoryTest(unittest.TestCase):
    def test_history_catalog_adds_tables_and_preserves_base_definitions(self):
        existing = load_catalog(V1 / "analyst/catalog.json")
        historical = load_catalog(V1_1 / "analyst/catalog.json")
        self.assertEqual({name: historical[name] for name in existing}, existing)
        self.assertEqual(set(historical) - set(existing), {"supplier_shipment_update_arrival", "source_item_import",
                         "store_sale_line_promotion", "web_order_reservation", "web_order_pickup"})

    def test_manifest_version_must_match_the_selected_catalog(self):
        fixture = V1 / "maintainer/fixtures/encoding"
        manifest = read_json(fixture / "valid/manifest.json")
        manifest["catalog_version"] = "1.1.0"
        with TemporaryDirectory() as temp:
            changed = Path(temp) / "manifest.json"
            changed.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ContractError, "catalog version mismatch"):
                validate_bundle(fixture / "catalog.json", changed)

    def test_observations_match_key_source_and_day(self):
        expected = {observation("missing_store_close", "store_inventory_daily", "2016-06-02", 17)}
        match_observations(expected, expected)
        for different in (
            observation("missing_store_close", "store_inventory_daily", "2016-06-03", 17),
            observation("missing_store_close", "store_inventory_daily", "2016-06-02", 1000),
            observation("missing_store_close", "regional_stock", "2016-06-02", 17),
            observation("partial_store_close", "store_inventory_daily", "2016-06-02", 17),
        ):
            with self.subTest(observed=different), self.assertRaisesRegex(ValueError, r"missing 1 .*unexpected 1"):
                match_observations({different}, expected)

    def test_tier_boundary_is_half_open(self):
        rows = [{"valid_from": "2014-05-01T12:00:00.000000Z", "valid_to": "2016-06-01T04:00:00.000000Z", "tier_name": "Silver"},
                {"valid_from": "2016-06-01T04:00:00.000000Z", "valid_to": None, "tier_name": "Gold"}]
        index = {("alder_loyalty", "4817"): rows}
        _verify_intervals(index, "tier", adjacent=True)
        self.assertEqual(_effective(rows, "2016-06-01T04:00:00.000000Z"), [rows[1]])
        rows[0]["valid_to"] = "2016-06-01T04:00:00.000001Z"
        with self.assertRaisesRegex(ValueError, "overlapping tier intervals"):
            _verify_intervals(index, "tier", adjacent=True)

    def test_emitted_replay_pickups_and_refunds(self):
        recipe = read_json(V1 / "maintainer/profiles.json")
        fixture = V1 / "maintainer/fixtures/discovery"
        common = read_json(fixture / "common-rows.json")
        templates = read_json(fixture / "shipment-updates.json")["v01"]
        register = read_json(V1_1 / "maintainer/scenarios.json")
        expected = {item for item in registered_observations(register) if item[0] == "repeated_shipment_arrival"}

        def build_example(spool, variant):
            for name, rows in common.items():
                for row in rows:
                    spool.add_row(name, row)
            spool.add("location", 1000, "Alder House", "store", "America/New_York", "2002-01-01", None, "2009-01-01")
            spool.add("location", 3000, "Regional Housewares", "store", "America/New_York", "2018-01-01", None, "2018-01-01")
            spool.add("accounting_period", "2022-04", "2022-04-01", "2022-05-01", "2022-05-02T20:00:00.000000Z")
            choice = recipe["variants"][variant]
            dispatches = reserved_dispatches(templates, choice) + ordinary_partner_dispatches(spool, 2002)
            emit_reports(spool, dispatches, recipe["shipment_scope"], choice["rule"])
            emit_history_examples(spool.add, dispatches)
            return dispatches

        with TemporaryDirectory() as temp:
            for variant, supported, raw_sum in (("v01", "sum", 11), ("v02", "latest", 14)):
                with self.subTest(variant=variant):
                    build = {"catalog_version": "1.1.0", "generator_version": "phase03-test", "profile": "small",
                             "seed": 2002, "variant": variant, "coverage": recipe["coverage"]}
                    target = Path(temp) / variant
                    publish(target, V1_1 / "analyst", build, lambda spool: build_example(spool, variant))
                    bundle = Bundle(target)
                    observed, messages, arrivals = observe_arrivals(bundle)
                    match_observations(observed, expected)
                    result = _replay_reconciliation(bundle, supported, messages, arrivals)
                    self.assertEqual(result["raw_sum"], raw_sum)
                    self.assertEqual(result["physical_receipts"], 8)
                    self.assertEqual(_pickup_reconciliation(bundle)["web_partial_refund"], "40.00")
                    self.assertEqual(_may_merchandise_adjustment(bundle)["may_merchandise_change"], "-90.00")
                    controls = exercise_controls(bundle, register)
                    self.assertIn("missing 1", controls["missing"])
                    self.assertIn("unexpected 1", controls["unexpected"])
                    self.assertEqual(observe_arrivals(bundle)[0], expected)
