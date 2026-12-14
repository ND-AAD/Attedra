"""§13.3 and §13.6. Evidence at adoption and the last element of an option."""

import os
import unittest

from attedra_ref.design import Design, Field, Quad, Selector
from attedra_ref.design_history import incremental
from attedra_ref.native_codec import pack, unpack


PAIR = Field("P", "door", edge=True)
FAMILY = ("door", "finish", "sheet", "spec")
OPEN = Quad("A", "declare", "owner", None)
ADOPT = Quad("P", "decision", "owner", None)
PAIR_ACT = Quad("scope", "issue", "builder", None)
FINISH = Quad("door", "spec", "spec", None)
PROPOSAL = Quad("door", "study", "sheet", "A")
CLEAN = {"differences": [], "unverified": []}


def pair_directive(d, active):
    d.declare(OPEN, 0, "P", "layout")
    if not active:
        d.connection(Quad("scope", "initial", "plan", None), 0, "P", "door")
    d.connection(Quad("scope", "study", "sheet", "A"), 1, "P", "door", active)
    return d.direct(ADOPT, 4, "A")


def select_final(d, reissue=False):
    d.declare(OPEN, 0, "P", "layout")
    d.state(FINISH, 1, {"finish": "steel"})
    selected = d.state(PROPOSAL, 2, {"finish": "oak"})
    if reissue:
        selected = d.state(PROPOSAL._replace(context="update"), 3, {"finish": "oak"})
    d.declare(Quad("part", "take", "owner", None), 4, "P",
              source="A", takes=[Selector(selected, "finish")])
    return selected


def conflicts(d):
    return [p for p in d.history("P") if p["kind"] == "conflict"]


class PairCapture(unittest.TestCase):
    def test_O56_O57_backfill_preserves_admission_and_actual_issuer(self):
        for active in (True, False):
            with self.subTest(active=active):
                d = Design()
                pair_directive(d, active)
                saved = d.exact(ADOPT)
                self.assertEqual(1, len(d.outstanding(4, "P")))
                d.connection(PAIR_ACT, 2, "P", "door", active)
                self.assertEqual(ADOPT, d.direct(ADOPT, 4, "A"))
                self.assertEqual(saved, d.exact(ADOPT))
                self.assertIn(PAIR, d.drift(ADOPT))
                self.assertEqual({}, d.difference("A", 4))
                self.assertEqual({}, d.outstanding(4, "P"))
                self.assertFalse(any(p["kind"] == "duty" for p in d.history("P")))
                report = d.adoption(ADOPT, 4)
                (need, state, evidence), = report["duties"]
                self.assertEqual(("captured", {Selector(PAIR_ACT)}), (state, evidence))
                self.assertEqual((dict(directive_at=4, at=4, issued_at=2, issuer="builder",
                                       evidence=Selector(PAIR_ACT)),),
                                 report["pair_captures"][need.expectation])
                d.connection(PAIR_ACT._replace(context="lapse"), 6, "P", "door", not active)
                self.assertEqual(report, d.adoption(ADOPT, 6))
                self.assertEqual(CLEAN, d.transition_check("P"))

    def test_superseded_base_act_cannot_capture_before_a_new_matching_act(self):
        d = Design()
        pair_directive(d, True)
        d.connection(PAIR_ACT, 2, "P", "door")
        d.connection(PAIR_ACT._replace(context="undo"), 3, "P", "door", False)
        self.assertEqual("accepted", d.standing("A", 4))
        later = d.connection(PAIR_ACT._replace(context="redo"), 6, "P", "door")
        self.assertEqual({Selector(later)}, d.adoption(ADOPT, 6)["duties"][0][2])
        record, = [p for p in d.history("P") if p["kind"] == "duty"]
        self.assertEqual(4, record["begin"]["at"])
        self.assertEqual(dict(at=6, cause="fulfillment", records=(later,)), record["end"])

    def test_disconnection_requires_visible_affirmative_evidence(self):
        d = Design()
        pair_directive(d, False)
        d.connection(PAIR_ACT, 2, "P", "door", False)
        d.issue(ADOPT._replace(item=ADOPT.source), 4, ["observer"])
        issue = d.issue(PAIR_ACT._replace(item=PAIR_ACT.source), 2)
        before = d.participant(4, "observer", project="P")["directives"][ADOPT]
        self.assertNotIn("pair_captures", before)
        self.assertEqual(("outstanding", set()), before["duties"][0][1:])
        d.distribute(Quad("scope", "deliver", "owner", None), 6, issue, ["observer"])
        after = d.participant(6, "observer", project="P")["directives"][ADOPT]
        self.assertEqual(("captured", {Selector(PAIR_ACT)}), after["duties"][0][1:])

    def test_unordered_pair_before_adoption_keeps_both_alternatives(self):
        d = Design()
        pair_directive(d, True)
        d.connection(PAIR_ACT, 2, "P", "door")
        drop = d.connection(PAIR_ACT._replace(context="drop"), 3, "P", "door", False)
        other = d.connection(PAIR_ACT._replace(context="other"), 3, "P", "door")
        report = d.adoption(ADOPT, 4)
        self.assertEqual("ambiguous", report["standing"])
        self.assertEqual({Selector(drop), Selector(other)}, report["duties"][0][2])
        self.assertEqual(1, len(d.outstanding(4, "P")))
        later = d.connection(PAIR_ACT._replace(context="redo"), 6, "P", "door")
        report = d.adoption(ADOPT, 6)
        (need, state, evidence), = report["duties"]
        self.assertEqual(("captured", {Selector(other), Selector(later)}), (state, evidence))
        self.assertEqual({4, 6}, {w["at"] for w in report["pair_captures"][need.expectation]})

    def test_disconnection_at_adoption_obeys_sequence_evidence(self):
        for ordered in (True, False):
            with self.subTest(ordered=ordered):
                d = Design()
                pair_directive(d, True)
                d.connection(PAIR_ACT, 2, "P", "door")
                d.connection(PAIR_ACT._replace(context="drop"), 4, "P", "door", False,
                             after=ADOPT if ordered else None)
                self.assertEqual("captured" if ordered else "ambiguous", d.standing("A", 4))

    def test_tied_connection_might_precede_an_ordered_disconnection(self):
        for ordered in (True, False):
            with self.subTest(ordered=ordered):
                d = Design()
                d.declare(OPEN, 0, "P", "layout")
                d.connection(PROPOSAL, 1, "P", "door")
                d.connection(PAIR_ACT, 2, "P", "door")
                drop = d.connection(PAIR_ACT._replace(context="drop"), 4, "P", "door", False)
                d.direct(ADOPT, 4, "A", after=drop)
                connect = d.connection(PAIR_ACT._replace(context="new"), 4, "P", "door",
                                       after=drop if ordered else None)
                (_, status, evidence), = d.adoption(ADOPT, 4)["duties"]
                self.assertEqual("captured" if ordered else "ambiguous", status)
                expected = {connect} if ordered else {connect, drop}
                self.assertEqual({Selector(ref) for ref in expected}, evidence)

    def test_two_possible_witnesses_with_one_capture_date(self):
        d = Design()
        pair_directive(d, True)
        d.connection(PAIR_ACT, 4, "P", "door")
        other = d.connection(PAIR_ACT._replace(source="surveyor"), 4, "P", "door", after=ADOPT)
        report = d.adoption(ADOPT, 4)
        (need, state, evidence), = report["duties"]
        self.assertEqual(("captured", {Selector(PAIR_ACT), Selector(other)}), (state, evidence))
        self.assertEqual({(4, "builder"), (4, "surveyor")},
                         {(w["at"], w["issuer"]) for w in report["pair_captures"][need.expectation]})

    def test_pair_exception_never_extends_to_a_property(self):
        d = Design()
        d.declare(OPEN, 0, "P", "layout")
        d.state(PROPOSAL, 1, {"finish": "oak"})
        d.direct(ADOPT, 4, "A")
        d.state(PROPOSAL._replace(context="issued", option=None), 2, {"finish": "oak"})
        self.assertTrue(d.drift(ADOPT))
        self.assertEqual("outstanding", d.adoption(ADOPT, 4)["duties"][0][1])


class FinalElement(unittest.TestCase):
    def test_O58_hand_over_latest_carrier_without_transferring_review(self):
        d = Design()
        selected = select_final(d, reissue=True)
        address = d.work_address("P", "option", "A")
        review = d.review(Quad("check", "review", "chair", address), 4, "P", FAMILY,
                          mode="option", option="A")
        d.direct(ADOPT, 5, "part")
        old, new = conflicts(d)
        self.assertEqual("resolved", d.standing("A", 5))
        self.assertEqual(dict(at=5, cause="handed_over", records=(ADOPT,)), old["end"])
        self.assertEqual(((("option", "A"), 2),), new["related"])
        self.assertEqual(("directed", "P"), new["address"])
        self.assertEqual((ADOPT,), new["begin"]["records"])
        self.assertIn(Selector(selected, "finish"), new["evidence"])
        self.assertNotIn(Selector(PROPOSAL, "finish"), new["evidence"])
        self.assertEqual((review,), d.work(4, "option", "P", "A")["reviews"][FAMILY])
        self.assertFalse(d.work(5, "directed", "P")["reviews"])
        self.assertEqual(CLEAN, d.transition_check("P"))
        cuts = {}
        expected = incremental(d, "P", save=cuts.__setitem__)
        self.assertEqual(d.history("P"), expected)
        for tick, seed in cuts.items():
            actual = incremental(d, "P", start=tick + 1, seed=unpack(pack(seed)))
            self.assertEqual(expected, actual)

    def test_changed_opposing_carrier_keeps_resolution_without_transfer(self):
        d = Design()
        select_final(d)
        d.direct(ADOPT, 5, "part")
        other = d.state(FINISH._replace(context="updated"), 5, {"finish": "steel"})
        old, new = conflicts(d)
        self.assertEqual(dict(at=5, cause="option_resolved", records=(ADOPT,)), old["end"])
        self.assertFalse(new["related"])
        self.assertIn(Selector(other, "finish"), new["evidence"])

    def test_retirement_closes_source_without_transfer(self):
        d = Design()
        select_final(d)
        retirement = d.retire(Quad("part", "decline", "chair", None), 5)
        old, = conflicts(d)
        self.assertEqual(dict(at=5, cause="option_resolved", records=(retirement,)), old["end"])

    @unittest.skipUnless(os.environ.get("ATTEDRA_DSN"), "requires disposable PostgreSQL")
    def test_backfill_and_handover_survive_reopen_and_archive_restore(self):
        import psycopg
        from attedra_ref.native import NativeSession
        from attedra_ref.native_archive import export_archive, restore_archive
        from attedra_ref.scratch import scratch_store

        def database():
            return self.enterContext(scratch_store(os.environ["ATTEDRA_DSN"], native=True))

        for active in (True, False, None):
            with self.subTest(active=active):
                source = database()
                with psycopg.connect(source) as conn:
                    session = NativeSession(conn)
                    if active is None:
                        select_final(session)
                        session.direct(ADOPT, 5, "part")
                        self.assertEqual("handed_over", conflicts(session)[0]["end"]["cause"])
                    else:
                        pair_directive(session, active)
                        session.connection(PAIR_ACT, 2, "P", "door", active)
                        self.assertEqual("captured", session.adoption(ADOPT, 5)["standing"])
                    expected = session.adoption(ADOPT, 5), session.recorded_history("P")
                with psycopg.connect(source) as conn:
                    session = NativeSession(conn)
                    self.assertEqual(expected, (session.adoption(ADOPT, 5), session.recorded_history("P")))
                    self.assertEqual(session.work(5, "base", "P")["duties"], session.outstanding(5, "P"))
                    self.assertEqual(CLEAN, session.audit())
                    archive, checksum = export_archive(conn)
                with psycopg.connect(database()) as conn:
                    restore_archive(conn, archive, trusted_sha256=checksum)
                    session = NativeSession(conn)
                    self.assertEqual(expected, (session.adoption(ADOPT, 5), session.recorded_history("P")))
                    self.assertEqual(CLEAN, session.audit())
                    self.assertEqual((archive, checksum), export_archive(conn))
