"""Generate a reproducible Alder House reference warehouse bundle."""

import argparse
import json
from pathlib import Path
import signal
import sqlite3
import sys

from .reference_bundle import publish
from .reference_examples import emit_reports, ordinary_partner_dispatches, reserved_dispatches
from .reference_population import RetailHistory
from .history_examples import emit_history_examples
from .expansion import emit_expansion


V1 = Path(__file__).resolve().parents[1] / "contract/v1"
V1_1 = V1.with_name("v1.1")
V1_2 = V1.with_name("v1.2")
CATALOGS = {"1.0.0": V1, "1.1.0": V1_1, "1.2.0": V1_2, "2.0.0": V1.with_name("v2")}
GENERATOR_VERSION = "phase02-1.0.0"
HISTORY_GENERATOR_VERSION = "phase03-1.1.0"
EXPANSION_GENERATOR_VERSION = "phase04-1.2.0"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def retained_events(spool, shared, templates, choice, recipe, seed, historical):
    """Keep portable builds and calibration dry runs on the same historical inputs."""
    for table, rows in shared.items():
        for row in rows:
            spool.add_row(table, row)
    dispatches = reserved_dispatches(templates, choice)
    dispatches.extend(ordinary_partner_dispatches(spool, seed))
    emit_reports(spool, dispatches, recipe["shipment_scope"], choice["rule"])
    if historical:
        emit_history_examples(spool.add, dispatches)
    return dispatches


def generate(output, profile, seed=None, variant=None, catalog_version="1.0.0", *,
             progress=lambda stage: None, preset="standard", scale=100):
    recipe = read_json(V1 / "maintainer/profiles.json")
    if catalog_version not in CATALOGS:
        raise ValueError(f"unsupported catalog version {catalog_version!r}")
    simulation = catalog_version == "2.0.0"
    if not simulation and (preset != "standard" or scale != 100):
        raise ValueError("volume controls require catalog 2.0.0")
    historical = catalog_version != "1.0.0"
    expanded = catalog_version == "1.2.0"
    if profile not in recipe["profiles"]:
        raise ValueError(f"unknown profile {profile!r}")
    if seed is None:
        seed = recipe["reference_seed"]
    if type(seed) is not int or not -(2**63) <= seed < 2**63:
        raise ValueError("seed must be a signed 64-bit integer")
    if variant is None:
        variant = recipe["default_variant"]
    if variant not in recipe["variants"]:
        raise ValueError(f"unknown variant {variant!r}")
    fixture = V1 / "maintainer/fixtures/discovery"
    shared = read_json(fixture / "common-rows.json")
    templates = read_json(fixture / "shipment-updates.json")[recipe["default_variant"]]
    choice = recipe["variants"][variant]

    def populate(spool):
        dispatches = retained_events(spool, shared, templates, choice, recipe, seed, historical)
        if simulation:
            from .simulation.engine import Simulation
            Simulation(spool, settings, seed, shared).populate(progress)
            return dispatches
        RetailHistory(spool, recipe, profile, seed, shared, historical=historical).populate(progress)
        if expanded:
            emit_expansion(spool, profile, progress)
        return dispatches

    generator_version = {"1.0.0": GENERATOR_VERSION, "1.1.0": HISTORY_GENERATOR_VERSION,
                         "1.2.0": EXPANSION_GENERATOR_VERSION, "2.0.0": "simulation-2.0.0"}[catalog_version]
    build = {"catalog_version": catalog_version, "generator_version": generator_version, "profile": profile,
             "seed": seed, "variant": variant, "coverage": recipe["coverage"]}
    if simulation:
        from .simulation.config import resolve
        settings = resolve(profile, preset, scale)
        build["simulation"] = settings
    return publish(output, CATALOGS[catalog_version] / "analyst", build, populate, progress=progress)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preset", choices=("standard", "pilot", "smoke"), default="standard",
                        help="2.0 simulation size. Pilot and smoke are development checks")
    parser.add_argument("--scale", type=int, default=100, help="2.0 traffic as a percentage of the preset")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--profile", required=True, choices=("small", "full"))
    parser.add_argument("--seed", type=int, help="default: recipe reference seed (2002)")
    parser.add_argument("--variant", help="default: recipe default variant (v01)")
    parser.add_argument("--catalog-version", choices=CATALOGS, default="1.0.0")
    args = parser.parse_args(argv)
    try:
        tables, rows = generate(args.output_dir, args.profile, args.seed, args.variant, args.catalog_version,
                                preset=args.preset, scale=args.scale,
                                progress=lambda stage: print(stage, file=sys.stderr, flush=True))
    except KeyboardInterrupt:
        print("Reference generation interrupted.", file=sys.stderr)
        return 130
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f"Reference generation failed: {error}", file=sys.stderr)
        return 1
    print(f"Published {tables} tables and {rows} rows at {args.output_dir}")
    return 0


def _interrupt_on_term(signum, frame):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _interrupt_on_term)
    sys.exit(main())
