import json
import sqlite3
import unittest
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unicodedata import normalize
from unittest.mock import Mock

from tools.generate_warehouse import generate
from tools.load_warehouse import Bundle, _load
from tools.reference_bundle import RowSpool
from tools.reference_population import Draws, local_instant
from tools.simulation.config import resolve
from tools.simulation.customer_checks import check
from tools.simulation.diagnostics import _repeat, summarize
from tools.simulation.market import ROOT
from tools.simulation.people import ALDER, REGIONAL, _cohorts, _enrollment_name, build_people
from tools.simulation.places import NORTHEAST, PLACES, store_address, store_name
from tools.warehouse_contract import load_catalog


STORES = [(17, date(2009, 1, 1), "alder_pos"), (24, date(2018, 1, 1), "regional_pos"),
          (1000, date(2002, 1, 1), "alder_pos"), (3000, date(2018, 1, 1), "regional_pos")]


class SimPeopleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(ROOT / "analyst/catalog.json")
        cls.reserved = json.loads((ROOT.parent / "v1/maintainer/fixtures/discovery/common-rows.json").read_text())

    def directory(self, seed=2002, stores=STORES, *, standard=False):
        database = sqlite3.connect(":memory:")
        self.addCleanup(database.close)
        spool = RowSpool(database, self.catalog)
        for name, rows in self.reserved.items():
            if name.startswith("customer"):
                for row in rows:
                    spool.add_row(name, row)
        people = build_people(spool, Draws(seed), 240, self.reserved, stores, standard=standard)
        return spool, people

    def test_coverage_households_and_names(self):
        spool, people = self.directory()
        people.finish()
        profiles = list(spool.records("customer_profile"))
        self.assertEqual(len(profiles), 240)
        self.assertEqual(len(list(spool.records("customer_account_mapping"))), 240)
        self.assertEqual(store_name(17), "Linden Street")
        self.assertEqual(store_address(101).place.postal_code, "07114")
        self.assertTrue(all(row["region_code"] in NORTHEAST for row in spool.records("location_address")))
        self.assertEqual(len({row.state for row in PLACES.values()}), 51)
        self.assertEqual(len(set(PLACES)), 239)
        self.assertEqual(len({row["customer_id"] for row in spool.records("customer_name")}), 240)
        self.assertGreater(len({row["family_name"] for row in spool.records("customer_name")}), 100)
        self.assertGreater(len(list(spool.records("customer_name"))), 240)
        self.assertTrue(all(r["contact_value"].endswith(".example") for r in spool.records("customer_contact")))
        details = {r["address_id"]: r for r in spool.records("customer_address_detail")}
        initial = {}
        for row in spool.records("customer_address"):
            detail = details[row["address_id"]]
            self.assertEqual((row["city"], row["region_code"], detail["postal_code"]), PLACES[detail["postal_code"]])
            initial.setdefault(row["customer_id"], (detail["postal_code"], detail["street_line"], detail["unit"]))
        self.assertEqual(len(initial), 240)
        self.assertGreater(len(details), 240)
        shared = Counter(r["household_id"] for r in spool.records("customer_household"))
        self.assertGreater(sum(n > 1 for n in shared.values()), 0)
        self.assertLess(len(set(initial.values())), len(initial))
        collision = [(r["source_id"], r["customer_id"]) for r in spool.records("customer_account_mapping")
                     if r["customer_no"] == "4817"]
        self.assertEqual(collision, [(ALDER, 1041), (REGIONAL, 8901)])

    def test_standard_name_cohorts_use_eligible_years_and_keep_memberships(self):
        cohorts, spellings = _cohorts()
        self.assertEqual(sorted(cohorts), list(range(1940, 2005, 5)))
        for (names, counts), (other, _) in cohorts.values():
            self.assertEqual(len(set(names)), 385)
            self.assertEqual(names[-1], "")
            self.assertTrue(all(a < b for a, b in zip(counts, counts[1:])))
            self.assertTrue(set(other).isdisjoint(names))
        for base, variant in spellings.items():
            self.assertNotEqual(variant, base)
            self.assertEqual(normalize("NFD", variant).encode("ascii", "ignore").decode(), base)
        draws = Mock()
        draws.index.return_value = 0
        self.assertEqual(_enrollment_name(draws, (1,), date(2009, 1, 1)), "Michael")
        self.assertEqual(_enrollment_name(draws, (1,), date(2025, 1, 1)), "Jacob")
        for preset in ("standard", "pilot", "smoke"):
            files = [p for p in resolve("small", preset)["inputs"] if "people/standard/" in p]
            self.assertEqual(len(files), 2 if preset == "standard" else 0)

        development, original = self.directory()
        standard, enriched = self.directory(standard=True)
        self.assertEqual(original.members, enriched.members)
        for table in ("customer_account_mapping", "customer_household", "customer_address_detail"):
            self.assertEqual(list(development.records(table)), list(standard.records(table)))
        self.assertTrue(any(not row["given_name"].isascii() for row in standard.records("customer_name")))
        self.assertTrue(all(row["contact_value"].isascii() for row in standard.records("customer_contact")))

    def test_location_account_selection_and_repeatability(self):
        spool, people = self.directory()
        rerun, same = self.directory(stores=list(reversed(STORES)))
        self.assertEqual(list(spool.records("customer_name")), list(rerun.records("customer_name")))
        self.assertEqual(people.account("alder_pos", date(2008, 12, 31), (17,), 17), (None, None))
        day = date(2023, 8, 12)
        visits_on = [day + timedelta(days=k // 5) for k in range(250)]
        selection = [people.account("regional_pos", d, (24, k), 24) for k, d in enumerate(visits_on)]
        self.assertEqual(selection, [same.account("regional_pos", d, (24, k), 24) for k, d in enumerate(visits_on)])
        visits_by_date = Counter((d, a) for d, a in zip(visits_on, selection) if a[0])
        self.assertEqual(max(visits_by_date.values()), 1)
        self.assertIn((None, None), selection)
        visits = [(d, people.members[a]) for d, a in zip(visits_on, selection) if a[0]]
        self.assertGreater(len(visits), 50)
        self.assertGreater(sum(m.address(d).place == store_address(24).place for d, m in visits), len(visits) / 2)
        self.assertTrue(all(m.opened <= d for d, m in visits))
        self.assertLess(len(set(selection)), len(visits))

    def test_checkout_stages_and_address_history(self):
        spool, people = self.directory()
        people.checkout("early", local_instant(date(2011, 1, 1), 0), None, None, None)
        people.checkout("collect", local_instant(date(2021, 5, 2), 9), None, None, 17)
        people.checkout("guest", local_instant(date(2025, 1, 1), 8), None, None, None)
        self.assertIn(next(spool.records("web_checkout_contact", ("CO-early",)))["contact_region"], NORTHEAST)
        self.assertEqual([r["web_order_id"] for r in spool.records("web_delivery_address")], ["guest"])
        with self.assertRaises(ValueError):
            people.checkout("invalid", local_instant(date(2019, 1, 1), 9), None, None, 17)
        account, member = next((a, m) for a, m in people.members.items()
                               if m.moved and m.moved.year >= 2014 and a[0] == ALDER)
        for day, expected in ((member.moved - timedelta(days=1), member.home),
                              (member.moved, member.new_home)):
            order = next(f"{day}-{i}" for i in range(100)
                         if people.draws.index("checkout", (f"{day}-{i}",), "gift", 100) >= 11)
            transit = people.checkout(order, local_instant(day, 10), *account, None)
            snapshot = next(spool.records("web_delivery_address", (order,)))
            self.assertEqual(tuple(snapshot.values())[1:], expected.fields())
            self.assertEqual(transit, expected.place.transit_days)
        self.assertNotEqual(member.home, member.new_home)

    def test_tier_and_statement_at_daily_boundary(self):
        spool, people = self.directory()
        member = next(a for a, m in people.members.items() if a[0] == ALDER and m.opened.year <= 2020)
        for i, day in enumerate((date(2024, 3, 10), date(2024, 3, 10), date(2024, 3, 11))):
            key = ("alder_pos", 17, "03", str(day), str(i))
            people.award(key, local_instant(day, 14 + i), member, 25099)
        people.finish()
        first, second = list(spool.records("customer_tier_history", member))
        self.assertEqual(first["valid_to"], second["valid_from"])
        self.assertEqual(second["valid_from"], "2024-03-11T04:00:00.000000Z")
        self.assertEqual([r["observed_tier"] for r in spool.records("loyalty_tier_assessment")],
                         ["Silver", "Silver", "Gold"])
        self.assertEqual([r["earned_points"] for r in spool.records("loyalty_points_statement")], [500, 250])
        self.assertEqual(len(list(spool.records("customer_tier_history", (ALDER, "4817")))), 2)

    def test_pilot_checkout_and_customer_audit(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / "pilot"
            generate(source, "small", catalog_version="2.0.0", preset="pilot")
            _load(db, Bundle(source), None, lambda _: None)
        customers = check(db, False)
        report = summarize(db, False)
        visits = report["repeat_purchase_90_days"]
        self.assertEqual(visits["identified_customers"], visits["incomplete_follow_up"])
        self.assertIsNone(visits["repeat_pct"])
        self.assertGreater(visits["guest_purchases"], 0)
        self.assertGreater(report["receipts_per_open_store_day"]["without_receipts"], 0)
        self.assertEqual(sum(report["web_order_hour_eastern"].values()), customers["web_orders"])
        line = db.execute("""
            SELECT x.sku, x.selected_qty, p.option_code, c.opened_at < o.placed_at
            FROM web_checkout c JOIN web_checkout_line x USING (checkout_id, web_order_id)
            JOIN web_checkout_delivery_option p USING (checkout_id)
            JOIN web_order o USING (web_order_id) WHERE o.web_order_id = 'WB-20230525-00000'
        """).fetchall()
        self.assertEqual(line, [("AH-00001", 2, "collect", 1)])
        db.execute("SAVEPOINT corrupt")
        db.execute("UPDATE web_checkout_line SET selected_qty = 1 WHERE web_order_id = 'WB-20230525-00000'")
        with self.assertRaisesRegex(ValueError, "selected items"):
            check(db, False)
        db.execute("ROLLBACK TO corrupt")
        db.execute("UPDATE location_address SET postal_code = '00000' WHERE location_id = 1000")
        with self.assertRaisesRegex(ValueError, "unknown site locality"):
            check(db, False)

    def test_repeat_uses_distinct_days_and_includes_day_ninety(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.create_function("retail_day", 1, lambda stamp: stamp[:10])
        db.executescript("""
            CREATE TABLE store_calendar(trading_date);
            INSERT INTO store_calendar VALUES ('2023-01-01'), ('2023-04-02');
            CREATE TABLE customer_account_mapping(source_id, customer_no, customer_id, valid_from, valid_to);
            INSERT INTO customer_account_mapping VALUES
                ('north', '7', 1, '2022-01-01', NULL), ('east', '7', 2, '2022-01-01', NULL),
                ('north', '8', 3, '2022-01-01', NULL);
            CREATE TABLE store_sale_receipt(customer_source_id, customer_no, sold_at, trading_date);
            INSERT INTO store_sale_receipt VALUES
                ('north', '7', '2023-01-01', '2023-01-01'),
                ('east', '7', '2023-01-01', '2023-01-01'),
                ('east', '7', '2023-01-01', '2023-01-01'),
                ('east', '7', '2023-04-02', '2023-04-02'),
                ('north', '8', '2023-03-10', '2023-03-10'),
                (NULL, NULL, '2023-03-10', '2023-03-10');
            CREATE TABLE web_order(web_order_id, customer_source_id, customer_no, placed_at);
            INSERT INTO web_order VALUES (1, 'north', '7', '2023-03-30'), (2, 'east', '7', '2023-03-30');
            CREATE TABLE web_payment_charge(web_order_id, charged_at);
            INSERT INTO web_payment_charge VALUES (1, '2023-04-01'), (1, '2023-04-02');
        """)
        self.assertEqual(_repeat(db, False), {
            "guest_purchases": 1, "identified_customers": 3, "eligible_customers": 2,
            "incomplete_follow_up": 1, "repeat_customers": 1, "repeat_pct": 50.0,
        })
