"""Additional decision histories for order, evidence and connection scope."""

import unittest

from attedra_ref.design import Design, Field, Quad, Selector
from attedra_ref.errors import WriteError


def q(context, line=None):
    return Quad("door", context, "sheet", line)


def minutes(subject, context):
    return Quad(subject, context, "minutes", None)


class DecisionBoundaries(unittest.TestCase):
    def setUp(self):
        self.d = Design()
        self.d.declare(minutes("A", "open"), 0, "P", "A")

    def test_connection_state_uses_issued_ancestors_and_checks_replay_first(self):
        d = self.d
        d.declare(minutes("B", "open"), 0, "P", "B", parents=["A"])
        pair = "P", "door"
        initial = d.connection(q("link", "A"), 2, *pair)
        for line, tick in ((None, 4), ("B", 1)):
            with self.assertRaisesRegex(WriteError, "10.2.8"):
                d.connection(q("drop", line), tick, *pair, False)
        with self.assertRaisesRegex(WriteError, "ambiguous_connection"):
            d.connection(q("drop", "B"), 2, *pair, False)
        drop = d.connection(q("drop", "B"), 2, *pair, False, after=initial)
        self.assertEqual(drop, d.connection(drop, 2, *pair, False, after=initial))
        with self.assertRaisesRegex(WriteError, "10.2.8"):
            d.connection(q("duplicate", "B"), 3, *pair, False)
        self.assertTrue(d._connection_state(q("probe", "A"), 3, *pair))
        self.assertFalse(d._connection_state(q("probe", "B"), 3, *pair))
        d.connection(q("restore", "B"), 4, *pair)
        self.assertTrue(d._connection_state(q("probe", "B"), 5, *pair))

    def test_unordered_removal_and_restoration_stay_uncertain(self):
        d = self.d
        d.state(q("remove", "A"), 1, None)
        d.state(q("restore", "A"), 2, {"finish": "oak"})
        d.direct(minutes("P", "adopt"), 3, "A")
        d.state(q("remove"), 4, None)
        d.state(q("restore"), 4, {"finish": "oak"})
        self.assertEqual("ambiguous", d.standing("A", 4))
        self.assertEqual([{"at": 4, "reason": "unordered_control"}],
                         d.transition_check("P")["unverified"])

    def test_ordered_restoration_allows_a_new_removal_duty(self):
        d = self.d
        removal = d.state(q("remove"), 1, None)
        d.state(q("restore"), 1, {"finish": "oak"}, after=removal)
        d.state(q("new", "A"), 2, None)
        self.assertEqual({Field("door", "sheet")}, set(d.difference("A", 3)))

    def test_withdrawing_one_unordered_issue_cannot_hide_the_other(self):
        d = self.d
        older = d.state(q("one"), 1, {"finish": "oak"})
        rival = d.state(q("two"), 1, {"finish": "pine"})
        act = d.withdraw(q("withdraw"), 2, Selector(older, "finish"))
        candidates = d.read(2)[Field("door", "sheet", "finish")]
        self.assertEqual({"withdrawn": {Selector(act)}, "stated": {Selector(rival, "finish")}},
                         {p.state: p.origins for p in candidates})

    def test_withdrawal_end_ignores_a_superseded_target_and_an_unrelated_decision(self):
        d = self.d
        d.state(Quad("door", "one", "spec", None), 1, {"finish": "pine"})
        old = d.state(q("first"), 1, {"finish": "oak"})
        current = d.state(q("second"), 2, {"finish": "steel"})
        d.withdraw(q("stale"), 3, Selector(old, "finish"))
        active = d.withdraw(q("current"), 3, Selector(current, "finish"))
        d.direct(minutes("P", "empty"), 3, "A")
        story, = d.history("P", mode="base")
        self.assertEqual({"at": 3, "cause": "withdrawal", "records": (active,)}, story["end"])

    def test_correction_cannot_erase_the_frozen_basis_during_capture(self):
        d = self.d
        d.state(Quad("door", "one", "spec", None), 1, {"finish": "pine"})
        proposal = d.state(q("local", "A"), 2, {"finish": "oak"})
        d.direct(minutes("P", "adopt"), 3, "A")
        d.correct(minutes("P", "correction"), 4, proposal, erroneous=True)
        d.state(q("issued"), 5, {"finish": "oak"})
        period, = d.history("P", mode="directed")
        self.assertEqual("handed_over", period["end"]["cause"])
        self.assertIn(Selector(proposal, "finish"), period["evidence"])

    def test_uncertain_prior_period_does_not_prevent_a_later_cancellation(self):
        d = self.d
        d.state(Quad("door", "one", "spec", None), 1, {"finish": "pine"})
        d.state(q("local", "A"), 2, {"finish": "oak"})
        decision = d.direct(minutes("P", "adopt"), 3, "A")
        unit, = d.outstanding(3, "P")
        d.release(minutes("P", "release"), 4, unit)
        d.state(q("issued"), 4, {"finish": "oak"})
        d.cancel(minutes("P", "cancel"), 5, decision)
        self.assertEqual({"differences": [], "unverified": [{"at": 4, "reason": "unordered_control"}]},
                         d.transition_check("P"))
