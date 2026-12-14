"""Direct review boundaries, ending candidates and history ownership (§§7, 13.6)."""

from copy import deepcopy
from itertools import product
import os
import unittest

from attedra_ref import design_history
from attedra_ref.design import Design, Quad, Selector
from attedra_ref.native_codec import pack, unpack


FAMILY = ("door", "finish", "sheet", "spec")
BASE = ("base", None)
OPTION = ("option", "A")
DIRECTED = ("directed", "P")


def q(item, context, source="sheet", line=None):
    return Quad(item, str(context), source, line)


def issue(d, tick, value, line=None, *, after=None):
    return d.state(q("door", tick, line=line), tick, {"finish": value}, after=after)


def start(d, line=None):
    d.declare(q("A", 0, "minutes"), 0, "P", "layout")
    d.state(q("door", 1, "spec"), 1, {"finish": "steel"})
    return issue(d, 1, "oak", line)


def review(d, tick):
    return d.review(q("review", tick, "chair"), tick, "P", FAMILY)


def conflicts(d):
    return [p for p in d.history("P") if p["kind"] == "conflict"]


class HistoryFidelity(unittest.TestCase):
    def setUp(self):
        self.d = Design()

    def tearDown(self):
        """Every serialized cut produces the same complete history without mutating the seed."""
        d = self.d
        cuts = {}
        expected = d.history("P")
        self.assertEqual(expected, design_history.incremental(d, "P", save=cuts.__setitem__))
        for tick, prefix in cuts.items():
            with self.subTest(restart_after=tick):
                seed = unpack(pack(prefix))
                self.assertEqual(expected, design_history.incremental(d, "P", start=tick + 1, seed=seed))
                self.assertEqual(prefix, seed)
        self.assertEqual({"differences": [], "unverified": []}, d.transition_check("P"))

    def test_changed_disagreement_separates_reviews_until_real_alignment(self):
        d = self.d
        original = start(d)
        first = review(d, 2)
        saved = d.exact(first)
        replacement = issue(d, 3, "pine")
        for frame in (("base", "P"), ("directed", "P"), ("option", "P", "A")):
            self.assertEqual((first,), d.work(2, *frame)["reviews"][FAMILY])
            self.assertNotIn(FAMILY, d.work(3, *frame)["reviews"])
        prior, current = conflicts(d)
        self.assertIsNone(prior["end"])
        self.assertEqual((first,), prior["superseded"]["prior_reviews"])
        self.assertIn(Selector(original, "finish"), prior["evidence"])
        self.assertNotIn(Selector(replacement, "finish"), prior["evidence"])
        self.assertEqual(((BASE, 1),), current["related"])
        self.assertEqual((replacement,), current["begin"]["records"])
        self.assertEqual(3, current["begin"]["at"])
        second = review(d, 4)
        self.assertEqual(3, d.exact(second).data["begin"])
        self.assertEqual((second,), d.work(4, "base", "P")["reviews"][FAMILY])
        issue(d, 5, "oak")
        self.assertFalse(d.work(5, "base", "P")["reviews"])
        self.assertEqual(((BASE, 3),), conflicts(d)[-1]["related"])
        self.assertEqual(first, review(d, 2))
        self.assertEqual(saved, d.exact(first))
        aligned = issue(d, 6, "steel")
        self.assertEqual(3, len(conflicts(d)))
        for story in conflicts(d):
            self.assertEqual(dict(at=6, records=(aligned,), cause="alignment"), story["end"])

    def test_identical_reissue_and_unreviewed_revision_do_not_split(self):
        d = self.d
        start(d)
        issue(d, 2, "pine")
        ref = review(d, 3)
        saved = d.exact(ref)
        issue(d, 4, "pine")
        self.assertEqual((ref,), d.work(4, "base", "P")["reviews"][FAMILY])
        self.assertEqual(saved, d.exact(ref))
        only, = conflicts(d)
        self.assertNotIn("superseded", only)

    def test_typed_equality_distinguishes_false_from_zero(self):
        d = self.d
        start(d)
        issue(d, 2, False)
        review(d, 3)
        issue(d, 4, 0)
        self.assertFalse(d.work(4, "base", "P")["reviews"])
        self.assertEqual(2, len(conflicts(d)))

    def test_backfill_changes_comparison_only_from_review_boundary(self):
        d = self.d
        start(d)
        ref = review(d, 4)
        frozen = d.exact(ref)
        backfill = issue(d, 2, "pine")
        old, new = conflicts(d)
        self.assertEqual(4, new["begin"]["at"])
        self.assertEqual((ref,), new["begin"]["records"])
        self.assertEqual(((BASE, 1),), new["related"])
        self.assertIn(Selector(backfill, "finish"), new["evidence"])
        self.assertFalse(d.work(4, "base", "P")["reviews"])
        self.assertEqual(frozen, d.exact(ref))
        self.assertIsNone(old["end"])
        d.correct(q("fix", 7), 7, backfill, erroneous=True)
        self.assertEqual(1, len(conflicts(d)))
        self.assertEqual((ref,), d.work(4, "base", "P")["reviews"][FAMILY])

    def test_unordered_change_only_ties_at_review_instant(self):
        d = self.d
        start(d)
        ref = review(d, 3)
        issue(d, 3, "pine")
        at = d.work(3, "base", "P")
        self.assertFalse(at["reviews"])
        self.assertEqual((ref,), at["review_ties"][FAMILY])
        self.assertNotIn("review_ties", d.work(4, "base", "P"))
        self.assertFalse(d.work(4, "base", "P")["reviews"])

    def test_explicit_order_at_review_has_no_tie(self):
        d = self.d
        start(d)
        ref = review(d, 3)
        issue(d, 3, "pine", after=ref)
        self.assertNotIn("review_ties", d.work(3, "base", "P"))
        self.assertFalse(d.work(3, "base", "P")["reviews"])
        self.assertEqual(2, len(conflicts(d)))

    def test_review_on_opening_tick_does_not_split_on_unrelated_write(self):
        d = self.d
        original = start(d)
        ref = review(d, 1)
        revision = d.state(q("door", "revision"), 1, {"finish": "pine"}, after=original)
        self.assertEqual((ref,), d.work(1, "base", "P")["review_ties"][FAMILY])
        d.state(q("window", 3), 3, {"finish": "oak"})
        story, = conflicts(d)
        self.assertEqual((revision,), story["begin"]["records"])
        self.assertEqual((ref,), story["begin"]["prior_reviews"])
        self.assertNotIn("review_ties", d.work(3, "base", "P"))
        self.assertFalse(d.work(3, "base", "P")["reviews"])

    def test_every_possible_first_alignment_keeps_its_exact_carrier(self):
        d = self.d
        start(d)
        candidates = {}
        for tick in (2, 4, 6):
            for color in ("oak", "steel"):
                ref = d.state(q("door", f"{tick}-{color}"), tick, {"finish": color})
                if color == "steel":
                    candidates[tick] = (Selector(ref, "finish"),)
            self.assertEqual("ambiguous", d.work(tick, "base", "P")["findings"][FAMILY][0])
            d.state(q("window", tick), tick + 1, {"finish": "steel"})
        aligned = issue(d, 8, "steel")
        candidates[8] = (Selector(aligned, "finish"),)
        possible = {
            next(t for t, color in zip((2, 4, 6, 8), (*winners, "steel")) if color == "steel")
            for winners in product(("oak", "steel"), repeat=3)
        }
        period, = conflicts(d)
        self.assertEqual(tuple(sorted(possible)), period["end"]["candidates"])
        self.assertEqual(candidates, period["end"]["candidate_origins"])

    def test_one_owner_for_two_supports_and_one_cancellation(self):
        d = self.d
        start(d, "A")
        decision = d.direct(q("P", 2, "owner"), 2, "A")
        unit, = d.outstanding(2, "P")
        grant = d.support(q("grant", 3, "owner"), 3, "P", unit)
        self.assertEqual({unit: {decision, grant}}, d.outstanding(3, "P"))
        self.assertEqual({DIRECTED}, d.work(3, "option", "P", "A")["addresses"][FAMILY])
        d.cancel(q("cancel", 4), 4, decision)
        self.assertEqual({unit: {grant}}, d.outstanding(4, "P"))
        self.assertEqual({DIRECTED}, d.work(4, "option", "P", "A")["addresses"][FAMILY])
        self.assertEqual([DIRECTED], [p["address"] for p in conflicts(d) if p["end"] is None])
        self.assertTrue({Selector(grant), Selector(decision)} <= set(conflicts(d)[-1]["evidence"]))

    def test_return_after_cancellation_links_both_predecessors(self):
        d = self.d
        start(d, "A")
        decision = d.direct(q("P", 2, "owner"), 2, "A")
        cancel = d.cancel(q("cancel", 3, "chair"), 3, decision)
        first, directed, resumed = conflicts(d)
        self.assertEqual([OPTION, DIRECTED, OPTION], [p["address"] for p in (first, directed, resumed)])
        self.assertEqual(dict(at=3, cause="withdrawal", records=(cancel,)), resumed["begin"])
        self.assertCountEqual(((OPTION, 1), (DIRECTED, 2)), resumed["related"])
        self.assertEqual((cancel,), directed["end"]["records"])


@unittest.skipUnless(os.environ.get("ATTEDRA_DSN"), "requires a disposable PostgreSQL database")
class PersistentReview(unittest.TestCase):
    def test_review_successor_after_reopen_and_restore(self):
        import psycopg
        from attedra_ref.native import NativeSession
        from attedra_ref.native_archive import export_archive, restore_archive
        from attedra_ref.scratch import scratch_store

        def fresh():
            return self.enterContext(scratch_store(os.environ["ATTEDRA_DSN"], native=True))

        db, copy = fresh(), fresh()
        with psycopg.connect(db) as conn:
            s = NativeSession(conn)
            start(s)
            ref = review(s, 2)
            saved = deepcopy(s.exact(ref))
        with psycopg.connect(db) as conn:
            issue(NativeSession(conn), 3, "pine")
            archive, checksum = export_archive(conn)
        with psycopg.connect(copy) as conn:
            restore_archive(conn, archive, trusted_sha256=checksum)
        for dsn in (db, copy):
            with psycopg.connect(dsn) as conn:
                s = NativeSession(conn)
                self.assertEqual((archive, checksum), export_archive(conn))
                self.assertEqual(saved, s.exact(ref))
                self.assertEqual((ref,), s.work(2, "base", "P")["reviews"][FAMILY])
                self.assertFalse(s.work(3, "base", "P")["reviews"])
                self.assertEqual(s.history("P"), s.recorded_history("P")["direct"])
                old, new = conflicts(s)
                self.assertEqual(3, old["superseded"]["at"])
                self.assertEqual(((BASE, 1),), new["related"])
                self.assertFalse(any(s.audit().values()))
