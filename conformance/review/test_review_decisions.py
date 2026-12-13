"""Independent §13 checks for the direct model and versioned adapter.

Run against a particular checkout by setting PYTHONPATH to its reference/
directory. The original 0.2.0 model has no participant, order or history API.
"""

from decimal import Decimal
from itertools import permutations, product
import unittest

from attedra_ref import adapter
from attedra_ref.design import Design, Field, Quad, Selector
from attedra_ref.errors import WriteError


FINISH = Field("door", "sheet", "finish")
DIRECTED = {"mode": "directed", "project": "P"}


def sheet(context, option=None):
    return Quad("door", context, "sheet", option)


def minutes(subject, context):
    return Quad(subject, context, "minutes", None)


def declare(d, name, group=None):
    d.declare(minutes(name, "declare"), 0, "P", group or name)


def native(key, values):
    return adapter.from_native({**key._asdict(), "values": values})


def ref(key):
    return {"@ref": "assertion", **key._asdict()}


class AdapterReview(unittest.TestCase):
    def test_legacy_view_checks_every_path_through_shared_dependencies(self):
        """§13.1. A representable branch cannot hide a deeply nested option."""
        leaf = sheet("issue", "blue")
        a, b, shared, root = map(sheet, ("a", "b", "shared", "root"))
        index = {
            leaf: native(leaf, {"finish": "paint"}),
            shared: native(shared, {"nested": [{"evidence": [ref(leaf)]}]}),
            a: native(a, {"left": ref(shared)}),
            b: native(b, {"right": ref(shared)}),
        }
        for order in permutations((a, b)):
            with self.subTest(order=order):
                item = native(root, {"links": [ref(q) for q in order]})
                original = adapter.export_record(item)
                self.assertEqual(
                    {"limitation": "legacy_unrepresentable", "records": [ref(leaf)]},
                    adapter.to_legacy(item, index=index),
                )
                self.assertEqual(original, adapter.export_record(item))
                self.assertEqual({a, b}, adapter.dependencies(item))

    def test_replay_checks_nested_support_and_exact_numbers(self):
        """§§5.5.1, 8.1.2, 13.1. Compare adjacent 34-digit values exactly."""

        def row(line, amount):
            target = dict(
                ref(sheet("support")), property="finish", support=ref(sheet("expected", line))
            )
            return native(sheet("act"), {"target": target, "measure": [amount]})

        value = Decimal("1.000000000000000000000000000000001")
        adjacent = Decimal("1.000000000000000000000000000000002")
        stored = adapter.import_record(adapter.export_record(row(None, value)))
        self.assertEqual(value, stored["values"]["measure"][0])
        self.assertEqual("replayed", adapter.replay_status(stored, row(None, value)))
        self.assertEqual("occupied", adapter.replay_status(stored, row(None, adjacent)))
        self.assertEqual("occupied", adapter.replay_status(stored, row("blue", value)))
        self.assertEqual({sheet("support"), sheet("expected")}, adapter.dependencies(stored))

    def test_every_control_name_keeps_legacy_semantics(self):
        """§§13.1, 13.3. Recognition depends on format, even after archive import."""
        controls = (
            "declare_set",
            "declare_option",
            "declare_combination",
            "declare_sub_option",
            "consider",
            "connect",
            "register_selection",
            "track_selection",
            "direct_option",
            "retire_option",
            "assume_replacement",
        )
        for action in controls:
            with self.subTest(action=action):
                key = minutes("P", "act")
                values = {"@action": action, "@targets": []}
                legacy = adapter.from_legacy(
                    {
                        "item": key.item,
                        "source": key.source,
                        "context": key.context,
                        "values": values,
                    }
                )
                restored = adapter.import_record(adapter.export_record(legacy))
                current = native(key, values)
                self.assertIsNone(adapter.control_action(restored))
                self.assertTrue(adapter.to_legacy(restored)["unsupported"])
                self.assertEqual(action, adapter.control_action(current))
                self.assertEqual("format_mismatch", adapter.replay_status(restored, current))


class DecisionReview(unittest.TestCase):
    def test_sparse_composition_all_arrival_orders_and_cutoffs(self):
        """§13.4 rules 1–4. Literal expected positions include source selectors."""
        first, later = sheet("first"), sheet("later")
        a, b = sheet("local", "A"), sheet("local", "B")
        issues = [
            (first, 1, {"finish": "paint", "seal": False}),
            (a, 2, {"finish": None}),
            (b, 3, {"finish": "oak"}),
            (later, 4, {"finish": "pine", "seal": True}),
        ]
        for order in permutations(issues):
            d = Design()
            declare(d, "A")
            declare(d, "B")
            for record in order:
                d.state(*record)
            for tick, members in product(range(1, 5), [(), ("A",), ("B",), ("B", "A")]):
                with self.subTest(arrival=[x[1] for x in order], tick=tick, members=members):
                    rows = d.read(tick, "preview", project="P", members=members)
                    base = later if tick == 4 else first
                    expected = {}
                    if tick >= 2 and "A" in members:
                        expected[None] = {Selector(a, "finish")}
                    if tick >= 3 and "B" in members:
                        expected["oak"] = {Selector(b, "finish")}
                    if not expected:
                        expected["pine" if tick == 4 else "paint"] = {Selector(base, "finish")}
                    self.assertEqual(expected, {p.value: p.origins for p in rows[FINISH]})
                    self.assertEqual(len(expected), len(rows[FINISH]))
                    (seal,) = rows[Field("door", "sheet", "seal")]
                    self.assertIs(seal.value, tick == 4)
                    self.assertEqual({Selector(base, "seal")}, seal.origins)

    def test_backfilled_issue_does_not_capture_later_shared_demand(self):
        """§13.3. Each directive requires fresh evidence even after sharing."""
        d = Design()
        declare(d, "A")
        declare(d, "B")
        for line in ("A", "B"):
            d.state(sheet("proposal", line), 1, {"finish": "oak"})
        first = d.direct(minutes("P", "one"), 2, "A")
        second = d.direct(minutes("P", "two"), 4, "B")
        self.assertEqual([{first, second}], list(d.outstanding(4, "P").values()))
        early = d.state(sheet("late import"), 3, {"finish": "oak"})
        self.assertEqual([{second}], list(d.outstanding(4, "P").values()))
        self.assertEqual("accepted", d.standing("B", 4))
        late = d.state(sheet("new issue"), 5, {"finish": "oak"})
        for decision, evidence in ((first, early), (second, late)):
            (duty,) = d.adoption(decision, 5)["duties"]
            self.assertEqual(("captured", {Selector(evidence, "finish")}), duty[1:])

    def test_stale_difference_rejected_atomically_then_retry_keeps_admission(self):
        """§§13.3, 13.8. The same quad is reusable only after a rejected write."""
        d = Design()
        declare(d, "A")
        d.state(sheet("first", "A"), 1, {"finish": "oak"})
        reviewed = d.difference("A", 5)
        d.state(sheet("next", "A"), 2, {"finish": "pine"})
        key = minutes("P", "decision")
        with self.assertRaisesRegex(WriteError, "incomplete_directive"):
            d.direct(key, 5, "A", requires=reviewed)
        self.assertFalse(d.outstanding(5, "P"))
        with self.assertRaisesRegex(WriteError, "not_found"):
            d.exact(key)
        actual = d.difference("A", 5)
        d.direct(key, 5, "A", requires=actual)
        receipt = d.exact(key)
        d.state(sheet("backfill", "A"), 3, {"finish": "steel"})
        self.assertEqual(key, d.direct(key, 5, "A", requires=actual))
        self.assertEqual(receipt, d.exact(key))
        self.assertEqual("pine", d.read(5, **DIRECTED)[FINISH][0].value)
        self.assertEqual("steel", d.drift(key)[FINISH][1].value)

    def test_restoration_exception_does_not_cancel_an_independent_removal(self):
        """O52, §§13.3–4. Coalesced removal origins lose the rival's empty side."""
        d = Design()
        d.state(sheet("base"), 1, {"finish": "paint"})
        for line in ("A", "B"):
            declare(d, line)
            d.state(sheet("remove", line), 2, None)
        d.state(sheet("restore", "A"), 3, {"finish": "oak"})
        d.direct(minutes("P", "restore"), 4, "A")
        d.direct(minutes("P", "remove"), 5, "B")
        self.assertEqual(1, len(d.requirement_conflicts(5, "P")))
        self.assertEqual({None, "oak"}, {p.value for p in d.read(5, **DIRECTED)[FINISH]})


@unittest.skipUnless(hasattr(Design, "history"), "requires the 0.3.0 development history API")
class TemporalReview(unittest.TestCase):
    def test_distribution_filters_every_combination_of_decision_and_capture(self):
        """§§13.4–5. Two independent audiences yield four distinct reports."""
        d = Design()
        declare(d, "A")
        d.state(sheet("proposal", "A"), 1, {"finish": "oak"})
        d.issue(minutes("minutes", "decision"), 2, ["both", "decision"])
        decision = d.direct(minutes("P", "decision"), 2, "A")
        d.issue(Quad("sheet", "issue", "sheet", None), 3, ["both", "issue"])
        evidence = d.state(sheet("issue"), 3, {"finish": "oak"})
        for party in ("neither", "decision", "issue", "both"):
            with self.subTest(party=party):
                report = d.participant(3, party, project="P")
                sees_issue = party in ("both", "issue")
                sees_decision = party in ("both", "decision")
                self.assertEqual(sees_issue, FINISH in report["positions"])
                self.assertEqual(sees_decision, decision in report["directives"])
                self.assertEqual(not sees_issue, evidence in report["excluded"])
                self.assertEqual(not sees_decision, decision in report["excluded"])
                self.assertEqual(party == "decision", bool(report["duties"]))

    def test_ordered_same_tick_reissue_prevents_false_withdrawal_capture(self):
        """O54, §§6.7.4, 13.4. Supersession currently ignores explicit order."""
        d = Design()
        declare(d, "A")
        initial = d.state(sheet("base"), 1, {"finish": "paint"})
        d.withdraw(sheet("withdraw", "A"), 2, Selector(initial, "finish"))
        d.direct(minutes("P", "adopt"), 3, "A")
        older = d.state(sheet("first"), 4, {"finish": "oak"})
        later = d.state(sheet("second"), 4, {"finish": "pine"}, after=older)
        d.withdraw(sheet("withdraw"), 5, Selector(older, "finish"))
        (current,) = d.read(5)[FINISH]
        self.assertEqual(
            ("accepted", "pine", {Selector(later, "finish")}),
            (d.standing("A", 5), current.value, current.origins),
        )

    def test_ordered_same_tick_restoration_is_after_removal(self):
        """O52, §§13.3, 13.11. Capture compares tick numbers alone."""
        d = Design()
        declare(d, "A")
        d.state(sheet("remove", "A"), 1, None)
        d.state(sheet("restore", "A"), 2, {"finish": "oak"})
        d.direct(minutes("P", "adopt"), 3, "A")
        cleared = d.state(sheet("remove"), 4, None)
        d.state(sheet("restore"), 4, {"finish": "oak"}, after=cleared)
        self.assertEqual("oak", d.read(4)[FINISH][0].value)
        self.assertEqual("captured", d.standing("A", 4))

    def test_withdrawal_evidence_survives_unrelated_directive_at_same_tick(self):
        """§§7.2.6(b), 13.6. Fallback evidence currently cites the unrelated act."""
        d = Design()
        declare(d, "A")
        d.state(Quad("door", "spec", "spec", None), 1, {"finish": "pine"})
        carrier = d.state(sheet("base"), 2, {"finish": "oak"})
        withdrawal = d.withdraw(sheet("withdraw"), 3, Selector(carrier, "finish"))
        expected = {"cause": "withdrawal", "at": 3, "records": (withdrawal,)}
        self.assertEqual(expected, d.history("P", mode="base")[0]["end"])
        d.direct(minutes("P", "unrelated"), 3, "A")  # zero difference
        self.assertEqual(expected, d.history("P", mode="base")[0]["end"])

    def test_only_selected_conflict_is_handed_over(self):
        """§13.6. Matching a family alone also transfers the rejected rival."""
        d = Design()
        d.state(Quad("door", "spec", "spec", None), 1, {"finish": "pine"})
        for line, finish in (("A", "oak"), ("B", "steel")):
            declare(d, line, "alternatives")
            d.state(sheet("proposal", line), 2, {"finish": finish})
        d.direct(minutes("P", "adopt"), 3, "A")
        stories = {p["address"]: p for p in d.history("P") if p["kind"] == "conflict"}
        self.assertEqual(
            ("handed_over", "option_not_taken", ((("option", "A"), 2),)),
            (
                stories["option", "A"]["end"]["cause"],
                stories["option", "B"]["end"]["cause"],
                stories["directed", "P"]["related"],
            ),
        )
