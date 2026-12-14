"""§14.6.3–4. Unit evidence belongs to the issue that supplied the value."""

import unittest

from attedra_ref import chain_history
from attedra_ref.chains import ChainEngine, Graph, _candidates, as_ref
from attedra_ref.design import Field, Selector

from test_chains import limits, ordered, q


FRAME = ordered("duration-minutes", "1")
MINIMUM = [("at_least", {"amount": 1, "unit": "h"})]
FIRST = q("schedule", "schedule")
HEADER = Field("schedule", "schedule", "duration_unit")


def trace(d, at=3, **options):
    return ChainEngine(
        d.read(at, **options), frame=FRAME, **d.chain_order(at)
    ).chain_trace("d", "rating")


def comparison(d, at=3, **options):
    (row,) = trace(d, at, **options)["comparisons"]
    return row


class DurationEvidence(unittest.TestCase):
    def test_sparse_reissue_preserves_heading_until_the_value_is_reissued(self):
        d = limits(MINIMUM, 45, "min")
        later = q("schedule", "schedule", "i2")
        d.state(later, 2, {"duration_unit": "h"})
        self.assertEqual("h", d.read(2)[HEADER][0].value)
        old = d.read(2)
        # A reader that compiles one resolved candidate separately must
        # still receive the heading outside the selected path.
        (candidate,) = _candidates(old.copy(), **d.chain_order(2))
        focused = Graph(candidate, None, FRAME, "queue").report("rating", ["d"])
        self.assertEqual(-15, focused["findings"][0]["comparison"]["difference"])
        for method in ("queue", "sql"):
            engine = ChainEngine(d.read(1), frame=FRAME, method=method)
            engine.update(old.copy())
            (row,) = engine.chain_trace("d", "rating")["comparisons"]
            self.assertEqual(-15, row["comparison"]["difference"])
            self.assertEqual([as_ref(Selector(FIRST, HEADER.prop))], row["headers"])
            self.assertIn(row["headers"][0], row["basis"])
            self.assertNotIn(as_ref(Selector(later, HEADER.prop)), row["basis"])
        d.state(q("d", "schedule", "i2"), 2, {"rating": 45})
        row = comparison(d)
        self.assertEqual("match", row["kind"])
        self.assertEqual([as_ref(Selector(later, HEADER.prop))], row["headers"])
        self.assertEqual(
            "below", ChainEngine(old, frame=FRAME).chain_report()["findings"][0]["kind"]
        )

    def test_correction_rechecks_the_supplying_heading_and_cites_it(self):
        d = limits(MINIMUM, 45, "min")
        d.state(q("schedule", "schedule", "i2"), 2, {"duration_unit": "min"})
        fix = d.correct(
            q("correction", "author"), 3, FIRST, values={"duration_unit": "h"}
        )
        row = comparison(d, 2)
        self.assertEqual("match", row["kind"])
        self.assertIn(as_ref(Selector(fix)), row["basis"])
        self.assertIn(as_ref(Selector(FIRST, HEADER.prop)), row["basis"])
        d.correct(q("erroneous", "author"), 4, FIRST, erroneous=True)
        self.assertEqual("limited", comparison(d, 2)["kind"])

    def test_withdrawn_heading_cannot_be_revived_by_another_issue(self):
        d = limits(MINIMUM, 45, "min")
        d.withdraw(q("remove", "author"), 2, Selector(FIRST, HEADER.prop))
        d.state(q("schedule", "schedule", "i3"), 3, {"duration_unit": "h"})
        self.assertEqual("below", comparison(d, 1)["kind"])
        self.assertEqual("limited", comparison(d, 3)["kind"])

    def test_tied_numbers_retain_distinct_possible_units(self):
        d = limits(MINIMUM, 45, "min")
        d.state(q("schedule", "schedule", "other"), 1, {"duration_unit": "h"})
        d.state(q("d", "schedule", "other"), 1, {"rating": 45})
        d.state(q("schedule", "schedule", "i2"), 2, {"duration_unit": "h"})
        result = trace(d)
        self.assertEqual(2, result["coverage"]["candidates"])
        self.assertFalse(result["findings"])
        (outcome,) = [v for v in result["ambiguous"] if v["collection"] == "findings"]
        self.assertIn(None, outcome["candidates"])
        (below,) = [v for v in outcome["candidates"] if v]
        self.assertEqual(-15, below["comparison"]["difference"])
        self.assertEqual([as_ref(Selector(FIRST, HEADER.prop))], below["headers"])

    def test_directed_value_uses_the_proposers_own_issue(self):
        d = limits(MINIMUM, None)
        d.declare(q("A", "owner"), 0, "P", "group")
        d.state(q("d", "author", "study", "A"), 1, {"rating": 45})
        heading = d.state(q("author", "author", "study"), 1, {"duration_unit": "min"})
        d.state(q("schedule", "schedule", "study"), 1, {"duration_unit": "h"})
        decision = d.direct(
            q("P", "board"), 2, "A", by={Field("d", "author", "rating"): "schedule"}
        )
        result = chain_history.report(
            d, "P", 2, "directed", interpretation="duration-minutes", version="1"
        )
        (row,) = result["findings"]
        self.assertEqual(-15, row["comparison"]["difference"])
        self.assertEqual([as_ref(Selector(heading, HEADER.prop))], row["headers"])
        self.assertIn(as_ref(Selector(decision)), row["basis"])

    def test_incompatible_dimensions_withhold_normalization_advice(self):
        for d in (
            limits(MINIMUM, {"amount": 45, "unit": "mm"}),
            limits(MINIMUM, 45, "kg"),
            limits([("at_least", {"amount": 1, "unit": "m²"})], 45),
        ):
            row = comparison(d)
            self.assertEqual("not_comparable", row["comparison"]["limitation"])
            self.assertNotIn("code", row["comparison"])
            self.assertTrue(row["basis"])

    def test_missing_or_unrecognized_unit_keeps_investigation_possible(self):
        for heading in (None, "sec", "uncertain"):
            row = comparison(limits(MINIMUM, 45, heading))
            self.assertEqual("not_comparable", row["comparison"]["limitation"])
            self.assertEqual(
                "normalization_review_suggested", row["comparison"]["code"]
            )
