"""Event-time option histories. Every trace also runs through the native session."""

import unittest

from attedra_ref.design import Design, Field, Quad, Selector
from attedra_ref.errors import WriteError


def q(item, day, doc="sheet", line=None):
    return Quad(item, "d" + str(day), doc, line)


def option(line):
    return dict(mode="option", project="P", option=line)


def preview(*names):
    return dict(mode="preview", project="P", members=names)


FAMILY = ("door", "finish", "sheet", "spec")
FINISH = Field("door", "sheet", "finish")
DIRECTED = dict(mode="directed", project="P")
BASE = dict(mode="base", project="P")
CLEAN = {"differences": [], "unverified": []}


class OptionHistories(unittest.TestCase):
    def setUp(self):
        self.d = Design()

    def line(self, name, group=None, parents=(), at=0):
        return self.d.declare(q(name, at, "minutes"), at, "P", group or name, parents)

    def issue(self, day, line=None, value="oak", doc="sheet", **other):
        return self.d.state(q("door", day, doc, line), day, dict(finish=value, **other))

    def direct(self, day, line, **kwargs):
        return self.d.direct(q("P", day, "minutes"), day, line, **kwargs)

    def value(self, day, frame=BASE, field=FINISH):
        pos, = self.d.read(day, **frame)[field]
        return pos.value

    def periods(self, kind, **kwargs):
        return [p for p in self.d.history("P", **kwargs) if p["kind"] == kind]

    def review(self, day, line=None):
        frame = option(line) if line else BASE
        address = self.d.work_address(**frame)
        return self.d.review(q("review", day, "chair", address), day, family=FAMILY, **frame)

    def test_O04_corrections_reconstruct_then_reveal_base_and_preserve_raw(self):
        self.line("A")
        self.issue(1)
        first = self.issue(2, "A", "pine")
        second = self.issue(3, "A", "steel")
        self.d.correct(q("c1", 5), 5, second, erroneous=True)
        self.assertEqual("pine", self.value(3, option("A")))
        self.d.correct(q("c2", 6), 6, first, erroneous=True)
        self.assertEqual("oak", self.value(3, option("A")))
        self.assertEqual("steel", self.d.exact(second).data["finish"])
        self.assertEqual("pine", self.d.exact(first).data["finish"])
        self.assertEqual(CLEAN, self.d.transition_check("P"))

    def test_O04_relocation_preserves_old_selectors_and_exact_corrections(self):
        for name in "AB":
            self.line(name)
        old = self.issue(2, "A", "pine")
        new = self.issue(2, "B", "pine")
        change = self.d.correct(q("relocate", 4), 4, old, relocated=new)
        self.assertNotIn(FINISH, self.d.read(2, **option("A")))
        self.assertEqual("pine", self.value(2, option("B")))
        self.assertEqual(new, self.d.exact(change).data["relocated"])
        late = self.d.correct(q("correct", 8), 8, new, values={"finish": True})
        self.d.correct(q("correct", 7), 7, new, values={"finish": False})
        self.assertIs(True, self.value(2, option("B")))
        with self.assertRaisesRegex(WriteError, "occupied"):
            self.d.correct(late, 8, new, values={"finish": 1})

    def test_O06_correlated_tied_issues_and_bounded_search(self):
        self.line("A")
        for i, link in enumerate(("left", "right")):
            self.d.state(q("door", i, line="A"), 5, {"link": link, "seal": link})
        result = self.d.outcomes(5, **option("A"))
        self.assertEqual(2, len(result["candidates"]))
        combinations = set()
        for outcome in result["candidates"]:
            self.assertFalse(outcome["findings"])
            combinations.add(tuple(outcome["positions"][Field("door", "sheet", prop)][0].value
                                   for prop in ("link", "seal")))
        self.assertEqual({("left", "left"), ("right", "right")}, combinations)
        limited = self.d.outcomes(5, limit=1, **option("A"))
        self.assertEqual("order_limit", limited["limitation"])
        self.assertEqual(2, len(limited["records"]))
        self.assertNotIn("candidates", limited)

    def test_O06_after_controls_the_entire_issue_and_origin_order(self):
        self.line("A")
        first = self.d.state(q("door", 1, line="A"), 2, {"finish": "oak", "seal": True})
        last = self.d.state(q("door", 2, line="A"), 2, {"finish": "pine", "seal": False}, after=first)
        self.assertEqual("pine", self.value(2, option("A")))
        self.assertIs(False, self.value(2, option("A"), Field("door", "sheet", "seal")))
        with self.assertRaisesRegex(WriteError, "unordered_origin"):
            self.direct(2, "A", after=first)
        self.direct(2, "A", after=last)
        self.assertEqual("pine", self.value(2, DIRECTED))

    def test_O08_stale_assumption_and_preserved_review_basis(self):
        self.line("X")
        self.issue(1, None, "pine")
        self.issue(1, None, "steel", "spec")
        reviewed = self.review(2)
        old = self.d.exact(reviewed).data["basis"]
        self.issue(3, None, "pine")
        proposal = self.issue(4, "X", "steel", "consultant")
        with self.assertRaisesRegex(WriteError, "stale_assumption"):
            self.d.simulate(4, preview("X"), Selector(q("door", 1), "finish"), Selector(proposal, "finish"))
        self.direct(5, "X", by={Field("door", "consultant", "finish"): "sheet"})
        self.assertEqual(old, self.d.exact(reviewed).data["basis"])
        self.assertEqual("pine", self.value(5))
        with self.assertRaisesRegex(WriteError, "line_closed"):
            self.issue(6, "X")

    def test_O09_distribution_controls_available_evidence_independently(self):
        self.line("A")
        self.issue(1, "A")
        req = self.d.request(q("door", 2), 2, "finish")
        self.d.issue(q("sheet", 2), 2, ("architect", "engineer"))
        decision = self.direct(4, "A")
        minutes = self.d.issue(q("minutes", 4, "minutes"), 4, ("architect",))
        issued = self.issue(5)
        sheet = self.d.issue(q("sheet", 5), 5, ("engineer",))
        self.assertEqual(2, self.d.answer(req, 2, **preview("A"))["at"])
        self.assertEqual(5, self.d.governing(5, "P")["requests"][req]["at"])
        architect = self.d.participant(5, "architect", project="P")
        engineer = self.d.participant(5, "engineer", project="P")
        self.assertEqual(4, architect["directives"][decision]["at"])
        self.assertEqual("outstanding", architect["requests"][req]["state"])
        self.assertNotIn(FINISH, architect["positions"])
        self.assertNotIn(decision, engineer["directives"])
        self.assertEqual({Selector(issued, "finish")}, engineer["requests"][req]["evidence"])
        self.d.distribute(q("share", 6), 6, minutes, ("engineer",))
        self.d.distribute(q("share", 7), 7, sheet, ("architect",))
        for party in ("architect", "engineer"):
            visible = self.d.participant(7, party, project="P")
            self.assertEqual(5, visible["requests"][req]["at"])
            self.assertEqual("captured", visible["directives"][decision]["standing"])
        self.assertEqual(architect, self.d.participant(5, "architect", project="P"))

    def test_O10_27_conflict_ends_at_first_capture_despite_other_live_directive(self):
        for name, color in (("A", "oak"), ("B", "steel")):
            self.line(name)
            self.issue(10, name, color)
        first = self.direct(20, "B")
        second = self.direct(35, "A")
        self.assertEqual(1, len(self.d.governing(35, "P")["conflicts"]))
        self.issue(38)
        report = self.d.governing(38, "P")
        self.assertEqual("accepted", report["directives"][first]["standing"])
        self.assertEqual("captured", report["directives"][second]["standing"])
        self.assertFalse(report["conflicts"])
        self.assertEqual("steel", self.value(38, DIRECTED))
        conflict, = self.periods("requirement_conflict")
        self.assertEqual((35, 38), (conflict["begin"]["at"], conflict["end"]["at"]))

    def test_O11_joint_preview_is_untracked_until_one_decision_enters_other_frame(self):
        for name in "AB":
            self.line(name)
        self.issue(1, "A")
        self.issue(2, "B", "steel", "spec")
        before = self.d.history("P")
        self.assertFalse(self.periods("conflict"))
        self.assertIn(FAMILY, self.d.compare(self.d.read(2, **preview("A", "B"))))
        self.assertEqual(before, self.d.history("P"))
        for fn in (self.d.history, self.d.transition_check):
            with self.assertRaisesRegex(WriteError, "untracked_selection"):
                fn("P", mode="preview")
        directive = self.direct(4, "A")
        story, = self.periods("conflict")
        self.assertEqual(("option", "B"), story["address"])
        self.assertEqual((directive,), story["begin"]["records"])

    def test_O13_review_inheritance_tracks_a_story_at_one_address(self):
        for line in "AB":
            self.line(line)
        self.issue(1)
        self.issue(1, None, "steel", "spec")
        base = self.review(2)
        for line in "AB":
            self.assertEqual((base,), self.d.work(2, **option(line))["reviews"][FAMILY])
        self.issue(3, "A", "pine")
        local = self.review(4, "A")
        self.assertEqual((local,), self.d.work(4, **option("A"))["reviews"][FAMILY])
        self.assertEqual((base,), self.d.work(4, **option("B"))["reviews"][FAMILY])
        self.assertEqual(2, len(self.periods("conflict")))
        with self.assertRaisesRegex(WriteError, "invalid_target"):
            self.review(5, "B")
        with self.assertRaisesRegex(WriteError, "invalid_address"):
            self.d.review(q("bad", 5), 5, family=FAMILY, **option("A"))

    def test_O14_frozen_decision_survives_corrected_evidence(self):
        self.line("A", at=1)
        self.issue(1, None, "steel", "spec")
        proposal = self.issue(1, "A")
        review = self.review(2, "A")
        frozen = self.d.exact(review)
        directive = self.direct(5, "A")
        self.issue(7)
        earlier, = self.periods("conflict", mode="option", option="A")
        self.assertEqual("declaration", earlier["begin"]["cause"])
        self.d.correct(q("err", 8), 8, proposal, values={"finish": "steel"})
        self.assertFalse(self.periods("conflict", mode="option", option="A"))
        self.assertEqual("steel", self.value(6, preview("A")))
        self.assertEqual("oak", self.value(6, DIRECTED))
        self.assertEqual("oak", self.value(6, option("A")))
        self.assertEqual(frozen, self.d.exact(review))
        self.assertIn(FINISH, self.d.drift(directive))
        self.assertEqual(5, earlier["end"]["at"])
        for frame in (BASE, option("A")):
            self.assertEqual(CLEAN, self.d.transition_check(**frame))

    def test_O17_canonical_registration_retries_and_no_preview_work(self):
        for name in "AB":
            self.assertEqual(self.line(name), self.line(name))
        self.issue(1, "A")
        first = self.d.register(q("AB", 1), 1, "P", ["A", "B"])
        self.assertEqual(first, self.d.register(q("BA", 2), 2, "P", ["B", "A"]))
        self.assertIsNone(self.d.register(q("empty", 2), 2, "P", []))
        self.assertEqual(self.d.read(2, **preview("A", "B")),
                         self.d.read(2, "preview", project="P", members=first))
        self.assertFalse(self.d.history("P"))
        directive = self.direct(3, "A")
        self.assertEqual(directive, self.direct(3, "A"))
        with self.assertRaisesRegex(WriteError, "occupied"):
            self.d.state(directive, 3, {"finish": "steel"})
        self.assertEqual(1, len(self.d.outstanding(3, "P")))

    def test_O18_retirement_preserves_suboption_and_base_work(self):
        self.line("A")
        original = self.issue(1, "A", seal=True)
        self.d.declare(q("seal", 2), 2, "P", source="A", takes=[Selector(original, "seal")])
        self.direct(3, "seal")
        req = self.d.request(q("door", 4), 4, "width")
        self.d.retire(q("A", 5), 5)
        self.d.state(q("door", 6), 6, {"seal": True})
        self.assertEqual("captured", self.d.standing("seal", 6))
        self.assertEqual("retired", self.d.standing("A", 6))
        self.assertIn(req, self.d.work(6, **BASE)["requests"])
        for name in ("left", "right"):
            self.line(name, "entry")
            ref = self.d.retire(q(name, 7), 7)
            self.assertEqual("retire", self.d.exact(ref).op)
            with self.assertRaisesRegex(WriteError, "line_closed"):
                self.issue(8, name)
        self.assertFalse(self.d.outstanding(8, "P"))

    def test_O19_ambiguous_ending_retains_both_dates(self):
        self.issue(10)
        self.issue(10, None, "steel", "spec")
        for i, color in enumerate(("oak", "steel")):
            self.d.state(q("door", i), 25, {"finish": color})
        self.issue(30, None, "steel")
        self.assertEqual("conflict", self.d.work(20, **BASE)["findings"][FAMILY][0])
        self.assertEqual("ambiguous", self.d.work(27, **BASE)["findings"][FAMILY][0])
        self.assertNotIn(FAMILY, self.d.work(31, **BASE)["findings"])
        story, = self.periods("conflict")
        self.assertEqual((25, 30), story["end"]["candidates"])
        self.assertEqual(CLEAN, self.d.transition_check("P"))

    def test_O20_misrecorded_date_and_real_reversal_have_distinct_histories(self):
        for name in "AB":
            self.line(name, "entry")
        self.issue(1, "A")
        self.issue(1, "B", "pine")
        decision = self.direct(5, "A")
        self.issue(7)
        self.d.correct(q("correction", 8), 8, decision, effective=3)
        self.assertEqual(5, self.d.exact(decision).at)
        self.assertEqual("open", self.d.standing("A", 2))
        self.assertEqual("accepted", self.d.standing("A", 3))
        period, = self.periods("duty")
        self.assertEqual((3, 7), (period["begin"]["at"], period["end"]["at"]))
        self.d.cancel(q("reverse", 9), 9, decision)
        self.direct(10, "B")
        self.assertEqual("captured", self.d.adoption(decision, 10)["duties"][0][1])
        self.assertEqual("withdrawn", self.d.adoption(decision, 10)["standing"])
        self.assertEqual("oak", self.value(10))
        self.assertEqual("pine", self.value(10, DIRECTED))
        self.assertEqual(CLEAN, self.d.transition_check("P"))

    def test_O22_one_communication_has_one_audience_per_issuance(self):
        for line in "AB":
            self.line(line, "alternative")
        self.issue(1)
        self.issue(1, "A", "steel")
        self.issue(2, "B", "pine")
        self.d.issue(q("sheet", 1), 1, ("architect",))
        self.d.issue(q("sheet", 2), 2, ("contractor",))
        for line, value in (("A", "steel"), ("B", "oak")):
            self.assertEqual(value, self.d.participant(2, "architect", **option(line))["positions"][FINISH][0].value)
        seen = self.d.participant(2, "contractor", **option("B"))
        self.assertEqual("pine", seen["positions"][FINISH][0].value)
        self.assertEqual("undistributed", seen["excluded"][q("door", 1, line="A")])
        with self.assertRaisesRegex(WriteError, "invalid_issuance"):
            self.d.issue(q("sheet", 1, line="A"), 1, ("contractor",))

    def test_O23_removal_masks_later_property_until_second_source_aligns(self):
        self.line("X")
        self.issue(1, hardware="set-a")
        self.issue(1, None, "steel", "spec", hardware="set-b")
        removed = self.d.state(q("door", 2, line="X"), 2, None)
        rating = self.d.state(q("door", 3), 3, {"rating": 45})
        masked = self.d.masked(3, **option("X"))
        self.assertEqual({Selector(removed)}, masked["records"]["X", Selector(rating, "rating")])
        self.assertIsNone(self.value(3, option("X")))
        self.assertIn((Field("door", "sheet"), "spec"),
                      self.d.work(3, **option("X"))["listed_against_removal"])
        self.d.state(q("door", 4, "spec", "X"), 4, None)
        self.assertFalse(self.d.work(4, **option("X"))["findings"])
        self.assertEqual(2, len(self.d.work(4, **BASE)["findings"]))
        self.assertEqual({"alignment"}, {p["end"]["cause"] for p in self.periods(
            "conflict", mode="option", option="X")})
        self.assertEqual(CLEAN, self.d.transition_check("P"))

    def test_O24_new_item_and_connection_do_not_change_issued_inventory(self):
        self.line("B")
        self.issue(1, "B")
        self.d.connection(q("link", 2, line="B"), 2, "floor", "door")
        self.assertEqual({("door", "sheet"): "added"}, self.d.delta(2, BASE, option("B"))["items"])
        self.assertEqual({"door"}, self.d.inventory("floor", 2, **option("B")))
        self.assertFalse(self.d.read(2))
        self.direct(3, "B")
        self.assertEqual(2, len(self.d.outstanding(3, "P")))
        self.assertFalse(self.d.inventory("floor", 3))

    def test_O25_correction_to_shared_wall_reaches_both_alternatives(self):
        self.line("W")
        wall = self.d.state(q("wall", 1, line="W"), 1, {"substrate": "wood"})
        for line in ("left", "right"):
            self.line(line, "position", ["W"])
            self.issue(2, line, line)
        self.d.correct(q("correct", 3), 3, wall, values={"substrate": "stone"})
        for line in ("left", "right"):
            self.assertEqual("stone", self.value(2, option(line), Field("wall", "sheet", "substrate")))
        delta = self.d.delta(3, option("left"), option("right"))
        self.assertEqual({FINISH}, set(delta["fields"]))
        self.assertFalse(delta["items"])

    def test_O26_five_units_capture_independently_and_issued_base_matches_control(self):
        control = Design()
        self.line("B")
        for store in (control, self.d):
            for doc in ("sheet", "spec"):
                store.state(q("108", 1, doc), 1, {"hardware": "old"})
        self.issue(2, "B")
        self.d.state(q("106", 2, line="B"), 2, {"seal": True})
        self.d.connection(q("link", 2, line="B"), 2, "floor", "106")
        for doc in ("sheet", "spec"):
            self.d.state(q("108", 2, doc, "B"), 2, None)
        decision = self.direct(20, "B")
        self.assertEqual(5, len(self.d.outstanding(20, "P")))
        self.assertEqual(1, sum(n.field.edge for n in self.d.exact(decision).data.needs))
        with self.assertRaisesRegex(WriteError, "line_closed"):
            self.issue(30, "B")
        for store in (control, self.d):
            store.state(q("door", 40), 40, {"finish": "oak"})
            store.state(q("106", 40), 40, {"seal": True})
            store.connection(q("link", 40), 40, "floor", "106")
            store.state(q("108", 45), 45, {"hardware": None})
            store.state(q("108", 50), 50, None)
            store.state(q("108", 60, "spec"), 60, None)
        for day, count in ((20, 5), (40, 2), (45, 2), (50, 1), (60, 0)):
            self.assertEqual(count, len(self.d.work(day, **BASE)["duties"]))
            self.assertEqual(control.read(day), self.d.read(day))
            self.assertEqual(control.inventory("floor", day), self.d.inventory("floor", day))
            self.assertFalse(control.work(day, **BASE)["duties"])
        self.assertEqual("captured", self.d.standing("B", 60))
        self.assertEqual([40, 40, 40, 50, 60], sorted(p["end"]["at"] for p in self.periods("duty")))
        for p in self.periods("duty"):
            self.assertEqual(1, len(p["end"]["records"]))

    def test_O28_non_selection_reopens_related_story_on_undecided_child(self):
        for name in "ABC":
            self.line(name, "alternatives")
        self.line("A1", parents=["A"])
        self.line("B1", parents=["B"])
        self.issue(1, "A")
        self.issue(1, "B", "pine")
        self.issue(1, "A1", "steel", "spec")
        selected = self.direct(3, "B")
        for name in ("A", "C", "A1"):
            self.assertEqual("not_taken", self.d.standing(name, 3))
        self.assertEqual("pine", self.value(3, option("B1")))
        self.direct(4, "A")
        self.assertEqual("open", self.d.standing("A1", 4))
        self.assertEqual("accepted", self.d.standing("A", 4))
        self.assertTrue(self.d.requirement_conflicts(4, "P"))
        old, new = self.periods("conflict", mode="option", option="A1")
        self.assertEqual("option_not_taken", old["end"]["cause"])
        self.assertEqual((selected,), old["end"]["records"])
        self.assertIn((old["address"], old["begin"]["at"]), new["related"])

    def test_O29_accepted_design_changes_later_option_at_declaration(self):
        self.line("acoustic")
        self.issue(1, "acoustic")
        self.direct(20, "acoustic")
        declaration = self.line("door-option", at=25)
        self.issue(25, "door-option", "steel", "spec")
        self.assertFalse(self.d.read(25))
        self.assertIn(FAMILY, self.d.work(25, **option("door-option"))["findings"])
        self.issue(30)
        story, = self.periods("conflict")
        self.assertEqual((declaration,), story["begin"]["records"])
        self.assertIsNone(story["end"])
        self.assertIn(Selector(q("door", 30), "finish"), story["evidence"])

    def test_O30_masked_duties_and_inherited_ambiguity(self):
        for name in ("A", "B", "open", "other"):
            self.line(name)
        self.issue(1, "A")
        self.issue(1, "B", "pine")
        self.issue(1, "open", "steel")
        self.d.state(q("door", 1, line="other"), 1, {"swing": "left"})
        self.direct(2, "A")
        self.direct(3, "B")
        self.assertEqual("steel", self.value(3, option("open")))
        self.assertEqual(2, len(self.d.masked(3, **option("open"))["duties"]))
        self.assertEqual(2, len(self.d.read(3, **option("other"))[FINISH]))
        self.issue(4, None, "pine")
        self.issue(5)
        self.issue(6, None, "paint")
        self.assertEqual("steel", self.value(6, option("open")))
        self.assertEqual("paint", self.value(6, option("other")))
        self.assertFalse(self.d.masked(6, **option("open"))["duties"])

    def test_O31_child_overrides_parent_and_rival_directives_keep_both_named(self):
        self.line("wall", "wall-set")
        self.line("rival", "wall-set")
        self.line("child", "door-set", ["wall"])
        self.line("other", "door-set", ["wall"])
        self.issue(1, "wall")
        self.issue(1, "rival", "steel")
        child = self.issue(1, "child", "pine")
        decision = self.direct(2, "child")
        need, = self.d.exact(decision).data.needs
        self.assertEqual({Selector(child, "finish")}, need.proposed.origins)
        self.assertEqual("not_taken", self.d.standing("other", 2))
        self.direct(3, "rival")
        for name in ("child", "wall", "rival"):
            self.assertEqual("accepted", self.d.standing(name, 3))
        self.assertEqual(1, len(self.d.requirement_conflicts(3, "P")))

    def test_O32_move_between_floors_then_documents(self):
        self.line("M")
        self.line("V")
        old = self.issue(1)
        self.d.connection(q("old", 1), 1, "floor2", "door")
        self.d.connection(q("move-out", 2, line="M"), 2, "floor2", "door", False)
        self.d.connection(q("move-in", 2, line="M"), 2, "floor3", "door")
        move = self.direct(3, "M")
        self.assertEqual([True, True], [n.field.edge for n in self.d.exact(move).data.needs])
        self.d.connection(q("actual-out", 4), 4, "floor2", "door", False)
        self.d.connection(q("actual-in", 5, "surveyor"), 5, "floor3", "door")
        self.assertEqual("captured", self.d.standing("M", 5))
        self.d.connection(q("later", 6), 6, "floor3", "door", False)
        self.assertFalse(self.d.inventory("floor3", 6, **DIRECTED))
        self.issue(7, "V", "oak", "new")
        self.d.withdraw(q("withdraw", 7, line="V"), 7, Selector(old, "finish"))
        self.direct(8, "V")
        self.issue(9, None, "oak", "new")
        self.assertEqual("accepted", self.d.standing("V", 9))
        self.d.withdraw(q("withdraw", 10), 10, Selector(old, "finish"))
        self.assertEqual("captured", self.d.standing("V", 10))

    def test_O34_letter_keeps_requirement_alive_independently(self):
        self.line("A")
        self.issue(1, "A")
        decision = self.direct(2, "A")
        expectation, = self.d.outstanding(2, "P")
        letter = self.d.support(q("P", 3, "letter"), 3, "P", expectation)
        self.d.cancel(q("reverse", 4), 4, decision)
        self.assertEqual("open", self.d.standing("A", 4))
        self.assertEqual({expectation: {letter}}, self.d.outstanding(4, "P"))
        self.assertEqual("oak", self.value(4, DIRECTED))
        self.issue(5)
        self.assertFalse(self.d.outstanding(5, "P"))
        self.assertEqual("withdrawn", self.d.adoption(decision, 5)["duties"][0][1])

    def test_O35_due_combination_shares_parent_supports(self):
        for name in "AH":
            self.line(name)
        self.d.declare(q("K", 0), 0, "P", parents=["A", "H"], combination=True)
        self.issue(1, "A")
        self.d.state(q("handle", 1, line="H"), 1, {"type": "lever"})
        self.d.state(q("door", 1, line="K"), 1, {"hardware": "lever"})
        self.direct(2, "A")
        self.direct(3, "H")
        self.assertEqual({"K"}, self.d.combinations_due(3, "P"))
        self.assertNotIn(Field("door", "sheet", "hardware"), self.d.read(3, **DIRECTED))
        self.direct(4, "K")
        self.assertFalse(self.d.combinations_due(4, "P"))
        self.assertEqual([1, 2, 2], sorted(map(len, self.d.outstanding(4, "P").values())))

    def test_O36_handover_at_directive_and_capture_keeps_one_open_record(self):
        for name in "XY":
            self.line(name)
        self.issue(1)
        self.issue(1, None, "oak", "spec")
        removed = self.d.state(q("door", 2, line="X"), 2, None)
        self.review(3, "X")
        direct = self.direct(20, "X")
        base = self.d.state(q("door", 40), 40, None)
        periods = self.periods("conflict")
        self.assertEqual([("option", "X"), ("directed", "P"), ("base", None)],
                         [p["address"] for p in periods])
        self.assertEqual([(removed,), (direct,), (base,)], [p["begin"]["records"] for p in periods])
        self.assertEqual(["handed_over", "handed_over"], [p["end"]["cause"] for p in periods[:-1]])
        for older, newer in zip(periods, periods[1:]):
            self.assertEqual(older["end"]["at"], newer["begin"]["at"])
            self.assertIn((older["address"], older["begin"]["at"]), newer["related"])
        self.assertIsNone(periods[-1]["end"])
        self.assertFalse(self.d.work(20, **option("Y"))["reviews"])
        self.assertEqual(CLEAN, self.d.transition_check("P"))

    def test_O37_work_left_against_removal_ends_by_withdrawal(self):
        for name in ("S", "X", "Y"):
            self.line(name)
        self.issue(1)
        self.d.state(q("door", 2, "engineer", "S"), 2, {"edge": "e"})
        earlier = self.direct(3, "S")
        self.d.state(q("door", 4, line="X"), 4, None)
        self.direct(5, "X")
        withdrawal = self.d.cancel(q("cancel", 6), 6, earlier)
        local, directed = self.periods("against_removal")
        self.assertEqual("handed_over", local["end"]["cause"])
        self.assertEqual(("directed", "P"), directed["address"])
        self.assertEqual((withdrawal,), directed["end"]["records"])
        self.assertEqual("withdrawal", directed["end"]["cause"])

    def test_O38_clearings_transfer_while_the_base_story_remains_open(self):
        for name in "XY":
            self.line(name)
        self.issue(1)
        self.issue(1, None, "pine", "spec")
        self.issue(2, "X", "pine")
        self.direct(20, "X")
        self.issue(40, None, "pine")
        story, = self.periods("conflict")
        self.assertEqual("alignment", story["end"]["cause"])
        self.assertEqual(40, story["end"]["at"])
        proposed, directed = self.periods("clearing")
        self.assertEqual((2, 20), (proposed["begin"]["at"], proposed["end"]["at"]))
        self.assertEqual((20, 40), (directed["begin"]["at"], directed["end"]["at"]))
        self.assertEqual("handed_over", proposed["end"]["cause"])
        self.assertEqual("underlying_ended", directed["end"]["cause"])
        self.assertIn(FAMILY, self.d.work(19, **option("Y"))["findings"])
        self.assertNotIn(FAMILY, self.d.work(20, **option("Y"))["findings"])
        self.assertEqual(CLEAN, self.d.transition_check("P"))

    def test_O39_restated_source_preserves_adopted_part_and_marks_stale_basis(self):
        self.line("A", "seal")
        self.line("B", "seal")
        original = self.issue(1, "A", seal=True)
        self.d.state(q("door", 1, line="B"), 1, {"seal": False})
        selected = Selector(original, "seal")
        self.d.declare(q("U", 2), 2, "P", source="A", takes=[selected])
        self.d.declare(q("V", 2), 2, "P", source="A", takes=[Selector(original, "finish")])
        directive = self.direct(3, "U")
        self.assertEqual("open", self.d.standing("B", 3))
        self.d.state(q("door", 4, line="A"), 4, {"seal": True, "gasket": True})
        self.assertEqual({selected}, self.d.adoption(directive, 4)["stale"])
        self.assertEqual("open", self.d.standing("A", 4))
        self.direct(5, "B")
        self.assertEqual(["accepted", "not_taken", "not_taken"],
                         [self.d.standing(n, 5) for n in ("U", "A", "V")])
        self.assertEqual(1, len(self.d.requirement_conflicts(5, "P")))

    def test_O40_partial_choice_records_its_own_story_and_can_be_revised_after_cancel(self):
        self.line("A")
        self.issue(1, None, "steel", "spec")
        original = self.issue(2, "A", seal=True)
        self.issue(2, "A", "oak", "spec")
        finish, seal = Selector(original, "finish"), Selector(original, "seal")
        self.d.declare(q("U", 3), 3, "P", source="A", takes=[finish, seal])
        self.assertFalse(self.d.work(3, **option("A"))["findings"])
        self.assertIn(FAMILY, self.d.work(3, **option("U"))["findings"])
        first = self.direct(4, "U")
        own, inherited = self.periods("conflict")
        self.assertEqual("declaration", own["begin"]["cause"])
        self.assertEqual("handed_over", own["end"]["cause"])
        self.assertEqual(("directed", "P"), inherited["address"])
        with self.assertRaisesRegex(WriteError, "line_closed"):
            self.d.consider(q("U", 5), 5, [seal])
        self.d.cancel(q("cancel", 6), 6, first)
        self.d.consider(q("U", 7), 7, [seal])
        second = self.direct(8, "U")
        need, = self.d.exact(second).data.needs
        self.assertEqual({seal}, need.proposed.origins)
        self.assertEqual("open", self.d.standing("A", 8))

    def test_O40_suboption_clears_omitted_source_conflict(self):
        self.line("A")
        self.issue(1, None, "steel", "spec")
        original = self.issue(2, "A", seal=True)
        self.d.declare(q("U", 3), 3, "P", source="A", takes=[Selector(original, "seal")])
        self.d.retire(q("U", 4), 4)
        clearing, = self.periods("clearing")
        self.assertEqual(("option", "U"), clearing["address"])
        self.assertEqual("declaration", clearing["begin"]["cause"])
        self.assertEqual("option_retired", clearing["end"]["cause"])
        self.assertFalse(self.d.work(3, **option("U"))["findings"])

    def test_O41_removing_parent_only_items_conflicts_with_other_child_additions(self):
        self.line("parent")
        for item in ("door", "wall", "window"):
            self.d.state(q(item, 1, line="parent"), 1, {"finish": "oak"})
        for name, item in (("A", "door"), ("B", "window")):
            self.line(name, parents=["parent"])
            self.d.state(q("wall", 2, line=name), 2, None)
            self.d.state(q(item, 2, line=name), 2, None)
        first = self.direct(3, "A")
        needs = self.d.exact(first).data.needs
        self.assertEqual(2, sum(n.proposed.state == "removed" for n in needs))
        self.direct(4, "B")
        self.assertEqual(2, len(self.d.requirement_conflicts(4, "P")))
        for item in ("door", "window"):
            self.assertEqual(2, len(self.d.read(4, **DIRECTED)[Field(item, "sheet", "finish")]))

    def test_O42_fulfilled_then_renewed_requirement_gets_new_unit(self):
        for name in "AB":
            self.line(name)
            self.issue(1, name)
        early = self.direct(2, "A")
        self.issue(3)
        self.issue(4, None, "pine")
        late = self.direct(5, "B")
        self.issue(6)
        a, b = [self.d.adoption(d, 6)["duties"][0] for d in (early, late)]
        self.assertNotEqual(a[0].expectation, b[0].expectation)
        self.assertEqual({Selector(q("door", 6), "finish")}, b[2])

    def test_O43_both_children_complete_and_parent_waits_for_last(self):
        self.line("parent")
        self.d.state(q("wall", 1, line="parent"), 1, {"substrate": "wood"})
        for name in ("seal", "swing"):
            self.line(name, parents=["parent"])
            self.d.state(q("door", 1, line=name), 1, {name: True})
        self.direct(2, "seal")
        self.direct(3, "swing")
        self.d.state(q("wall", 4), 4, {"substrate": "wood"})
        self.d.state(q("door", 5), 5, {"swing": True})
        self.assertEqual("accepted", self.d.standing("parent", 5))
        self.d.state(q("door", 6), 6, {"seal": True})
        self.assertEqual(["captured"] * 3, [self.d.standing(n, 6) for n in ("parent", "seal", "swing")])

    def test_O44_suboption_inherits_only_the_matching_lower_story_and_review(self):
        self.line("A")
        self.issue(1)
        self.issue(1, None, "paint", "spec")
        base = self.review(2)
        original = self.issue(3, "A", "steel", swing="left")
        local = self.review(4, "A")
        self.d.declare(q("U", 5), 5, "P", source="A", takes=[Selector(original, "swing")])
        sub = self.d.work(5, **option("U"))
        self.assertEqual((base,), sub["reviews"][FAMILY])
        self.assertNotIn(local, sub["reviews"][FAMILY])
        self.assertEqual({("base", None)}, sub["addresses"][FAMILY])
        self.assertEqual("oak", self.value(5, option("U")))

    def test_O45_local_terminal_request_keeps_exact_first_answer(self):
        self.line("A")
        req = self.d.request(q("door", 1), 1, "finish")
        first = self.issue(2, "A")
        self.issue(3, "A", None)
        local, = self.periods("request_fulfilled")
        self.assertEqual(("option", "A"), local["address"])
        self.assertEqual(2, local["begin"]["at"])
        self.assertIn(Selector(first, "finish"), local["evidence"])
        self.assertNotIn(req, self.d.work(4, **option("A"))["requests"])
        self.assertIn(req, self.d.work(4, **BASE)["requests"])

    def test_O46_O48_duplicate_partial_inputs_and_post_retirement_revision_fail(self):
        self.line("A")
        original = self.issue(1, "A", seal=True)
        selected = Selector(original, "finish")
        with self.assertRaisesRegex(WriteError, "duplicate_selector"):
            self.d.declare(q("U", 2), 2, "P", source="A", takes=[selected, selected])
        self.d.declare(q("U", 2), 2, "P", source="A", takes=[selected])
        self.d.retire(q("U", 3), 3)
        with self.assertRaisesRegex(WriteError, "line_closed"):
            self.d.consider(q("U", 4), 4, [Selector(original, "seal")])
        self.assertEqual("open", self.d.standing("A", 4))

    def test_O47_release_preserves_first_capture_and_distinct_terminal_records(self):
        self.line("A")
        self.issue(1, "A", seal=True)
        directed = self.direct(2, "A")
        issued = self.d.state(q("door", 3), 3, {"seal": True})
        remaining, = self.d.outstanding(3, "P")
        released = self.d.release(q("release", 4), 4, remaining)
        duties = self.d.adoption(directed, 4)["duties"]
        self.assertEqual({"captured": {Selector(issued, "seal")}, "released": {Selector(released)}},
                         {status: evidence for _, status, evidence in duties})
        self.assertEqual("released", self.d.standing("A", 4))

    def test_O49_backfilled_parent_is_visible_only_before_the_frozen_decision(self):
        self.line("parent")
        self.line("child", parents=["parent"])
        self.issue(1)
        self.issue(2, "child", "oak", "spec")
        self.d.state(q("door", 10, line="parent"), 10, {"hardware": "lever"})
        decision = self.direct(20, "parent")
        self.issue(12, "parent", "steel")
        story, = self.periods("conflict")
        self.assertEqual((12, 20), (story["begin"]["at"], story["end"]["at"]))
        self.assertEqual("steel", self.value(15, option("child")))
        self.assertEqual("oak", self.value(25, option("child")))
        self.assertIn(FINISH, self.d.drift(decision))
        self.assertEqual(CLEAN, self.d.transition_check("P"))

    def test_O14_ambiguous_or_invalid_binding_fails_without_changing_history(self):
        self.line("A")
        self.issue(1, "A", "pine")
        with self.assertRaisesRegex(WriteError, "invalid_binding"):
            self.direct(2, "A", by={Field("door", "sheet", "rating"): "spec"})
        self.d.state(q("door", 3, line="A"), 1, {"finish": "steel"})
        before = self.d.history("P")
        with self.assertRaisesRegex(WriteError, "incomplete_directive"):
            self.direct(2, "A")
        self.assertEqual(before, self.d.history("P"))
        self.assertFalse(self.d.outstanding(3, "P"))

    def test_O51_shared_expectation_has_independent_project_completion(self):
        decisions = {}
        for project in "PQ":
            name = "proposal" + project
            self.d.declare(q(name, 0), 0, project, name)
            self.issue(1, name)
            decisions[project] = self.d.direct(q(project, 2, "minutes"), 2, name)
        self.assertEqual(set(self.d.outstanding(2, "P")), set(self.d.outstanding(2, "Q")))
        self.d.cancel(q("undo", 3), 3, decisions["P"])
        self.assertFalse(self.d.outstanding(3, "P"))
        self.assertTrue(self.d.outstanding(3, "Q"))
        self.issue(4)
        self.assertEqual(["withdrawn", "captured"], [self.d.adoption(ref, 4)["duties"][0][1]
                                                      for ref in decisions.values()])
        for project in "PQ":
            self.assertEqual("oak", self.value(4, dict(mode="directed", project=project)))
            self.assertEqual(CLEAN, self.d.transition_check(project))


if __name__ == "__main__":
    unittest.main()
