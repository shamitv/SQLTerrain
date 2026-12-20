"""Offline review of fictional text. Run with --help for the authoring workflow."""

import argparse
import csv
from dataclasses import dataclass
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import re

CONTENT = Path(__file__).resolve().parents[2] / "contract/v2/maintainer/content"

MATERIALS = {
    "COTTON": "Cotton", "LINEN": "Linen", "WOOL": "Wool", "WAX": "Candle wax",
    "STEEL": "Stainless steel", "IRON": "Cast iron", "ENAMEL": "Enamel",
    "GLASS": "Glass", "RESIN": "Resin", "OIL": "Fragrance oil", "RATTAN": "Rattan",
    "SEAGRASS": "Seagrass", "ASH": "Ash wood", "CORK": "Cork", "STONEWARE": "Stoneware",
}
# Each purchasing trade has a restricted bill of materials and set of finishes.
TRADES = {
    "textiles": ("Textile Mills", {"COTTON", "LINEN", "WOOL"}, {"woven"}),
    "ceramics": ("Pottery", {"STONEWARE", "CORK"}, {"glaze"}),
    "fragrance": ("Candle & Scent", {"WAX", "COTTON", "OIL", "RATTAN", "GLASS"}, {"scent"}),
    "basketry": ("Basket Works", {"SEAGRASS", "COTTON"}, {"natural"}),
    "metalwork": ("Metalcraft", {"IRON", "STEEL", "RESIN", "ENAMEL"}, {"hardware", "metal", "enamel"}),
    "glassware": ("Glassworks", {"GLASS", "STEEL"}, {"glass", "lid"}),
    "woodwork": ("Woodcraft", {"ASH", "GLASS"}, {"wood"}),
}
PALETTES = {
    "woven": ("Indigo", "Sage", "Rust", "Parchment", "Spruce", "Terracotta", "Denim", "Ivory"),
    "glaze": ("Salt White", "Biscuit", "Juniper", "Cobalt", "Mist", "Celadon", "Slate", "Flax"),
    "scent": ("Bay Leaf", "Spiced Pear", "Lemon Verbena", "Balsam", "Lilac", "Cedar", "Bergamot"),
    "natural": ("Oat", "Chestnut", "Honey", "Natural", "Toasted Straw", "Walnut"),
    "enamel": ("Poppy", "Ink", "Cream", "Burgundy", "Midnight", "Fern"),
    "lid": ("Black Lid", "Silver Lid", "Olive Lid", "White Lid"),
    "hardware": ("Pewter", "Matte Black", "Antique Brass", "Graphite"),
    "metal": ("Polished", "Satin", "Brushed", "Mirror"),
    "wood": ("Natural Ash", "Walnut Stain", "Oak Stain", "Whitewash"),
    "glass": ("Clear", "Smoke", "Amber", "Sea Glass"),
}


@dataclass(frozen=True)
class Family:
    code: str
    department: str
    category: str
    family: str
    title: str
    size: str
    finish_group: str
    materials: tuple[tuple[str, int], ...]
    trade: str
    first_year: int
    low_cents: int
    high_cents: int
    case_units: int
    unit_g: int
    case_mm: tuple[int, int, int]

    @classmethod
    def parse(cls, row):
        values = dict(row)
        for key in ("first_year", "low_cents", "high_cents", "case_units", "unit_g"):
            values[key] = int(values[key])
        values["materials"] = tuple((k, int(v)) for k, v in (
            piece.split(":") for piece in values["materials"].split("|")))
        values["case_mm"] = tuple(map(int, values["case_mm"].split("x")))
        rule = cls(**values)
        components = {code for code, _ in rule.materials}
        if (rule.trade not in TRADES or rule.finish_group not in TRADES[rule.trade][2]
                or rule.finish_group not in PALETTES
                or len(components) != len(rule.materials) or not components <= TRADES[rule.trade][1]
                or any(n <= 0 for _, n in rule.materials) or sum(dict(rule.materials).values()) != 100):
            raise ValueError(f"{rule.code}: invalid material or finish for {rule.trade}")
        if (not 2002 <= rule.first_year <= 2025 or not 0 < rule.low_cents <= rule.high_cents
                or len(rule.case_mm) != 3 or min(rule.unit_g, rule.case_units, *rule.case_mm) < 1
                or rule.case_units * rule.unit_g > 25000 or not all(values.values())):
            raise ValueError(f"{rule.code}: invalid family, eligibility, price or pack")
        return rule


@cache
def families():
    with (CONTENT / "families-1.csv").open(encoding="utf-8", newline="") as stream:
        rows = tuple(Family.parse(row) for row in csv.DictReader(stream))
    if not rows or len({family.code for family in rows}) != len(rows):
        raise ValueError("missing or duplicate family")
    return rows


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


# Screen obvious violations before editorial review. Never publish a draft automatically.
EXCLUDED = re.compile(
    r"\b(?:tutorial|evidence|scenario|variant|answer|fixture|benchmark|seed|mapping|solution|"
    r"certified|guaranteed|organic|sustainable|nonstick|safe|free|sale|discount|limited|"
    r"smartphone|bluetooth|wireless|app|usb|tiktok|wifi|ai|alexa)\b", re.I)
STREET = re.compile(r".+ (?:Street|Road|Lane|Circle|Drive|Way|Court|Place|Row|Terrace|Path|Pike|Loop|"
                    r"Avenue|Boulevard|Walk|Square|Run|Alley|Bend)")


def validate_content(data):
    if not isinstance(data, dict) or data.keys() != {
            "version", "brands", "collections", "suppliers", "campaigns", "streets", "copy"}:
        raise ValueError("unexpected creative content fields")
    if not re.fullmatch(r"retail-[1-9][0-9]*", str(data["version"])):
        raise ValueError("invalid creative version")
    if (not isinstance(data["brands"], dict) or data["brands"].get("ALDER") != "Alder House"
            or not all(re.fullmatch("[A-Z]{2,10}", key) for key in data["brands"])):
        raise ValueError("invalid brand codes")
    if not isinstance(data["copy"], dict) or data["copy"].keys() != {f.code for f in families()}:
        raise ValueError("copy must cover exactly the merchandise families")
    for key, minimum in (("collections", 96), ("suppliers", 72), ("campaigns", 12), ("streets", 128)):
        if not isinstance(data[key], list) or len(data[key]) < minimum:
            raise ValueError(f"insufficient {key}")
    if len(data["campaigns"]) != 12 or data["collections"][0] != "Harbor Stripe":
        raise ValueError("invalid monthly campaign or core collection")
    for key, records in data.items():
        if key == "version":
            continue
        seen = set()
        for phrase in (records.values() if isinstance(records, dict) else records):
            if (not isinstance(phrase, str) or not re.fullmatch(r"[A-Za-z][A-Za-z ,.'&-]{1,119}", phrase)
                    or EXCLUDED.search(phrase) or " ".join(phrase.split()) != phrase):
                raise ValueError(f"invalid text in {key}: {phrase!r}")
            if phrase.casefold() in seen:
                raise ValueError(f"duplicate text in {key}: {phrase!r}")
            seen.add(phrase.casefold())
            if key == "streets" and not STREET.fullmatch(phrase):
                raise ValueError(f"invalid street: {phrase!r}")
            if key == "copy" and (not phrase.endswith(".") or phrase.count(".") != 1
                                  or set(phrase.upper().rstrip(".").split()) & MATERIALS.keys()):
                raise ValueError(f"invalid copy: {phrase!r}")
    return data


@cache
def approved_content():
    record = json.loads((CONTENT / "approved.json").read_bytes(), object_pairs_hook=_unique)
    files = {file: sha256((CONTENT / file).read_bytes()).hexdigest()
             for file in ("prompt-1.txt", "families-1.csv", "retail-1.json")}
    if record["sha256"] != files or record["version"] != "retail-1":
        raise ValueError("creative content differs from approved version")
    data = json.loads((CONTENT / "retail-1.json").read_bytes(), object_pairs_hook=_unique)
    if data["version"] != record["version"]:
        raise ValueError("creative version differs from approval")
    return validate_content(data)


def main():
    parser = argparse.ArgumentParser(
        description="Review creative text offline. Pass --prompt to prepare a draft with a model, "
                    "then --check draft.json to validate it. Review all wording across eras, "
                    "especially claims and anachronisms. Archive new wording under a new version "
                    "and pin its digests, source, model, prompt and approval in approved.json. "
                    "No candidate is promoted by this command.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--prompt", action="store_true")
    group.add_argument("--check", type=Path, metavar="DRAFT")
    args = parser.parse_args()
    if args.prompt:
        print((CONTENT / "prompt-1.txt").read_text(encoding="utf-8"))
        for family in families():
            print(family.code, family.title)
        return
    if args.check:
        raw = args.check.read_bytes()
        data = validate_content(json.loads(raw, object_pairs_hook=_unique))
        print("Candidate for review", sha256(raw).hexdigest())
    else:
        data = approved_content()
        print("Approved", data["version"])
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
