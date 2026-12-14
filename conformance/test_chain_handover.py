"""Ownership of chain disagreements under §13.6, including resumed histories."""

import os
import unittest

from attedra_ref.agent import CoordinationAgent
from attedra_ref.agent_protocol import digest
from attedra_ref.chain_history import incremental, periods, report
from attedra_ref.chains import as_ref
from attedra_ref.design import Selector
from attedra_ref.native_codec import pack, unpack
from test_agent import inspect, report as agent_report
from test_chain_history import carry, initial, item, q


def proposal(*, only_seal=False):
    design = initial()
    design.state(q("old", 1, "spec"), 1, {"requires": False})
    values = {"seal": True} if only_seal else {"seal": True, "finish": "oak"}
    original = design.state(q("door", 2, "schedule", "A"), 2, values)
    return design, Selector(original, "seal")


def work(design, at, frame, stories=()):
    agent = CoordinationAgent(design, at=at, stories=stories)
    finding, = agent_report(agent, "property:seal", frame)["data"]["findings"]
    return inspect(agent, finding["handle"], "work")["data"]


def open_owners(result):
    return [p["address"] for p in result if p["end"] is None]


class ChainHandover(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("ATTEDRA_DSN"), "requires a disposable PostgreSQL database")
    def test_handover_preserves_one_owner_across_database_and_archive(self):
        import psycopg
        from attedra_ref.native import NativeSession
        from attedra_ref.native_archive import export_archive, restore_archive
        from attedra_ref.scratch import scratch_store

        def database():
            return self.enterContext(scratch_store(os.environ["ATTEDRA_DSN"], native=True))

        dsn = database()
        with psycopg.connect(dsn) as conn:
            s = NativeSession(conn)
            with s.batch():
                s.connection(q("door", 0), 0, "P", "door")
                s.declare(q("A", 0), 0, "P", "layout")
                s.state(q("rule", 1), 1, carry("room", "requires", "seal"))
                s.state(q("door", 1, "plan"), 1, {"room": item("old")})
                s.state(q("old", 1, "spec"), 1, {"requires": False})
                s.state(q("door", 2, "schedule", "A"), 2, {"seal": True})
            self.assertEqual([("option", "A")], open_owners(s.recorded_history("P")["chains"]))
            s.direct(q("P", 3, "minutes"), 3, "A")
            self.assertEqual([("directed", "P")], open_owners(s.recorded_history("P")["chains"]))
        with psycopg.connect(dsn) as conn:
            s = NativeSession(conn)
            s.state(q("door", 4, "schedule"), 4, {"seal": True})
            expected = s.chain_history("P", method="sql")
            self.assertEqual([("base", None)], open_owners(expected))
            self.assertEqual(["handed_over", "handed_over"], [p["end"]["cause"] for p in expected if p["end"]])
            archive, checksum = export_archive(conn)
        with psycopg.connect(database()) as conn:
            restore_archive(conn, archive, trusted_sha256=checksum)
            restored = NativeSession(conn)
            self.assertEqual(expected, restored.recorded_history("P")["chains"])
            self.assertEqual(expected, restored.chain_history("P"))
            self.assertFalse(any(restored.audit().values()))

    def check_history(self, design):
        """Compare both evaluators and resume at every event boundary."""
        saved = {}
        history = incremental(
            design, "P", save=lambda tick, rows: saved.update({tick: unpack(pack(rows))})
        )
        self.assertEqual(history, periods(design, "P", method="sql"))
        for tick, prefix in saved.items():
            with self.subTest(resume=tick):
                self.assertEqual(history, incremental(design, "P", start=tick + 1, seed=prefix))
        return history

    def test_handover_on_adoption_and_capture_preserves_the_original_proof(self):
        d, origin = proposal()
        before, = periods(d, "P")
        decision = d.direct(q("P", 3, "minutes"), 3, "A")
        self.assertEqual([("directed", "P")], open_owners(periods(d, "P")))
        self.assertEqual(
            [["directed", "P"]], open_owners(work(d, 3, "option:A")["periods"])
        )
        capture = d.state(q("door", 4, "schedule"), 4, {"seal": True})
        local, directed, issued = self.check_history(d)
        self.assertEqual(
            [("option", "A"), ("directed", "P"), ("base", None)],
            [p["address"] for p in (local, directed, issued)],
        )
        for older, newer, at, witness in (
            (local, directed, 3, decision), (directed, issued, 4, capture)
        ):
            self.assertEqual(dict(at=at, cause="handed_over", records=(witness,)), older["end"])
            self.assertEqual((at, (witness,)), (newer["begin"]["at"], newer["begin"]["records"]))
            self.assertEqual(((older["address"], older["begin"]["at"]),), newer["related"])
        self.assertEqual(before["changes"], local["changes"])
        self.assertIn(as_ref(origin), directed["changes"][0]["findings"][0]["basis"])
        self.assertIn(as_ref(Selector(decision)), directed["changes"][0]["findings"][0]["basis"])
        self.assertIsNone(issued["end"])

    def test_backfilled_same_text_does_not_hand_over_a_different_carrier(self):
        d, origin = proposal()
        decision = d.direct(q("P", 4, "minutes"), 4, "A")
        reissue = d.state(q("door", 3, "schedule", "A"), 3, {"seal": True})
        self.assertTrue(d.drift(decision))
        before, = report(d, "P", 3, mode="option", option="A")["findings"]
        self.assertIn(as_ref(Selector(reissue, "seal")), before["basis"])
        old, directed = self.check_history(d)
        self.assertEqual("carry_ended", old["end"]["cause"])
        self.assertFalse(directed.get("related"))
        self.assertIn(as_ref(origin), directed["changes"][0]["findings"][0]["basis"])
        self.assertEqual([("directed", "P")], open_owners((old, directed)))

    def test_sub_option_takes_exact_carrier_or_leaves_a_clearing(self):
        for part in ("0", "Z"):
            with self.subTest(part=part):
                d, origin = proposal()
                d.declare(q(part, 3), 3, "P", source="A", takes=[origin])
                self.assertEqual([("option", "A")], open_owners(periods(d, "P")))
                self.assertEqual(
                    [["option", "A"]], open_owners(work(d, 3, "option:" + part)["periods"])
                )
                change = d.consider(q(part, 4), 4, [Selector(origin.ref, "finish")])
                source, clearing = self.check_history(d)
                self.assertIsNone(source["end"])
                self.assertEqual("chain_clearing", clearing["kind"])
                self.assertEqual(("option", part), clearing["address"])
                self.assertEqual((change,), clearing["begin"]["records"])
                self.assertIn(as_ref(origin), clearing["affected"][0]["basis"])

    def test_identical_reissue_does_not_transfer_the_historical_review(self):
        d, origin = proposal()
        d.declare(q("part", 3), 3, "P", source="A", takes=[origin])
        prior, = report(d, "P", 3, mode="option", option="A")["findings"]
        reviews = [
            dict(
                family=prior["family"], at=3, address=dict(mode="option", project="P", option="A"),
                proof_digest=digest(prior), review="source review",
            )
        ]
        self.assertTrue(work(d, 3, "option:A", reviews)["stories"][0]["matches_current_proof"])
        decision = d.direct(q("P", 4, "minutes"), 4, "part")
        self.assertEqual([], work(d, 4, "directed", reviews)["stories"])
        replacement = d.state(q("door", 5, "schedule", "A"), 5, {"seal": True})
        self.assertEqual({origin}, d.adoption(decision, 5)["stale"])
        old, directed, new = self.check_history(d)
        self.assertEqual("handed_over", old["end"]["cause"])
        self.assertIn(as_ref(origin), directed["changes"][0]["findings"][0]["basis"])
        self.assertEqual((replacement,), new["begin"]["records"])
        self.assertEqual(5, new["begin"]["at"])
        selected = work(d, 5, "option:part", reviews)
        self.assertEqual([["directed", "P"]], open_owners(selected["periods"]))
        self.assertEqual([], selected["stories"])
        current = work(d, 5, "option:A", reviews)
        self.assertEqual([["option", "A"]], open_owners(current["periods"]))
        original, = current["stories"]
        self.assertEqual("source review", original["review"])
        self.assertFalse(original["matches_current_proof"])

    def test_sub_option_uses_current_source_issue_without_rewriting_the_detection(self):
        d, origin = proposal()
        reissue = d.state(q("door", 3, "schedule", "A"), 3, {"seal": True})
        d.declare(q("part", 4), 4, "P", source="A", takes=[Selector(reissue, "seal")])
        source, = self.check_history(d)
        detection, = source["changes"]
        self.assertIn(as_ref(origin), detection["findings"][0]["basis"])
        self.assertEqual(
            [["option", "A"]], open_owners(work(d, 4, "option:part")["periods"])
        )

    def test_final_sub_option_hands_over_the_last_actual_carrier_on_resolution(self):
        d, origin = proposal(only_seal=True)
        reissue = d.state(q("door", 3, "schedule", "A"), 3, {"seal": True})
        selected = Selector(reissue, "seal")
        d.declare(q("part", 4), 4, "P", source="A", takes=[selected])
        decision = d.direct(q("P", 5, "minutes"), 5, "part")
        self.assertEqual("resolved", d.standing("A", 5))
        source, directed = self.check_history(d)
        self.assertEqual([("directed", "P")], open_owners((source, directed)))
        self.assertEqual(dict(at=5, cause="handed_over", records=(decision,)), source["end"])
        self.assertEqual(((("option", "A"), 2),), directed["related"])
        detection, = source["changes"]
        self.assertIn(as_ref(origin), detection["findings"][0]["basis"])
        self.assertIn(as_ref(selected), directed["changes"][0]["findings"][0]["basis"])

    def test_final_sub_option_does_not_transfer_when_other_carrier_changes(self):
        d, origin = proposal(only_seal=True)
        d.declare(q("part", 3), 3, "P", source="A", takes=[origin])
        decision = d.direct(q("P", 4, "minutes"), 4, "part")
        other = d.state(q("old", 4, "spec"), 4, {"requires": False})
        source, directed = self.check_history(d)
        self.assertEqual(dict(at=4, cause="resolved", records=(decision,)), source["end"])
        self.assertFalse(directed.get("related"))
        self.assertIn(as_ref(Selector(other, "requires")), directed["changes"][0]["findings"][0]["basis"])
