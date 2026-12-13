"""Interactions between issue ordering, scoped uncertainty and historical proof."""

import unittest

from attedra_ref.chain_history import incremental, periods, report
from attedra_ref.design import Design, Quad, Selector


def q(item, source, context="1"):
    return Quad(item, str(context), source, None)


def ref(item):
    return {"@ref": "item", "id": item}


def mapping(scope="P", direction="referrer", along="detail", output="seal"):
    return {
        "carry": {
            "@carry": {
                "scope": ref(scope),
                "along": along,
                "toward": direction,
                "pairs": [["seal", output, "equal"]],
            }
        }
    }


def project():
    d = Design(maintain=False)
    d.connection(q("entry", "register"), 0, "P", "door")
    d.state(q("mapping", "notes"), 1, mapping())
    d.state(q("door", "schedule"), 1, {"detail": ref("X")})
    return d


class ChainInteractions(unittest.TestCase):
    def test_sibling_order_resolves_values_and_equal_carriers(self):
        for first in (True, False):
            d = project()
            d.state(q("X", "plan", "A"), 2, {"seal": first})
            earlier = d.state(q("door", "plan", "A"), 2, {"seal": False})
            d.state(q("X", "plan", "B"), 2, {"seal": True})
            d.state(q("door", "plan", "B"), 2, {"seal": False}, after=earlier)
            for method in ("queue", "sql"):
                result = report(d, "P", 2, method=method)
                self.assertFalse(result["ambiguous"])
                (finding,) = result["findings"]
                for side in finding["sides"]:
                    self.assertEqual(["B"], [o["context"] for o in side["origins"]])

    def test_late_withdrawal_respects_original_issue_order(self):
        d = project()
        for issue, value in (("A", False), ("B", True)):
            d.state(q("X", "plan", issue), 2, {"seal": value})
            d.state(q("door", "plan", issue), 2, {"seal": value})
        d.withdraw(q("w", "editor", 3), 3, Selector(q("door", "plan", "A"), "seal"))
        for method in ("queue", "sql"):
            result = report(d, "P", 3, method=method)
            self.assertEqual(2, result["coverage"]["candidates"])
            self.assertFalse(result["findings"] or result["ambiguous"])

    def test_withdrawing_each_tied_carrier_does_not_restore_either(self):
        d = project()
        d.state(q("X", "spec"), 1, {"seal": True})
        for issue, value in (("A", False), ("B", True)):
            d.state(q("door", "plan", issue), 2, {"seal": value})
        for at, issue in enumerate("AB", 3):
            d.withdraw(
                q("w", "editor", at), at, Selector(q("door", "plan", issue), "seal")
            )
        result = report(d, "P", 4)
        self.assertEqual("withdrawn", result["absent"][0]["reason"])
        self.assertFalse(result["findings"] or result["ambiguous"])

    def test_retirement_keeps_its_issuance_but_excludes_unrelated_communications(self):
        d = project()
        d.state(q("X", "spec"), 1, {"seal": True})
        d.state(q("door", "plan"), 1, {"seal": False})
        d.declare(q("A", "chair", 0), 0, "P", "layout")
        d.state(Quad("door", "2", "schedule", "A"), 2, {"detail": None})
        issuance = d.issue(q("chair", "chair", 3), 3)
        d.issue(q("other", "other", 3), 3)
        d.issue(q("chair", "chair", "other"), 3)
        action = d.retire(q("A", "chair", 3), 3)
        (clearing,) = periods(d, "P", mode="option", option="A")
        self.assertCountEqual((action, issuance), clearing["end"]["records"])

    def test_same_issue_controls_multiple_subjects(self):
        for ordered in (True, False):
            d = project()
            for issue, value in (("A", False), ("B", True)):
                x = d.state(q("X", "plan", issue), 2, {"seal": value})
                d.state(
                    q("door", "plan", issue),
                    2,
                    {"seal": value},
                    after=x if ordered else None,
                )
            for method in ("queue", "sql"):
                result = report(d, "P", 2, method=method)
                self.assertEqual(2, result["coverage"]["candidates"])
                self.assertEqual("clear", result["status"])

    def test_identical_reissue_followed_by_withdrawal_after_checkpoint(self):
        for item, source, prop, value, cause in (
            ("X", "spec", "seal", True, "withdrawal"),
            ("door", "schedule", "detail", ref("X"), "carry_ended"),
        ):
            with self.subTest(prop=prop):
                d = project()
                d.state(q("X", "spec"), 1, {"seal": True})
                d.state(q("door", "plan"), 1, {"seal": False})
                original = periods(d, "P")
                replacement = d.state(q(item, source, 2), 2, {prop: value})
                self.assertEqual(original, periods(d, "P"))
                act = d.withdraw(q("stop", "editor", 3), 3, Selector(replacement, prop))
                resumed = incremental(d, "P", start=3, seed=original)
                self.assertEqual(periods(d, "P", method="sql"), resumed)
                self.assertEqual(
                    dict(at=3, cause=cause, records=(act,)), resumed[0]["end"]
                )

    def test_forward_error_reaches_only_dependent_places_across_scopes(self):
        d = project()
        d.state(q("mapping", "notes", 2), 2, mapping(direction="referent"))
        d.state(q("door", "schedule", 2), 2, {"detail": [ref("door"), "invalid"]})
        for item in ("hinge", "lever"):
            d.connection(q(item, "register"), 1, "Q", item)
        d.state(q("hinge", "plan"), 1, {"opening": ref("door")})
        d.state(q("second", "notes"), 1, mapping("Q", along="opening", output="finish"))
        result = report(d, "Q", 2, property="finish")
        self.assertEqual(["hinge"], [v["item"] for v in result["limitations"]])
        self.assertTrue(report(d, "Q", 2, items=["lever"])["complete"])
