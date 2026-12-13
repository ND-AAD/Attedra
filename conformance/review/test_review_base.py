"""Independent checks of the common rules and the triple Session, §§4–10."""

import os
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction
from itertools import permutations, product

from attedra_ref import instants as time
from attedra_ref.errors import WriteError
from attedra_ref.values import literal_equal, parse_json_text, to_json_text


class ValueAndTimeReview(unittest.TestCase):
    def test_alternate_spellings_at_both_decimal_limits(self):
        """§5.1.2 is a bound on value, independent of the arithmetic context."""
        with localcontext() as ctx:
            ctx.prec = 6
            for sign, exponent in product(("", "-"), (-999, -1, 0, 1, 999)):
                for size in (1, 34, 35):
                    coefficient = "7" * size
                    for zeros in (0, 5):
                        text = f"{sign}{coefficient}{'0' * zeros}e{exponent - size + 1 - zeros}"
                        with self.subTest(number=text):
                            if size > 34:
                                with self.assertRaises(WriteError):
                                    parse_json_text(text)
                                continue
                            value = parse_json_text(text)
                            exact = Decimal(text)
                            self.assertEqual(exact, value)
                            self.assertEqual(exact, parse_json_text(to_json_text(value)))
            for exponent in (-1000, 1000):
                with self.assertRaises(WriteError):
                    parse_json_text(f"1e{exponent}")
                self.assertEqual(0, parse_json_text(f"0e{exponent}"))

    def test_typed_equality_classes_are_disjoint_at_depth(self):
        """§5.5.1. Avoid Python's True == 1 == 1.0 equivalence."""
        classes = [
            [True],
            [False],
            [None],
            ["0"],
            [0, Decimal("-0.00")],
            [1, Decimal("1.00")],
            [[1, 2]],
            [[2, 1]],
            [[1, 2, 2]],
            [{"a": True, "b": 2}, {"b": 2, "a": True}],
            [{"a": 1, "b": 2}],
        ]
        values = [(i, {"x": [v]}) for i, group in enumerate(classes) for v in group]
        for (i, left), (j, right) in product(values, repeat=2):
            with self.subTest(left=left, right=right):
                self.assertIs(literal_equal(left, right), i == j)

    def test_half_open_intervals_leap_day_offsets_and_pre_epoch_fractions(self):
        """§4.2.5. Endpoints below are independent rational seconds from the epoch."""
        cases = [
            ("1969-12-31T23:59:59.99Z", Fraction(-1, 100), 0),
            ("1970-01-01T14:00:00+14:00", 0, 1),
            ("1969-12-31T19:00-05:00", 0, 60),
            ("1970-01-01T00:00:00.5Z", Fraction(1, 2), Fraction(3, 5)),
            ("1970-01-01T00:00:01Z", 1, 2),
            ("1970-01-01T00:01Z", 60, 120),
            ("1970-01-01Z", 0, 86400),
            ("1970-01-02Z", 86400, 172800),
            ("1972-02-29Z", 789 * 86400, 790 * 86400),
        ]
        for (left, start, end), (right, lo, hi) in product(cases, repeat=2):
            with self.subTest(left=left, right=right):
                a, b = time.parse_instant(left), time.parse_instant(right)
                self.assertEqual((start, end), (a.start, a.end))
                self.assertIs(
                    time.before(a, b), True if end <= lo else False if start >= lo else None
                )
                self.assertIs(
                    time.after(a, b), True if start >= hi else False if end <= hi else None
                )
                self.assertIs(
                    time.at_or_before(a, b), True if end <= hi else False if start >= hi else None
                )
                self.assertIs(
                    time.at_or_after(a, b), True if start >= lo else False if end <= lo else None
                )

    def test_lateness_preserves_sub_attosecond_difference(self):
        earlier, later = [
            time.parse_instant("2026-12-12T23:59:59." + "0" * 30 + n + "Z") for n in ("1", "3")
        ]
        self.assertEqual("PT0." + "0" * 30 + "2S", time.late_by(later, earlier))


DSN = os.environ.get("ATTEDRA_DSN")


@unittest.skipUnless(DSN, "needs disposable PostgreSQL")
class BaseReview(unittest.TestCase):
    def setUp(self):
        import psycopg
        from attedra_ref.api import Session
        from attedra_ref.scratch import scratch_store

        self.dsn = self.enterContext(scratch_store(DSN))
        self.db = self.enterContext(psycopg.connect(self.dsn))
        self.store = Session(self.db)
        self.rebuilt = Session(self.db, derive_listing=True)
        for item in ("door", "sheet", "log", "fix", "scope"):
            self.store.create_item(item, "item")
        for i in range(1, 6):
            self.store.create_item(
                f"e{i}",
                "event",
                definition={"@context": {"role": "event", "at": f"2026-01-0{i}T08:00Z"}},
            )
        self.store.connect("scope", "door", "2025-12-31Z")

    def test_all_import_orders_sparse_updates_and_retroactive_correction(self):
        """I-5, I-13, I-14, I-16, I-17. No order-dependent expected answers."""
        values = {
            1: {"finish": "oak", "spec": {"x": True, "y": [1, 1]}},
            2: {"spec": {"x": False}},
            3: {"finish": ""},
        }
        for ix, order in enumerate(permutations(values)):
            name = f"door-{ix}"
            self.store.create_item(name, "door")
            for arrival, day in enumerate(order, 1):
                self.store.assert_(
                    name,
                    f"e{day}",
                    "sheet",
                    to_json_text(values[day]),
                    recorded_at=f"2026-02-0{arrival}Z",
                )
            for corrected in (False, True):
                if corrected:
                    self.store.assert_(
                        "fix",
                        "e5",
                        name,
                        to_json_text(
                            {
                                "@action": "correct",
                                "@outcome": "erroneous",
                                "@targets": [
                                    {
                                        "@ref": "assertion",
                                        "item": name,
                                        "context": "e2",
                                        "source": "sheet",
                                    }
                                ],
                            }
                        ),
                    )
                for at in (1, 2, 3, 5):
                    with self.subTest(order=order, corrected=corrected, at=at):
                        frame = {"cutoff": f"2026-01-0{at}Z"}
                        rows = self.store.read(
                            "source_position", {"subject": name, "source": "sheet", "frame": frame}
                        )["properties"]
                        for prop, origin in (
                            ("finish", 1 if at < 3 else 3),
                            ("spec", 1 if corrected or at < 2 else 2),
                        ):
                            pos = rows[prop]
                            self.assertEqual("asserted", pos["classification"])
                            self.assertEqual(f"{name}|e{origin}|sheet", pos["origin"])
                            self.assertEqual(
                                None if origin == 3 else values[origin][prop], pos["value"]
                            )
            self.assertEqual(
                values[2], self.store.read("exact", {"ref": f"{name}|e2|sheet"})["values"]
            )
        self.assertEqual([], self.store.read("transition_check", {"frame": {}})["differences"])

    def test_recorded_and_rebuilt_listings_after_each_support_change(self):
        """§§6, 7.6.14. Query both paths before, during and after fulfillment."""
        self.store.create_item(
            "expected",
            "expectation-context",
            definition={
                "@context": {"role": "expectation", "timing": {"type": "any"}, "fresh": True}
            },
        )
        self.store.assert_("door", "expected", "sheet", '{"seal":true}')
        target = {"@ref": "assertion", "item": "door", "context": "expected", "source": "sheet"}
        self.store.assert_("door", "e1", "sheet", '{"seal":true}')
        self.store.assert_(
            "log", "e2", "log", to_json_text({"@action": "establish", "@targets": [target]})
        )
        for issued in (False, True):
            if issued:
                self.store.assert_("door", "e4", "sheet", '{"seal":true}')
            for day in range(1, 6):
                frame = {"scope": "scope", "cutoff": f"2026-01-0{day}Z"}
                for read in ("what_remains", "open_work", "open_stories", "pending_review"):
                    with self.subTest(issued=issued, day=day, read=read):
                        actual = self.store.read(read, {"frame": frame})
                        if read == "what_remains":
                            expected = day >= 2 and not (issued and day >= 4)
                            self.assertEqual(int(expected), actual["counts"]["expectation"])
                            # Derivation has no stored act ID. Verify the physical
                            # act separately before comparing the logical period.
                            for entry in actual["open"]:
                                act = entry["began"]["act"]
                                record = self.store.read("exact", {"ref": act})
                                self.assertEqual("begin", record["values"]["@action"])
                                entry["began"]["act"] = None
                        self.assertEqual(self.rebuilt.read(read, {"frame": frame}), actual)
                self.assertEqual(
                    [], self.store.read("transition_check", {"frame": frame})["differences"]
                )

    def test_late_definition_citation_cancels_existing_plan(self):
        """§§2.4.5, 8.5. Exercise the 0.2.0 → review.1 deletion boundary."""
        self.store.assert_("door", "e1", "sheet", '{"finish":"oak"}')
        target = "door|e1|sheet"
        plan = self.store.plan_removal(target)["plan"]
        self.store.create_item(
            "schedule",
            "item",
            definition={
                "index": [
                    {
                        "nested": [
                            {
                                "@ref": "assertion",
                                "item": "door",
                                "context": "e1",
                                "source": "sheet",
                            }
                        ]
                    }
                ]
            },
        )
        with self.assertRaises(WriteError):
            self.store.confirm_removal(plan)
        self.assertEqual("found", self.store.read("exact", {"ref": target})["status"])

    def test_property_selector_cannot_plan_whole_assertion_deletion(self):
        self.store.assert_("door", "e1", "sheet", '{"finish":"oak","seal":true}')
        self.assertEqual("refused", self.store.plan_removal("door|e1|sheet#finish")["status"])

    def test_older_caller_snapshot_cannot_duplicate_milestone_ordinal(self):
        """§§4.3.2, 10.2.3. A table lock alone cannot refresh a fixed snapshot."""
        import psycopg
        from attedra_ref.api import Session

        definition = {
            "@context": {
                "role": "milestone",
                "ordinal": 4,
                "stage": "CD",
                "schedule": {"@ref": "item", "id": "scope"},
            }
        }
        try:
            with self.db.transaction():
                self.db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self.db.execute("SELECT count(*) FROM items").fetchone()
                with psycopg.connect(self.dsn) as concurrent:
                    Session(concurrent).create_item("first", "milestone", definition=definition)
                self.store.create_item("second", "milestone", definition=definition)
        except (WriteError, psycopg.errors.SerializationFailure):
            pass  # A writer may reject a stale snapshot or abort at commit.
        with psycopg.connect(self.dsn) as observer:
            self.assertEqual(
                [("first",)],
                observer.execute(
                    "SELECT id FROM items WHERE kind='milestone' ORDER BY id"
                ).fetchall(),
            )
