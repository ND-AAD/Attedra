"""Review the carried comparison actually seen, independently of direct work."""

from copy import deepcopy
import os
import unittest

from attedra_ref.chain_history import incremental, periods, report
from attedra_ref.chains import as_ref
from attedra_ref.design import Design, Selector
from attedra_ref.errors import WriteError
from attedra_ref.native_codec import pack, unpack
from test_chain_history import carry, item, q

FAMILY = ("door", "seal", "schedule", "spec")
REVIEW = q("conflict", 2, "chair")


def issue(d, line=None, owner="spec"):
    d.connection(q("door", 0, "register"), 0, "P", "door")
    d.declare(q("A", 0), 0, "P", "layout")
    d.state(q("rule", 1), 1, carry("room", "requires", "seal"))
    d.state(q("door", 1, "plan"), 1, {"room": item("old")})
    d.state(q("door", 1, "schedule", line), 1, {"seal": False})
    d.state(q("old", 1, owner), 1, {"requires": True})


class ChainReview(unittest.TestCase):
    def setUp(self):
        self.d = Design()
        issue(self.d)

    def tearDown(self):
        cuts = {}
        rows = incremental(
            self.d, "P", save=lambda t, prefix: cuts.update({t: pack(prefix)})
        )
        self.assertEqual(rows, periods(self.d, "P", method="sql"))
        for tick, cut in cuts.items():
            with self.subTest(restart_after=tick):
                seed = unpack(cut)
                self.assertEqual(
                    rows, incremental(self.d, "P", seed=seed, start=tick + 1)
                )
                self.assertEqual(seed, unpack(cut))

    def test_freeze_local_proof_and_separate_detection_from_review(self):
        d = self.d
        (finding,) = report(d, "P", 2)["findings"]
        self.assertEqual(REVIEW, d.review(REVIEW, 2, "P", finding["family"]))
        event = d.exact(REVIEW)
        self.assertEqual(1, event.data["begin"])
        self.assertEqual("chair", event.ref.source)
        detection = event.data["detection"]
        self.assertEqual("detect", detection["@action"])
        self.assertEqual("attedra_ref.chain_history", detection["@x-generated-by"])
        self.assertEqual(2, detection["@frame"]["cutoff"])
        self.assertEqual([finding], detection["@chain"]["findings"])
        self.assertCountEqual(finding["basis"], detection["@basis"])
        self.assertEqual([finding], event.data["basis"])
        self.assertEqual({}, d.work(2, "base", "P")["reviews"])
        self.assertFalse(
            periods(d, "P", interpretation="ordinal", version="1")[0].get("reviews")
        )
        event.data["basis"].clear()
        self.assertEqual([finding], d.exact(REVIEW).data["basis"])

    def test_fresh_agent_sees_only_the_applicable_inherited_review(self):
        from test_agent import CoordinationAgent, inspect, report as agent_report

        def inherited(at):
            agent = CoordinationAgent(self.d, project="P", at=at)
            (finding,) = agent_report(agent, frame="option:A")["data"]["findings"]
            work = inspect(agent, finding["handle"], "work")["data"]
            return [row["ref"] for row in work["reviews"]]

        self.d.review(REVIEW, 2, "P", FAMILY)
        self.assertEqual([as_ref(Selector(REVIEW))], inherited(2))
        self.d.state(q("old", 3, "spec"), 3, {"requires": 1})
        self.assertEqual([], inherited(3))

    def test_route_support_and_changed_endpoints(self):
        d = self.d
        d.review(REVIEW, 2, "P", FAMILY)
        saved = d.exact(REVIEW)
        d.state(q("door", 3, "plan"), 3, {"room": [item("old"), item("old")]})
        (period,) = periods(d, "P")
        self.assertEqual((REVIEW,), period["reviews"])
        self.assertEqual("support", period["changes"][-1]["cause"])
        d.state(q("new", 4, "spec"), 4, {"requires": True})
        carrier = d.state(q("door", 5, "plan"), 5, {"room": item("new")})
        prior, current = periods(d, "P")
        self.assertIsNone(prior["end"])
        self.assertEqual((REVIEW,), prior["superseded"]["prior_reviews"])
        self.assertEqual((carrier,), current["begin"]["records"])
        self.assertEqual(((("base", None), 1),), current["related"])
        self.assertFalse(current.get("reviews"))
        self.assertEqual("ends", current["changes"][0]["cause"])
        self.assertEqual(REVIEW, d.review(REVIEW, 2, "P", FAMILY))
        self.assertEqual(saved, d.exact(REVIEW))
        second = d.review(q("new-conflict", 6, "chair"), 6, "P", FAMILY)
        d.state(q("door", 7, "plan2"), 7, {"room": item("new")})
        d.state(q("new", 8, "spec"), 8, {"requires": False})
        prior, current = periods(d, "P")
        self.assertEqual((second,), current["reviews"])
        self.assertEqual("support", current["changes"][-1]["cause"])
        self.assertEqual(prior["end"], current["end"])
        self.assertEqual("alignment", current["end"]["cause"])

    def test_identical_reissue_rebinds_current_proof_only(self):
        d = self.d
        d.review(REVIEW, 2, "P", FAMILY)
        latest = d.state(q("old", 3, "spec"), 3, {"requires": True})
        second = d.review(q("conflict", 4, "chair"), 4, "P", FAMILY)
        carried = as_ref(Selector(latest, "requires"))
        self.assertIn(carried, d.exact(second).data["detection"]["@basis"])
        self.assertNotIn(carried, d.exact(REVIEW).data["detection"]["@basis"])
        (row,) = periods(d, "P")
        self.assertEqual((REVIEW, second), row["reviews"])
        self.assertEqual(1, len(row["changes"]))

    def test_correction_reconstructs_without_rewriting_admission(self):
        d = self.d
        d.review(REVIEW, 2, "P", FAMILY)
        saved = d.exact(REVIEW)
        fix = d.correct(
            q("old", 3, "editor"), 3, q("old", 1, "spec"), values={"requires": 1}
        )
        prior, current = periods(d, "P")
        self.assertEqual((REVIEW,), prior["superseded"]["prior_reviews"])
        self.assertFalse(current.get("reviews"))
        self.assertEqual(saved, d.exact(REVIEW))
        later = d.review(q("new-conflict", 4, "chair"), 4, "P", FAMILY)
        self.assertIn(as_ref(Selector(fix)), d.exact(later).data["detection"]["@basis"])

    def test_same_source_keeps_two_distinct_grounds(self):
        self.d = Design()
        issue(self.d, owner="schedule")
        duplicate = ("door", "seal", "schedule", "schedule")
        self.d.review(REVIEW, 2, "P", duplicate)
        story = self.d.exact(REVIEW).data["detection"]["@story"]
        self.assertEqual([item("schedule"), item("schedule")], story["sources"])
        self.assertEqual((REVIEW,), periods(self.d, "P")[0]["reviews"])

    def test_same_tick_revision_cannot_inherit_a_review(self):
        d = self.d
        d.review(REVIEW, 2, "P", FAMILY)
        d.state(q("old", 2, "spec"), 2, {"requires": 1})
        prior, current = periods(d, "P")
        self.assertEqual((REVIEW,), prior["superseded"]["tied"])
        self.assertFalse(current.get("reviews"))
        self.assertEqual(2, current["begin"]["at"])
        replacement = d.review(q("new-conflict", 2, "chair"), 2, "P", FAMILY)
        self.assertEqual((replacement,), periods(d, "P")[-1]["reviews"])

    def test_opening_tick_review_and_correction_share_one_period(self):
        d = self.d
        first = d.review(q("opening", 1, "chair"), 1, "P", FAMILY)
        d.correct(q("old", 3, "editor"), 3, q("old", 1, "spec"), values={"requires": 1})
        (row,) = periods(d, "P")
        self.assertEqual((first,), row["begin"]["prior_reviews"])
        self.assertFalse(row.get("reviews"))
        self.assertNotIn("superseded", row)

    def test_mixed_family_reviews_are_not_interchangeable(self):
        d = self.d
        d.state(q("door", 2, "spec"), 2, {"seal": True})
        direct = d.review(REVIEW, 2, "P", FAMILY)
        proof = report(d, "P", 3)["findings"]
        self.assertEqual(len(proof), 2)
        reviewed = d.review(
            q("conflict", 3, "chair"), 3, "P", FAMILY, expected_basis=proof
        )
        self.assertEqual((direct,), d.work(3, "base", "P")["reviews"][FAMILY])
        self.assertEqual((reviewed,), periods(d, "P")[0]["reviews"])
        self.assertEqual(proof, d.exact(reviewed).data["basis"])
        with self.assertRaisesRegex(WriteError, "occupied"):
            d.review(REVIEW, 2, "P", FAMILY, derived=True)

    def test_stale_or_partial_proof_cannot_be_approved(self):
        d = self.d
        findings = report(d, "P", 2)["findings"]
        forged = deepcopy(findings)
        forged[0]["support"].clear()
        with self.assertRaisesRegex(WriteError, "stale_basis"):
            d.review(REVIEW, 2, "P", FAMILY, expected_basis=forged)
        d.state(q("door", 2, "other-plan"), 2, {"room": item("old")})
        with self.assertRaisesRegex(WriteError, "stale_basis"):
            d.review(REVIEW, 2, "P", FAMILY, expected_basis=findings)
        with self.assertRaisesRegex(WriteError, "not_found"):
            d.exact(REVIEW)
        with self.assertRaisesRegex(WriteError, "invalid_target"):
            d.review(REVIEW, 2, "P", FAMILY, derived=False)

    def test_inherited_or_ambiguous_proof_is_ineligible(self):
        d = self.d
        option_review = q("story", 2, "chair", d.work_address("P", "option", "A"))
        with self.assertRaisesRegex(WriteError, "invalid_target"):
            d.review(option_review, 2, "P", FAMILY, mode="option", option="A")
        d.state(q("old", "same-time", "spec"), 1, {"requires": False})
        with self.assertRaisesRegex(WriteError, "invalid_target"):
            d.review(REVIEW, 2, "P", FAMILY)

    def test_handover_cites_the_predecessor_without_transferring_review(self):
        self.d = d = Design()
        issue(d, line="A")
        d.direct(q("P", 3, "minutes"), 3, "A")
        ref = q("option-conflict", 2, "chair", d.work_address("P", "option", "A"))
        d.review(ref, 2, "P", FAMILY, mode="option", option="A")
        prior, current = periods(d, "P")
        self.assertEqual((ref,), prior["reviews"])
        self.assertEqual("handed_over", prior["end"]["cause"])
        self.assertEqual(((("option", "A"), 1),), current["related"])
        self.assertFalse(current.get("reviews"))

    @unittest.skipUnless(
        os.environ.get("ATTEDRA_DSN"), "requires disposable PostgreSQL"
    )
    def test_restore_replays_frozen_proof_before_later_backfill(self):
        import psycopg
        from attedra_ref.native import NativeSession
        from attedra_ref.native_archive import export_archive, restore_archive
        from attedra_ref.scratch import scratch_store

        def database():
            return self.enterContext(
                scratch_store(os.environ["ATTEDRA_DSN"], native=True)
            )

        dsn = database()
        with psycopg.connect(dsn) as conn:
            s = NativeSession(conn)
            with s.batch():
                issue(s)
            proof = s.chain_report("P", 2)["findings"]
            s.review(REVIEW, 2, "P", FAMILY, expected_basis=proof)
            record = s.record(REVIEW)
            self.assertEqual("0.3.0", record["origin_format"])
            self.assertEqual(record["values"]["@basis"], s.reviewed_basis(REVIEW))
            self.assertEqual(
                proof, record["values"]["@x-detection"]["@chain"]["findings"]
            )
            s.state(q("old", 2, "spec"), 2, {"requires": 1})
            prior, current = s.recorded_history("P")["chains"]
            self.assertEqual((REVIEW,), prior["superseded"]["prior_reviews"])
            self.assertFalse(current.get("reviews"))
            self.assertFalse(any(s.audit().values()))
            archive, checksum = export_archive(conn)
        with psycopg.connect(database()) as conn:
            restore_archive(conn, archive, trusted_sha256=checksum)
            s = NativeSession(conn)
            self.assertEqual(record, s.record(REVIEW))
            self.assertEqual(proof, s.exact(REVIEW).data["basis"])
            self.assertEqual(s.chain_history("P"), s.recorded_history("P")["chains"])
            self.assertEqual((archive, checksum), export_archive(conn))
            self.assertFalse(any(s.audit().values()))
