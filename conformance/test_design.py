"""Decision traces for the direct, ordered subset of Design Options §13."""
import unittest
from itertools import permutations

from attedra_ref.design import Design, Field, Quad, Selector
from attedra_ref.errors import WriteError


def q(item, day, source="sheet", line=None):
    return Quad(item, "d" + str(day), source, line)


def choice(name):
    return dict(mode="option", project="P", option=name)


def preview(*lines):
    return dict(mode="preview", project="P", members=lines)


DIRECTED = dict(mode="directed", project="P")
FINISH = Field("door", "sheet", "finish")
FAMILY = ("door", "finish", "sheet", "spec")


class Decisions(unittest.TestCase):
    def setUp(self):
        self.d = Design()

    def line(self, name, group=None, parents=(), project="P"):
        return self.d.declare(q(name, 0), 0, project, group or name, parents)

    def sub(self, name, source, selectors, at=5):
        return self.d.declare(q(name, at), at, "P", source=source, takes=selectors)

    def issue(self, at, line=None, value="oak", doc="sheet"):
        return self.d.state(q("door", at, doc, line), at, {"finish": value})

    def order(self, line, at, **kw):
        return self.d.direct(q("P", at, "minutes"), at, line, **kw)

    def values(self, at, frame, key=FINISH):
        return [p.value for p in self.d.read(at, **frame).get(key, ())]

    def test_O01_quad_replay_and_exact_value_types(self):
        self.line("A")
        self.line("B")
        for line in (None, "A", "B"):
            self.issue(1, line, True)
            self.issue(1, line, True)
            with self.assertRaisesRegex(WriteError, "occupied"):
                self.issue(1, line, 1)
        record = self.d.exact(q("door", 1, line="A"))
        record.data.clear()
        self.assertEqual([True], self.values(2, choice("A")))

    def test_O02_compatibility_and_ancestry(self):
        self.line("A", "door")
        self.line("B", "door")
        self.line("R")
        self.line("C", parents=["R"])
        self.line("Q", project="Q")
        for members in permutations("ARC"):
            self.assertEqual(set("ARC"), self.d.selection("P", members, 1))
        for members, code in [("AB", "same_set"), ("C", "missing_parent"), ("Q", "wrong_project")]:
            with self.assertRaisesRegex(WriteError, code):
                self.d.selection("P", members, 1)
        with self.assertRaisesRegex(WriteError, "unavailable_at_cutoff"):
            self.d.read(-1, **choice("A"))

    def test_O03_04_null_omission_withdrawal(self):
        self.line("A")
        self.issue(1)
        local = self.issue(2, "A", None)
        self.d.state(q("door", 3), 3, {"finish": "pine", "width": 90})
        self.assertEqual([None], self.values(3, choice("A")))
        self.assertEqual([90], self.values(3, choice("A"), Field("door", "sheet", "width")))
        self.d.withdraw(q("w", 4, line="A"), 4, Selector(local, "finish"))
        self.assertEqual("withdrawn", self.d.read(4, **choice("A"))[FINISH][0].state)
        self.assertEqual(["pine"], self.values(4, {}))
        with self.assertRaisesRegex(WriteError, "unreachable_target"):
            self.d.withdraw(q("bad", 4), 4, Selector(local, "finish"))

    def test_O05_equal_origins_and_disagreeing_branches(self):
        self.line("A")
        self.line("B")
        self.issue(1, "A")
        self.issue(2, "B")
        self.assertEqual(2, len(self.d.read(2, **preview("A", "B"))[FINISH][0].origins))
        self.issue(3, "B", "steel")
        self.assertCountEqual(["oak", "steel"], self.values(3, preview("B", "A")))

    def test_O07_33_consultant_and_owing_sheet(self):
        self.line("proposal")
        self.issue(1, None, "pine")
        self.issue(2, "proposal", "oak", "consultant")
        ref = self.order("proposal", 3, by={Field("door", "consultant", "finish"): "sheet"})
        self.assertEqual(["oak"], self.values(3, DIRECTED))
        self.assertEqual(["pine"], self.values(3, dict(mode="governing", project="P")))
        self.assertNotIn(Field("door", "consultant", "finish"), self.d.read(3, **DIRECTED))
        self.issue(4, None, "oak", "consultant")
        self.assertEqual("accepted", self.d.standing("proposal", 4))
        issued = self.issue(5)
        self.assertEqual({Selector(issued, "finish")}, self.d.adoption(ref, 5)["duties"][0][2])

    def test_O10_27_30_concurrent_directives_do_not_rank_authors(self):
        for name in ("oak", "steel", "other", "third"):
            self.line(name)
        self.issue(1, "oak")
        self.issue(1, "steel", "steel")
        self.issue(1, "third", "paint")
        first = self.order("oak", 2)
        self.order("steel", 3)
        self.assertEqual(1, len(self.d.requirement_conflicts(3, "P")))
        self.assertCountEqual(["oak", "steel"], self.values(3, choice("other")))
        self.assertEqual(["paint"], self.values(3, choice("third")))
        self.issue(4, None, "steel")
        self.assertFalse(self.d.requirement_conflicts(4, "P"))
        self.assertEqual(["oak"], self.values(4, DIRECTED))
        self.d.cancel(q("w", 5), 5, first)
        self.assertEqual(["steel"], self.values(5, DIRECTED))
        self.assertEqual("open", self.d.standing("oak", 5))

    def test_O13_38_inherit_clear_and_transfer(self):
        self.line("X")
        self.line("Y")
        self.issue(1)
        self.issue(1, None, "paint", "spec")
        self.assertEqual({("base", None)}, self.d.work(1, **choice("X"))["addresses"][FAMILY])
        self.issue(2, "X", "paint")
        self.assertIn(FAMILY, self.d.work(2, **choice("X"))["clearings"])
        self.order("X", 3)
        self.assertNotIn(FAMILY, self.d.work(3, **choice("Y"))["findings"])
        self.assertIn(FAMILY, self.d.work(3, **DIRECTED)["clearings"])
        self.issue(4, None, "paint")
        self.assertFalse(self.d.work(4, **DIRECTED)["clearings"])
        with self.assertRaisesRegex(WriteError, "untracked_selection"):
            self.d.work(4, "preview", "P")

    def test_O14_17_freeze_replay_and_drift_before_decision(self):
        self.line("P1")
        self.line("C", parents=["P1"])
        self.issue(1)
        self.issue(2, "C", "oak", "spec")
        self.d.state(q("door", 3, line="P1"), 3, {"swing": "L"})
        reviewed = self.d.difference("P1", 20)
        with self.assertRaisesRegex(WriteError, "incomplete_directive"):
            self.order("P1", 20, requires={})
        self.assertEqual("open", self.d.standing("P1", 20))
        ref = self.order("P1", 20, requires=reviewed)
        self.issue(12, "P1", "steel")
        self.assertIn(FINISH, self.d.drift(ref))
        self.assertIn(FAMILY, self.d.work(15, **choice("C"))["findings"])
        self.assertNotIn(FAMILY, self.d.work(25, **choice("C"))["findings"])
        self.assertEqual(ref, self.order("P1", 20, requires=reviewed))
        self.assertEqual(["steel"], self.values(25, preview("P1")))
        with self.assertRaisesRegex(WriteError, "line_closed"):
            self.issue(30, "P1")

    def test_O15_24_26_32_structure_and_capture(self):
        self.line("B")
        self.issue(1, "B")
        self.d.connection(q("link", 2, line="B"), 2, "floor", "door")
        self.assertEqual({"door"}, self.d.inventory("floor", 3, **choice("B")))
        ref = self.order("B", 4)
        self.assertEqual(2, len(self.d.outstanding(4, "P")))
        self.assertEqual({"door"}, self.d.inventory("floor", 4, **DIRECTED))
        self.issue(5)
        self.assertEqual("accepted", self.d.standing("B", 5))
        self.assertFalse(self.d.inventory("floor", 5))
        act = self.d.connection(q("base", 6, "different"), 6, "floor", "door")
        self.assertEqual("captured", self.d.standing("B", 6))
        self.assertIn({Selector(act)}, [x[2] for x in self.d.adoption(ref, 6)["duties"]])
        self.assertEqual({"door"}, self.d.inventory("floor", 6))

    def test_O21_39_40_nested_partial_includes_parent_only(self):
        self.line("P1")
        self.line("X", parents=["P1"])
        wall = self.d.state(q("wall", 1, line="P1"), 1, {"substrate": "wood"})
        door = self.d.state(q("door", 2, line="X"), 2, {"seal": True, "finish": "oak"})
        self.sub("U", "X", [Selector(door, "seal")])
        ref = self.order("U", 6)
        needs = self.d.exact(ref).data.needs
        self.assertEqual({Selector(wall, "substrate"), Selector(door, "seal")},
                         {o for n in needs for o in n.proposed.origins})
        self.assertEqual("open", self.d.standing("X", 6))
        self.assertEqual("accepted", self.d.standing("P1", 6))
        self.sub("V", "X", [Selector(door, "finish")], 7)
        self.d.retire(q("V", 8), 8)
        self.assertEqual("resolved", self.d.standing("X", 8))
        with self.assertRaisesRegex(WriteError, "line_closed"):
            self.issue(9, "X")
        self.d.cancel(q("undo", 10), 10, ref)
        self.assertEqual("open", self.d.standing("X", 10))

    def test_O23_36_whole_removal_shadows_new_base_property(self):
        self.line("X")
        self.line("Y")
        self.issue(1)
        self.issue(1, None, "oak", "spec")
        self.d.state(q("door", 2, line="X"), 2, None)
        self.d.state(q("door", 3), 3, {"rating": 45})
        self.assertNotIn(Field("door", "sheet", "rating"), self.d.read(3, **choice("X")))
        self.assertEqual({("option", "X")}, self.d.work(3, **choice("X"))["addresses"][FAMILY])
        ref = self.order("X", 4)
        self.assertEqual([Field("door", "sheet")], [n.field for n in self.d.exact(ref).data.needs])
        self.assertEqual({("directed", "P")}, self.d.work(4, **choice("Y"))["addresses"][FAMILY])
        self.issue(5, None, None)
        self.assertEqual("accepted", self.d.standing("X", 5))
        self.d.state(q("door", 6), 6, None)
        self.assertEqual("captured", self.d.standing("X", 6))
        self.assertEqual({("base", None)}, self.d.work(6, **choice("Y"))["addresses"][FAMILY])

    def test_O25_35_combination_is_automatic_only_in_preview(self):
        self.line("L")
        self.line("H")
        self.d.declare(q("K", 0), 0, "P", parents=["L", "H"], combination=True)
        self.issue(1, "K")
        self.assertFalse(self.values(2, preview("L")))
        self.assertEqual(["oak"], self.values(2, preview("H", "L")))
        with self.assertRaisesRegex(WriteError, "combination_not_selectable"):
            self.d.read(2, **preview("H", "L", "K"))
        self.order("L", 3)
        with self.assertRaisesRegex(WriteError, "parents_not_directed"):
            self.order("K", 4)
        self.order("H", 5)
        self.assertFalse(self.values(5, DIRECTED))
        self.order("K", 6)
        self.assertEqual(["oak"], self.values(6, DIRECTED))

    def test_O28_31_parent_completion_does_not_delay_sibling(self):
        for first in ("seal", "finish"):
            with self.subTest(first=first):
                self.d = Design()
                self.line("W", "wall")
                self.line("other", "wall")
                self.d.state(q("wall", 1, line="W"), 1, {"type": "solid"})
                refs = {}
                last = "finish" if first == "seal" else "seal"
                for t, line in enumerate(["seal", "finish"], 2):
                    self.line(line, parents=["W"])
                    self.d.state(q("door", 1, line=line), 1, {line: True})
                    refs[line] = self.order(line, t)
                self.assertEqual(3, len(self.d.outstanding(3, "P")))
                self.d.state(q("wall", 4), 4, {"type": "solid"})
                self.d.state(q("door", 5), 5, {first: True})
                self.assertEqual(["captured", "accepted", "accepted", "not_taken"],
                                 [self.d.standing(n, 5) for n in (first, last, "W", "other")])
                self.d.cancel(q("undo", 6), 6, refs[last])
                self.assertEqual(["captured", "open", "captured"],
                                 [self.d.standing(n, 6) for n in (first, last, "W")])

    def test_O34_no_difference_and_historical_fulfillment(self):
        for line in "ABC":
            self.line(line)
            self.issue(0, line)
        early = self.order("A", 1)
        self.issue(2)
        self.order("C", 3)
        self.assertEqual("captured", self.d.standing("C", 3))
        self.issue(4, None, "pine")
        late = self.order("B", 5)
        self.assertEqual("accepted", self.d.standing("B", 5))
        self.assertEqual(["oak"], self.values(5, DIRECTED))
        self.issue(6)
        for ref, day in [(early, 2), (late, 6)]:
            self.assertEqual({Selector(q("door", day), "finish")}, self.d.adoption(ref, 6)["duties"][0][2])

    def test_O34_release_preserves_issued_evidence(self):
        self.line("X")
        self.d.state(q("door", 1, line="X"), 1, {"finish": "oak", "seal": True})
        directive = self.order("X", 2)
        self.d.state(q("door", 3), 3, {"seal": True})
        self.d.release(q("release", 4), 4, next(iter(self.d.outstanding(3, "P"))))
        result = self.d.adoption(directive, 4)
        self.assertEqual("released", result["standing"])
        self.assertEqual("released", self.d.standing("X", 4))
        self.assertCountEqual(["released", "captured"], [x[1] for x in result["duties"]])
        self.assertFalse(self.values(4, DIRECTED))

    def test_O39_40_retired_selection_frozen(self):
        self.line("A")
        door = self.d.state(q("door", 1, line="A"), 1, {"seal": True, "finish": "oak"})
        self.sub("U", "A", [Selector(door, "seal")])
        self.d.retire(q("U", 6), 6)
        for changed in [[], [Selector(door, "seal"), Selector(door, "finish")]]:
            with self.assertRaisesRegex(WriteError, "line_closed"):
                self.d.consider(q("U", 7), 7, changed)
        self.assertEqual("open", self.d.standing("A", 7))

    def test_O40_matching_lower_work_only(self):
        self.line("X")
        self.issue(1)
        self.issue(1, None, "paint", "spec")
        door = self.d.state(q("door", 2, line="X"), 2, {"finish": "steel", "swing": "left"})
        self.sub("U", "X", [Selector(door, "swing")])
        self.assertEqual({("base", None)}, self.d.work(5, **choice("U"))["addresses"][FAMILY])
        self.assertEqual({("option", "X")}, self.d.work(5, **choice("X"))["addresses"][FAMILY])
        self.d.consider(q("U", 6), 6, [Selector(door, "finish")])
        self.assertEqual({("option", "X")}, self.d.work(6, **choice("U"))["addresses"][FAMILY])

    def test_O41_never_issued_parent_removal_is_one_duty(self):
        self.line("P1")
        self.line("child", parents=["P1"])
        self.issue(1, "P1")
        self.d.state(q("door", 2, line="child"), 2, None)
        self.assertEqual({Field("door", "sheet")}, set(self.d.difference("child", 3)))
        self.order("child", 3)
        self.assertEqual("accepted", self.d.standing("child", 4))

    def test_project_scoped_support(self):
        for line, proj in [("A", "P"), ("B", "Q")]:
            self.line(line, project=proj)
            self.issue(1, line)
            self.d.direct(q(proj, 2), 2, line)
        self.d.cancel(q("cancel", 3), 3, q("P", 2))
        self.assertFalse(self.values(3, DIRECTED))
        self.assertEqual(["oak"], self.values(3, dict(mode="directed", project="Q")))

    def test_partial_withdrawal_must_take_local_carrier_and_exclude_rival(self):
        for n in "XY":
            self.line(n, "g")
        local = Selector(self.issue(1, "X"), "finish")
        withdraw = Selector(self.d.withdraw(q("withdraw", 2, line="X"), 2, local))
        with self.assertRaisesRegex(WriteError, "incomplete_selection"):
            self.sub("U", "X", [withdraw])
        self.sub("U", "X", [local, withdraw])
        self.sub("V", "Y", [Selector(self.issue(3, "Y"), "finish")])
        with self.assertRaisesRegex(WriteError, "same_set"):
            self.d.read(6, **preview("V", "U"))


    def test_O46_partial_withdrawal_without_base_creates_no_duty(self):
        self.line("X")
        carrier = Selector(self.issue(1, "X"), "finish")
        act = Selector(self.d.withdraw(q("withdraw", 2, line="X"), 2, carrier))
        self.sub("U", "X", [carrier, act])
        position, = self.d.read(5, **preview("U"))[FINISH]
        self.assertEqual(("withdrawn", {act}), (position.state, position.origins))
        self.assertEqual({}, self.d.difference("U", 6))
        self.order("U", 6)
        self.assertEqual("captured", self.d.standing("U", 6))
        self.assertFalse(self.d.outstanding(6, "P"))

    def test_O46_partial_withdrawal_needs_the_issued_carrier(self):
        self.line("X")
        base = Selector(self.issue(1, value="pine"), "finish")
        carrier = Selector(self.issue(2, "X"), "finish")
        act = Selector(self.d.withdraw(q("withdraw", 3, line="X"), 3, carrier))
        self.sub("U", "X", [carrier, act])
        ref = self.order("U", 6)
        need, = self.d.exact(ref).data.needs
        self.assertEqual(("withdrawn", {act}), (need.proposed.state, need.proposed.origins))
        self.issue(7)
        self.assertEqual("accepted", self.d.standing("U", 7))
        current = Selector(q("door", 7), "finish")
        self.d.withdraw(q("old", 8), 8, base)
        self.assertEqual("accepted", self.d.standing("U", 8))
        self.d.withdraw(q("current", 9), 9, current)
        self.assertEqual("captured", self.d.standing("U", 9))

    def test_O54_masked_ancestor_withdrawal_cannot_erase_local_statement(self):
        self.line("X")
        self.issue(1, "X", "pine")
        base = Selector(self.issue(2), "finish")
        self.d.withdraw(q("w", 3, line="X"), 3, base)
        self.assertEqual(["pine"], self.values(3, preview("X")))
        self.assertEqual(["oak"], self.values(3, {}))

    def test_O23_directed_removal_only_empties_previously_described_fields(self):
        self.line("X")
        self.issue(1)
        self.d.state(q("door", 2, line="X"), 2, None)
        self.order("X", 3)
        self.d.state(q("door", 4), 4, {"rating": 45})
        rating = Field("door", "sheet", "rating")
        self.assertEqual([None], self.values(4, DIRECTED))
        self.assertNotIn(rating, self.d.read(4, **DIRECTED))
        self.assertEqual([45], self.values(4, {}, rating))

    def test_O14_backfill_cannot_replace_accepted_origin(self):
        self.line("X")
        original = self.issue(1, "X")
        decision = self.order("X", 4)
        self.issue(3, "X", "pine")
        self.assertEqual(["pine"], self.values(5, preview("X")))
        self.assertEqual(["oak"], self.values(5, choice("X")))
        self.assertEqual({Selector(original, "finish")},
                         self.d.read(5, **choice("X"))[FINISH][0].origins)
        self.assertIn(FINISH, self.d.drift(decision))

    def test_O46_duplicate_selectors_and_unbound_owner_fail_before_admission(self):
        self.line("X")
        carrier = Selector(self.issue(1, "X"), "finish")
        with self.assertRaisesRegex(WriteError, "duplicate_selector"):
            self.sub("U", "X", [carrier, carrier])
        self.sub("U", "X", [carrier])
        with self.assertRaisesRegex(WriteError, "duplicate_selector"):
            self.d.consider(q("U", 6), 6, [carrier, carrier])
        with self.assertRaisesRegex(WriteError, "invalid_binding"):
            self.order("U", 7, by={Field("door", "sheet", "width"): "spec"})
        self.assertFalse(self.d.outstanding(7, "P"))

    def test_O01_direct_statements_require_exact_portable_numbers(self):
        for number in (0.1, 10 ** 1000):
            with self.assertRaises(WriteError) as rejected:
                self.issue(1, value={"values": [number]})
            self.assertEqual("number_out_of_range", rejected.exception.code)
        self.assertFalse(self.d.read(1))

    def test_O14_corrected_bound_proposal_reports_drift_without_revalidating_admission(self):
        self.line("X")
        origin = self.issue(1, "X", "oak", "consultant")
        proposal = Field("door", "consultant", "finish")
        decision = self.order("X", 2, by={proposal: "sheet"})
        self.d.correct(q("correction", 3), 3, origin, erroneous=True)
        prior, current = self.d.drift(decision)[FINISH]
        self.assertEqual("oak", prior.value)
        self.assertIsNone(current)
        self.assertEqual(["oak"], self.values(3, DIRECTED))
        with self.assertRaisesRegex(WriteError, "invalid_binding"):
            self.order("X", 4, by={proposal: "sheet"})

    def test_O17_registration_checks_the_address_before_returning_a_canonical_match(self):
        self.line("A")
        self.line("B")
        first = self.d.register(q("first", 1), 1, "P", ["A"])
        second = self.d.register(q("second", 2), 2, "P", ["B"])
        for members in (["A"], []):
            with self.assertRaisesRegex(WriteError, "occupied"):
                self.d.register(q("second", 3), 3, "P", members)
        self.assertEqual({"B"}, self.d.selection("P", second, 4))
        self.assertEqual(first, self.d.register(q("alias", 4), 4, "P", ["A", "A"]))

    def test_O17_combination_and_registration_have_distinct_addresses(self):
        self.line("A")
        self.line("B")
        self.d.declare(q("K", 1), 1, "P", parents=["A", "B"], combination=True)
        with self.assertRaisesRegex(WriteError, "occupied"):
            self.d.register(q("K", 2), 2, "P", ["A", "B"])
        self.d.register(q("AB", 3), 3, "P", ["A", "B"])
        with self.assertRaisesRegex(WriteError, "occupied"):
            self.d.declare(q("AB", 4), 4, "P", parents=["A", "B"], combination=True)

    def test_O07_08_stale_simulation_never_changes_work(self):
        self.line("X")
        base = self.issue(1)
        proposal = self.issue(2, "X", "pine", "consultant")
        self.issue(2, None, "pine", "spec")
        before = self.d.work(2, **choice("X"))
        self.assertTrue(before["findings"])
        args = (preview("X"), Selector(base, "finish"), Selector(proposal, "finish"))
        self.assertEqual({}, self.d.simulate(2, *args)["findings"])
        self.assertEqual(before, self.d.work(2, **choice("X")))
        self.issue(3)
        with self.assertRaisesRegex(WriteError, "stale_assumption"):
            self.d.simulate(3, *args)

    def test_O09_request_and_projection_are_independent(self):
        self.line("X")
        self.line("Y")
        local = self.issue(1, "X")
        req = self.d.request(q("door", 2), 2, "finish")
        self.assertEqual(2, self.d.answer(req, 2, **preview("X"))["at"])
        self.assertIn(req, self.d.work(2, "base", "P")["requests"])
        self.assertNotIn(req, self.d.work(2, **choice("X"))["requests"])
        self.order("X", 3)
        self.assertEqual({Selector(local, "finish")}, self.d.answer(req, 4, **choice("X"))["evidence"])
        for frame in (DIRECTED, choice("Y")):
            self.assertIn(req, self.d.work(4, **frame)["requests"])
            self.assertEqual(["oak"], self.values(4, frame))
        self.issue(5)
        self.assertEqual(5, self.d.answer(req, 6, **DIRECTED)["at"])
        self.assertFalse(self.d.work(6, **DIRECTED)["requests"])

    def test_O09_closed_local_request_suppresses_inherited_work(self):
        self.line("X")
        req = self.d.request(q("door", 1), 1, "finish", fresh=True)
        self.assertIn(req, self.d.work(1, **choice("X"))["requests"])
        self.issue(2, "X")
        self.issue(3, "X", None)
        self.assertEqual(2, self.d.answer(req, 4, **choice("X"))["at"])
        self.assertNotIn(req, self.d.work(4, **choice("X"))["requests"])
        self.assertIn(req, self.d.work(4, "base", "P")["requests"])

    def test_O23_restoration_is_ordered_even_if_original_and_final_match(self):
        self.line("X")
        self.issue(1)
        self.d.state(q("door", 2, line="X"), 2, None)
        self.issue(3, "X")
        self.order("X", 4)
        self.assertEqual(2, len(self.d.outstanding(4, "P")))
        self.assertFalse(self.d.requirement_conflicts(4, "P"))
        self.assertEqual(["oak"], self.values(4, DIRECTED))
        self.issue(5)
        self.d.state(q("door", 6), 6, None)
        self.assertEqual([None], self.values(6, {}))
        self.assertEqual("accepted", self.d.standing("X", 6))
        self.issue(7)
        self.assertEqual("captured", self.d.standing("X", 7))
        self.line("Y")
        self.d.state(q("door", 8, line="Y"), 8, None)
        self.assertEqual({Field("door", "sheet")}, set(self.d.difference("Y", 9)))

    def test_O52_restoration_preserves_competing_removal_and_its_origin(self):
        self.issue(1, value="paint")
        for name in ("A", "B"):
            self.line(name)
            self.d.state(q("door", 2, line=name), 2, None)
        finish = self.issue(3, "A")
        restore = self.order("A", 4)
        self.assertEqual(["oak"], self.values(4, DIRECTED))
        remove = self.order("B", 5)
        self.assertEqual(1, len(self.d.requirement_conflicts(5, "P")))
        positions = self.d.read(5, **DIRECTED)[FINISH]
        self.assertEqual({
            "oak": {Selector(finish, "finish"), Selector(restore)},
            None: {Selector(q("door", 2, line="B")), Selector(remove)},
        }, {p.value: p.origins for p in positions})

    def test_O32_superseded_carrier_cannot_fulfill_withdrawal(self):
        self.line("X")
        old = self.issue(1)
        self.d.withdraw(q("w", 2, line="X"), 2, Selector(old, "finish"))
        self.order("X", 3)
        current = self.issue(4, None, "pine")
        self.d.withdraw(q("w", 5), 5, Selector(old, "finish"))
        self.assertEqual(["pine"], self.values(5, {}))
        self.assertEqual("accepted", self.d.standing("X", 5))
        self.d.withdraw(q("w", 6), 6, Selector(current, "finish"))
        self.assertEqual("captured", self.d.standing("X", 6))

    def test_O10_unfulfilled_expectations_across_issuers(self):
        self.line("X")
        self.line("Y")
        self.issue(1, "X")
        self.issue(1, "Y", "pine", "spec")
        ref = self.order("X", 2)
        self.order("Y", 3)
        self.assertEqual(1, len(self.d.requirement_conflicts(3, "P")))
        self.d.cancel(q("w", 4), 4, ref)
        self.issue(5)
        self.assertEqual("withdrawn", self.d.adoption(ref, 5)["duties"][0][1])

    def test_O35_independent_combination_not_directed_by_child(self):
        self.line("A")
        self.line("B")
        self.line("child", parents=["A", "B"])
        self.d.declare(q("K", 0), 0, "P", parents=["A", "B"], combination=True)
        self.issue(1, "K")
        self.assertEqual(["oak"], self.values(2, preview("A", "B", "child")))
        self.assertEqual({}, self.d.difference("child", 2))
        self.order("child", 3)
        self.assertEqual([], self.values(3, DIRECTED))

    def test_O37_removal_versus_null_or_value(self):
        self.issue(1)
        for name in ("empty", "required", "remove"):
            self.line(name)
        self.issue(2, "empty", None)
        self.issue(2, "required", "steel")
        self.d.state(q("door", 2, line="remove"), 2, None)
        self.order("empty", 3)
        self.order("remove", 4)
        self.assertFalse(self.d.requirement_conflicts(4, "P"))
        self.order("required", 5)
        self.assertEqual(2, len(self.d.requirement_conflicts(5, "P")))
        self.d.state(q("door", 6), 6, None)
        self.assertEqual(["captured", "accepted", "captured"],
                         [self.d.standing(name, 6) for name in ("empty", "required", "remove")])


    def test_O37_removal_leaves_another_documents_work_visible(self):
        for name in ("S", "X", "Y"):
            self.line(name)
        self.issue(1)
        self.d.state(q("door", 2, "engineer", "S"), 2, {"edge": "edge-1"})
        self.order("S", 3)
        self.d.state(q("door", 4, line="X"), 4, None)
        self.assertEqual([{("option", "X")}], list(self.d.work(4, **choice("X"))["against_removal"].values()))
        self.assertFalse(self.d.work(4, **choice("Y"))["against_removal"])
        self.order("X", 5)
        self.assertFalse(self.d.requirement_conflicts(5, "P"))
        self.assertEqual([{("directed", "P")}], list(self.d.work(5, **choice("Y"))["against_removal"].values()))
        self.d.cancel(q("cancel", 6), 6, q("P", 3, "minutes"))
        self.assertFalse(self.d.work(6, **choice("Y"))["against_removal"])

    def test_O25_shared_wall_and_unstated_comparison(self):
        self.line("wall")
        for name in ("left", "right"):
            self.line(name, "location", parents=["wall"])
            self.issue(2, name, name)
        self.d.state(q("wall", 1, line="wall"), 1, {"substrate": "wood"})
        diff = self.d.compare_designs(3, choice("left"), choice("right"))
        self.assertEqual({FINISH}, set(diff))
        self.assertEqual("changed", diff[FINISH][0])
        self.assertEqual("not_stated", self.d.compare_designs(3, choice("left"), {})[FINISH][0])


if __name__ == "__main__":
    unittest.main()
