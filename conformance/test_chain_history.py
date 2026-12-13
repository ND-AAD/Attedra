"""Cross-document, event-time and issued-versus-directed acceptance traces."""

from pathlib import Path
import sys
import unittest
from attedra_ref.chain_history import compare, periods, report
from attedra_ref.design import Design, Quad
from attedra_ref.errors import WriteError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from coordination import build, carry, item  # noqa: E402


def q(name, day, doc="sheet", line=None):
    return Quad(name, str(day), doc, line)


def initial():
    d = Design(maintain=False)
    d.connection(q("door", 0), 0, "P", "door")
    d.declare(q("A", 0), 0, "P", "layout")
    d.declare(q("B", 0), 0, "P", "acoustics")
    d.state(q("rule", 1), 1, carry("room", "requires", "seal"))
    d.state(q("door", 1, "plan"), 1, {"room": item("old")})
    d.state(q("door", 1, "schedule"), 1, {"seal": False})
    return d


class ChainHistoryTests(unittest.TestCase):
    def test_O11_joint_preview_then_accepted_dependency(self):
        d = initial()
        d.state(q("door", 2, "plan", "A"), 2, {"room": item("studio")})
        d.state(q("studio", 2, "spec", "B"), 2, {"requires": True})
        before = periods(d, "P")
        for members in ((), ("A",), ("B",)):
            self.assertFalse(report(d, "P", 2, "preview", members=members)["findings"])
        self.assertEqual(
            1, len(report(d, "P", 2, "preview", members=("B", "A"))["findings"])
        )
        self.assertEqual(before, periods(d, "P"))
        with self.assertRaisesRegex(WriteError, "untracked_selection"):
            periods(d, "P", mode="preview")
        directive = d.direct(q("P", 3, "minutes"), 3, "A")
        (period,) = periods(d, "P", mode="option", option="B")
        self.assertEqual(
            dict(at=3, cause="directive", records=(directive,)), period["begin"]
        )
        self.assertEqual(periods(d, "P"), periods(d, "P", method="sql"))

    def test_O12_lost_route_includes_displacing_option_link(self):
        d = initial()
        d.state(q("old", 1, "spec"), 1, {"requires": True})
        d.state(q("door", 1, "second"), 1, {"room": item("old")})
        replacement = d.state(q("door", 2, "plan", "A"), 2, {"room": item("other")})
        delta = compare(d, "P", 2, {"mode": "base"}, {"mode": "option", "option": "A"})
        self.assertTrue(delta["persisting"][0]["support_changed"])
        self.assertFalse(periods(d, "P", mode="option", option="A"))
        (loss,) = delta["lost_routes"]
        self.assertEqual("plan", loss["lost"][0]["link"]["source"])
        self.assertEqual(
            replacement.option, loss["replacements"][0]["replacements"][0]["option"]
        )
        self.assertFalse(
            any(b["option"] for b in delta["persisting"][0]["after"]["basis"])
        )

    def test_C20_C22_only_distributed_replacements_and_actual_route_losses(self):
        d = build("options")
        withheld = Quad("A-101", "withheld", "A-101", None)
        d.issue(withheld, 5, ("owner",))
        d.state(Quad("door-105", "withheld", "A-101", "seal-B"), 5,
                {"room": item("room-13")})
        for method in ("queue", "sql"):
            def changes(line, party):
                return compare(d, "P", 5, {"mode": "base"}, {"mode": "option", "option": line},
                               participant=party, method=method)

            aligned = changes("seal-A", "architect")
            self.assertEqual("alignment", aligned["cleared"][0]["reason"])
            self.assertEqual([], aligned["lost_routes"])
            architect = changes("seal-B", "architect")
            self.assertNotIn("withheld", str(architect))
            loss, = architect["lost_routes"]
            self.assertEqual(["A-601"], [h["link"]["source"] for h in loss["lost"]])
            self.assertEqual("study-b", loss["replacements"][0]["replacements"][0]["context"])
            self.assertIn("withheld", str(changes("seal-B", "owner")["lost_routes"]))

    def test_coordination_story_issued_preview_directed_capture_then_change(self):
        d = build("revised")

        def issues(at, mode="base", **kw):
            return [
                f["item"]
                for f in report(d, "P", at, mode, property="acoustic_seal", **kw)[
                    "findings"
                ]
            ]

        self.assertEqual(["door-105"], issues(3))
        self.assertEqual(["door-106"], issues(5, "option", option="seal-A"))
        self.assertEqual([], issues(5, "option", option="seal-B"))
        self.assertEqual([], issues(6, "directed"))
        self.assertEqual(["door-105"], issues(7))
        self.assertEqual([], issues(8))
        self.assertEqual(["door-107"], issues(9))
        base = periods(d, "P", mode="base")
        self.assertEqual(["door-105", "door-107"], [p["unit"][0] for p in base])
        self.assertEqual("alignment", base[0]["end"]["cause"])
        self.assertEqual(8, base[0]["end"]["at"])
        self.assertIsNone(base[1]["end"])
        self.assertEqual(
            ["door-105"],
            [r["item"] for r in report(d, "P", 6, participant="architect")["findings"]],
        )
        self.assertIn(
            "door-102",
            [r["item"] for r in report(d, "P", 7, participant="architect")["findings"]],
        )
        self.assertEqual(periods(d, "P"), periods(d, "P", method="sql"))

    def test_incomparable_period_preserves_beginning_then_restores(self):
        d = initial()
        rule = carry("room", "minimum", "width")
        rule["carry"]["@carry"]["pairs"][0][2] = "at_least"
        d.state(q("rule", 2), 2, rule)
        d.state(q("old", 2, "spec"), 2, {"minimum": 35})
        for t, width in enumerate([30, "TBD", 32, 36], start=2):
            d.state(q("door", t, "schedule"), t, {"width": width})
        (p,) = periods(d, "P", mode="base", interpretation="ordinal", version="1")
        self.assertEqual(2, p["begin"]["at"])
        self.assertEqual(
            ["initial", "limited", "restored"], [v["cause"] for v in p["changes"]]
        )
        self.assertEqual((5, "alignment"), (p["end"]["at"], p["end"]["cause"]))

    def test_O13_only_parent_owns_story_and_unrelated_cost_is_not_a_cause(self):
        d = initial()
        d.declare(q("child", 0), 0, "P", "child-set", ("A",))
        d.state(q("old", 1, "spec"), 1, {"requires": False})
        start = d.state(q("door", 2, "schedule", "A"), 2, {"seal": True})
        d.state(q("price", 2, "cost"), 2, {"amount": 50})
        (p,) = periods(d, "P")
        self.assertEqual(("option", "A"), p["address"])
        self.assertEqual((start,), p["begin"]["records"])
