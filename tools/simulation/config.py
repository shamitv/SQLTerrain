"""Reproducible simulation settings stored only in the maintainer manifest."""

from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
from zoneinfo import TZPATH

from .market import ROOT, INPUTS
from ..warehouse_contract import _require

PRESETS = ('standard', 'pilot', 'smoke')


def zone_version():
    for path in TZPATH:
        tzfile = Path(path) / 'America/New_York'
        if tzfile.is_file():
            return sha256(tzfile.read_bytes()).hexdigest()
    try:
        return version('tzdata')
    except PackageNotFoundError as exc:
        raise ValueError('Missing time zone data for America/New_York') from exc


def resolve(profile, preset='standard', scale=100):
    if type(scale) is not int or scale <= 0 or preset not in PRESETS:
        raise ValueError('Expected a positive integer traffic percentage and a known preset')
    recipe = json.loads((INPUTS / 'profiles.json').read_text())[preset][profile]
    paths = [p for p in INPUTS.rglob('*') if p.suffix in ('.json', '.csv', '.txt', '.tsv')]
    if preset != "standard":
        paths = [p for p in paths if INPUTS / "people/standard" not in p.parents]
    old = ROOT.parent / 'v1/maintainer'
    paths.extend([old / 'profiles.json', *sorted((old / 'fixtures/discovery').glob('*.json'))])
    paths.append(ROOT / 'analyst/catalog.json')
    hashes = {str(p.relative_to(ROOT.parent)): sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
    return {'preset': preset, 'scale_percent': scale, 'settings': recipe, 'inputs': hashes,
            'time_zone_sha256_or_version': zone_version()}


def validate_inputs(config, profile):
    _require(isinstance(config, dict) and profile in ('small', 'full'), 'invalid simulation profile')
    try:
        expected = resolve(profile, config.get('preset'), config.get('scale_percent'))
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError('invalid simulation settings') from exc
    _require(config == expected, 'simulation input versions or scale differ from the manifest')
