"""Restarting the corrected chain history must preserve all addressed evidence."""

from copy import deepcopy
from decimal import Decimal, localcontext
from pathlib import Path
from random import Random
import sys
import unittest
from unittest.mock import patch

from attedra_ref import chain_history, maintenance
from attedra_ref.chain_history import incremental, periods
from attedra_ref.design import Design, Quad, Selector
from attedra_ref.errors import WriteError
from attedra_ref.native import Account
from attedra_ref.native_codec import digest, pack, unpack

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "examples"))
from coordination import build, carry, item  # noqa: E402


def q(name, source, tick, line=None):
    return Quad(name, str(tick), source, line)


def initial():
    d = Design(maintain=False)
    d.connection(q("door", "register", 0), 0, "P", "door")
    d.state(q("rule", "notes", 1), 1, carry("detail", "seal", "seal"))
    d.state(q("door", "plan", 1), 1, {"detail": item("type")})
    d.state(q("door", "schedule", 1), 1, {"seal": True})
    d.state(q("type", "spec", 2), 2, {"seal": False})
    return d


def checkpoints(d, **kwargs):
    saved = {}

    def save(tick, history):
        # Preserve the distinction between arrays, tuples and exact Quads.
        saved[tick] = unpack(pack(history))

    result = incremental(d, "P", save=save, **kwargs)
    return result, saved


def bounds(history):
    return [(p["begin"]["at"], p["end"] and p["end"]["at"]) for p in history]


class IncrementalChainHistory(unittest.TestCase):
    def assert_restarts(self, d, **kwargs):
        """Compare every inclusive suffix to a fresh relational replay."""
        expected = periods(d, "P", method="sql", **kwargs)
        actual, saved = checkpoints(d, **kwargs)
        self.assertEqual(actual, expected)
        self.assertEqual(digest(actual), digest(expected))
        ticks = sorted({e.at for e in d._account.values()})
        self.assertEqual(list(saved), ticks)
        for index, start in enumerate(ticks + [ticks[-1] + 1]):
            with self.subTest(start=start):
                seed = saved[ticks[index - 1]] if index else None
                original = deepcopy(seed)
                observed = []
                resumed = incremental(
                    d,
                    "P",
                    start=start,
                    seed=seed,
                    **kwargs,
                    save=lambda t, state: observed.append(t),
                )
                self.assertEqual(observed, ticks[index:])
                self.assertEqual(seed, original)
                self.assertEqual(expected, resumed)
        return expected

    def test_rule_replacement_route_loss_and_membership(self):
        d = initial()
        d.state(q("door", "second", 3), 3, {"detail": item("type")})
        removed = d.state(q("door", "plan", 4), 4, {"detail": None})
        d.state(q("price", "cost", 4), 4, {"cost": 50})
        d.state(q("rule", "notes", 5), 5, carry("detail", "seal", "trim"))
        d.state(q("rule", "notes", 6), 6, carry("detail", "seal", "seal"))
        d.withdraw(q("type", "spec", 7), 7, Selector(q("type", "spec", 2), "seal"))
        d.state(q("type", "spec", 8), 8, {"seal": False})
        d.connection(q("door", "register", 9), 9, "P", "door", False)
        d.connection(q("door", "register", 10), 10, "P", "door")
        d.state(q("type", "spec", 11), 11, {"seal": True})
        result = self.assert_restarts(d)
        self.assertEqual([(2, 5), (6, 7), (8, 9), (10, 11)], bounds(result))
        changes = result[0]["changes"]
        self.assertEqual([1, 2, 1], [len(v["findings"][0]["support"]) for v in changes])
        self.assertEqual((removed,), changes[-1]["records"])
        self.assertEqual("alignment", result[-1]["end"]["cause"])

    def test_unrelated_tie_does_not_reorder_findings_or_limitations(self):
        # Merging tied candidates orders the findings by JSON identity and
        # limitations by serialized proof. Both can differ from traversal
        # order, even when no contributing record in this scope changed.
        for names, limited in [(('A-"', "A-1"), False), (("A", "B"), True)]:
            with self.subTest(names=names):
                a = Account()
                a.apply("connection", (q("door", "register", 0), 0, "P", "door"), {})
                rule = carry("detail", "seal", "seal")
                if limited:
                    rule["carry"]["@carry"]["pairs"].append(
                        ["minimum", "seal", "at_least"]
                    )
                for ref, tick, values in (
                    (q("rule", "notes", 1), 1, rule),
                    (q("door", "plan", 1), 1, {"detail": list(map(item, names))}),
                    (q(names[0], "library", "z"), 1, {"seal": True, "minimum": 10}),
                    (q(names[1], "library", "a"), 1, {"seal": True, "minimum": 10}),
                    (q("door", "spec", 2), 2, {"seal": False}),
                ):
                    a.apply("state", (ref, tick, values), {})
                original = periods(a.design, "P")
                (story,) = original
                (initial_change,) = story["changes"]
                self.assertEqual(2, len(initial_change["findings"]))
                self.assertEqual(
                    2 if limited else 0, len(initial_change["limitations"])
                )
                for tag in (True, False):
                    a.apply("state", (q("x", "log", tag), 3, {"tag": tag}), {})
                before = maintenance.evaluate(a)["P"]["chains"]
                self.assertEqual(original, before)
                a.checkpoints = a.updated
                a.pending.clear()
                a.clean_append = True
                a.may_change_control = False
                a.apply("state", (q("x", "log", 4), 4, {"tag": True}), {})
                cached = maintenance.evaluate(a)["P"]["chains"]
                self.assertEqual(
                    "unaffected", a.metrics["projects"]["P"]["chains"]["strategy"]
                )
                fresh = periods(a.design, "P")
                self.assertEqual(original, fresh)
                self.assertEqual(digest(fresh), digest(cached))
                self.assertEqual(
                    fresh, incremental(a.design, "P", start=4, seed=before)
                )

    def test_open_suppression_then_return_and_retirement(self):
        d = initial()
        d.declare(q("A", "minutes", 0), 0, "P", "first")
        d.declare(q("B", "minutes", 0), 0, "P", "child", ("A",))
        d.state(q("door", "plan", 3, "A"), 3, {"detail": item("other")})
        d.state(q("door", "plan", 4, "A"), 4, {"detail": item("type")})
        d.state(q("door", "schedule", 5, "A"), 5, {"seal": False})
        d.retire(q("A", "minutes", 6), 6)
        result = self.assert_restarts(d)
        cleared = [p for p in result if p["kind"] == "chain_clearing"]
        self.assertEqual([(3, 4), (5, 6)], bounds(cleared))
        self.assertEqual({("option", "A")}, {p["address"] for p in cleared})
        self.assertEqual("disagreement_returned", cleared[0]["end"]["cause"])
        self.assertTrue(cleared[0]["replacements"])

    def test_issued_option_directed_capture_and_project_filter(self):
        d = build("revised")
        result = self.assert_restarts(d)
        for mode, option, address in [
            ("base", None, ("base", None)),
            ("governing", None, ("base", None)),
            ("directed", None, ("directed", "P")),
            ("option", "seal-A", ("option", "seal-A")),
            ("option", "seal-B", ("option", "seal-B")),
        ]:
            self.assertEqual(
                tuple(p for p in result if p["address"] == address),
                periods(d, "P", mode=mode, option=option),
            )
        self.assertEqual((), incremental(d, "unrelated"))

    def test_persisted_limited_state_and_restoration(self):
        d = initial()
        rule = carry("detail", "width", "width")
        rule["carry"]["@carry"]["pairs"][0][2] = "at_least"
        d.state(q("rule", "notes", 3), 3, rule)
        d.state(q("type", "spec", 3), 3, {"width": 35})
        for tick, width in enumerate((30, "TBD", "pending", 31, 36), 3):
            d.state(q("door", "schedule", tick), tick, {"width": width})
        result = self.assert_restarts(d, interpretation="ordinal", version="1")
        self.assertEqual([(2, 3), (3, 7)], bounds(result))
        self.assertEqual(
            ["initial", "limited", "restored"],
            [v["cause"] for v in result[-1]["changes"]],
        )

    def test_decimal_history_matches_first_admission_receipt_and_resume(self):
        for text, expected in (
            ("1.2500", {"@decimal": "1.25"}),
            ("-1.000E-999", {"@decimal": "-1E-999"}),
            (
                "0.123456789012345678901234567890123400",
                {"@decimal": "0.1234567890123456789012345678901234"},
            ),
            ("-0.000", 0),
            ("347.000", 347),
        ):
            with self.subTest(text=text):
                first = Account()
                replay = Account()
                with localcontext() as ctx:
                    ctx.prec = 7
                    ctx.capitals = 0
                    for op, args in (
                        ("connection", (q("door", "register", 0), 0, "P", "door")),
                        (
                            "state",
                            (q("rule", "notes", 1), 1, carry("detail", "seal", "seal")),
                        ),
                        ("state", (q("door", "plan", 1), 1, {"detail": item("type")})),
                        ("state", (q("door", "schedule", 1), 1, {"seal": True})),
                        ("state", (q("type", "spec", 2), 2, {"seal": Decimal(text)})),
                    ):
                        first.apply(op, args, {})
                    original, saved = checkpoints(first.design)
                for _, _, receipt, _ in first.rows.values():
                    args, kwargs = unpack(receipt["call"])
                    replay.apply(receipt["op"], args, kwargs)
                self.assertEqual(first.head, replay.head)
                fresh = periods(replay.design, "P", method="sql")
                self.assertEqual(digest(original), digest(fresh))
                sides = original[0]["changes"][0]["findings"][0]["sides"]
                self.assertEqual(
                    expected, next(s["value"] for s in sides if s["source"] == "spec")
                )
                # A later unrelated event must not add a support change solely
                # because the same decimal was read back from its receipt.
                replay.apply("state", (q("price", "cost", 3), 3, {"amount": 7}), {})
                resumed = incremental(replay.design, "P", start=3, seed=saved[2])
                self.assertEqual(original, resumed)

    def test_backfill_retime_erase_and_sparse_boundary(self):
        d = initial()
        for tick, seal in ((4, True), (8, False), (12, True)):
            d.state(q("type", "spec", tick), tick, {"seal": seal})
        before, saved = checkpoints(d)
        self.assertEqual([(2, 4), (8, 12)], bounds(before))
        late = d.state(q("type", "spec", 6), 6, {"seal": False})
        expected = periods(d, "P", method="sql")
        self.assertEqual([(2, 4), (6, 12)], bounds(expected))
        self.assertEqual(expected, incremental(d, "P", start=5, seed=saved[4]))
        # The correction arrives at 13. Its earlier effective date changes
        # the still-open first period before the old checkpoint at 4.
        d.correct(q("type", "clerk", 13), 13, late, effective=3)
        updated, ticks = checkpoints(d, start=3, seed=saved[2])
        self.assertEqual([3, 4, 8, 12, 13], list(ticks))
        self.assertEqual(periods(d, "P", method="sql"), updated)
        self.assertEqual((late,), updated[0]["changes"][-1]["records"])
        d.correct(q("type", "clerk", 14), 14, late, erroneous=True)
        restored, ticks = checkpoints(d, start=3, seed=saved[2])
        self.assertEqual([4, 8, 12, 13, 14], list(ticks))
        self.assertEqual(before, restored)
        self.assertEqual(periods(d, "P", method="sql"), restored)

    def test_tick_is_atomic_and_stop_returns_exact_saved_prefix(self):
        d = initial()
        d.state(q("door", "schedule", 4), 4, {"seal": False})
        d.state(q("price", "estimate", 4), 4, {"cost": 12})
        d.state(q("door", "schedule", 5), 5, {"seal": True})
        full, saved = checkpoints(d)
        order = []
        invoked = []
        original = chain_history.report

        def counted(design, project, tick, *args, **kwargs):
            invoked.append(tick)
            return original(design, project, tick, *args, **kwargs)

        def save(tick, history):
            self.assertEqual(saved[tick], history)
            order.append(("save", tick))

        def stop(tick, history):
            self.assertEqual(saved[tick], history)
            order.append(("stop", tick))
            return tick == 4

        with patch.object(chain_history, "report", counted):
            prefix = incremental(d, "P", start=2, seed=saved[1], save=save, stop=stop)
        self.assertEqual([2, 2, 4, 4], invoked)
        self.assertEqual([("save", 2), ("stop", 2), ("save", 4), ("stop", 4)], order)
        self.assertEqual(saved[4], prefix)
        self.assertEqual(full, incremental(d, "P", start=5, seed=prefix))
        self.assertEqual(saved[4], prefix)

    def test_no_work_and_no_remaining_ticks(self):
        d = Design(maintain=False)
        self.assertEqual(((), {}), checkpoints(d))
        d = initial()
        seed = periods(d, "P")
        result, ticks = checkpoints(d, start=3, seed=seed)
        self.assertEqual({}, ticks)
        self.assertEqual(seed, result)
        result[0]["changes"].clear()
        self.assertTrue(seed[0]["changes"])

    def test_failure_leaves_seed_and_previous_checkpoint_unchanged(self):
        d = initial()
        d.state(q("door", "plan", 3), 3, {"detail": None})
        d.state(q("door", "plan", 4), 4, {"detail": item("type")})
        _, saved = checkpoints(d)
        seed = deepcopy(saved[2])
        observed = []
        original = chain_history.report

        def fail(design, project, tick, mode, **kwargs):
            if (tick, mode) == (4, "directed"):
                raise WriteError("incomplete_maintenance")
            return original(design, project, tick, mode, **kwargs)

        with patch.object(chain_history, "report", fail):
            with self.assertRaisesRegex(WriteError, "incomplete_maintenance"):
                incremental(
                    d,
                    "P",
                    start=3,
                    seed=seed,
                    save=lambda t, h: observed.append((t, deepcopy(h))),
                )
        self.assertEqual(saved[2], seed)
        self.assertEqual([(3, saved[3])], observed)

    def test_generated_changes_match_reconstruction_after_each_write(self):
        rng = Random(301216)
        d = initial()
        _, saved = checkpoints(d)
        for index in range(18):
            tick = rng.randint(3, 18)
            field = rng.choice(("plan", "spec", "schedule"))
            if field == "plan":
                target = "door"
                value = {"detail": rng.choice((item("type"), item("other"), None))}
            else:
                target = "type" if field == "spec" else "door"
                value = {"seal": rng.choice((True, False, None))}
            d.state(q(target, field, f"late-{index}"), tick, value)
            saved = {t: v for t, v in saved.items() if t < tick}
            actual, replacement = checkpoints(d, start=tick, seed=saved[max(saved)])
            saved.update(replacement)
            self.assertEqual(periods(d, "P", method="sql"), actual, (index, tick))


if __name__ == "__main__":
    unittest.main()
