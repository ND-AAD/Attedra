"""Black-box and differential tests of the 0.3.0 resolved-frame profile."""

from copy import deepcopy
from decimal import Decimal
from itertools import product, permutations
import json
from random import Random
import unittest

from attedra_ref.chains import (
    ChainEngine,
    compare_chains,
    validate_rule,
    validate_values,
)
from attedra_ref.design import Design, Field, Position, Quad, Selector
from attedra_ref.errors import WriteError


def q(item, source, context="i1", option=None):
    return Quad(item, context, source, option)


def ref(item):
    return {"@ref": "item", "id": item}


def rule(
    along="detail",
    src="seal",
    dst="seal",
    test="equal",
    direction="referrer",
    scope="P",
):
    return {
        "@carry": {
            "scope": ref(scope),
            "along": along,
            "toward": direction,
            "pairs": [[src, dst, test]],
        }
    }


def door(detail=True, n=1):
    d = Design(maintain=False)
    for i in range(n):
        item = f"d{i}"
        d.state(q(item, "schedule"), 1, {"detail": ref("type-A")})
        d.state(q(item, "plan"), 1, {"room": ref("room-12")})
        d.connection(q(item, "register"), 1, "P", item)
    d.connection(q("room-12", "register"), 1, "P", "room-12")
    d.state(q("room-12", "acoustic"), 1, {"class": ref("C")})
    d.state(q("C", "spec"), 1, {"needs_seal": True})
    if detail:
        d.state(q("type-A", "detail"), 1, {"seal": False})
    d.state(q("rule-1", "notes"), 1, {"carry": rule()})
    d.state(q("rule-2", "spec"), 1, {"carry": rule("class", "needs_seal", "need")})
    d.state(q("rule-3", "spec"), 1, {"carry": rule("room", "need", "seal")})
    return d


def engine(d, when=5, method="queue", mode="base", **options):
    return ChainEngine(
        d.read(when, mode, project="P", **options),
        frame={"scope": ref("P"), "design": {"mode": mode, **options}, "cutoff": when},
        method=method,
    )


def report(d, when=5, **options):
    return engine(d, when, **options).chain_report("seal")


class Chains(unittest.TestCase):
    def test_C01_three_hops_resolve_every_selector(self):
        d = door()
        before = deepcopy(d._events)
        e = engine(d)
        result = e.chain_trace("d0", "seal")
        self.assertEqual(result, engine(d, method="sql").chain_trace("d0", "seal"))
        self.assertEqual(before, d._events)
        self.assertEqual("conflict", result["status"])
        (row,) = result["findings"]
        self.assertEqual(row["family"], ["d0", "seal", "detail", "spec"])
        self.assertEqual(row["distance"], 3)
        self.assertEqual([len(s["route"]) for s in row["sides"]], [1, 2])
        self.assertEqual(
            [h["rule"]["item"] for h in row["support"]], ["rule-1", "rule-2", "rule-3"]
        )
        self.assertTrue(all(h["membership"] for h in row["support"]))
        self.assertEqual(8, len([r for r in row["basis"] if "property" in r]))
        for r in row["basis"]:
            self.assertEqual(r["@ref"], "assertion")
            ev = d.exact(Quad(*(r[k] for k in ("item", "context", "source", "option"))))
            if "property" in r:
                self.assertIn(r["property"], ev.data)
        self.assertFalse(any(f.item == "d0" and f.prop == "seal" for f in d.read(5)))
        self.assertEqual(
            1, len(e.reach(Selector(q("type-A", "detail"), "seal"))["sides"])
        )
        self.assertEqual("d0", e.reach(row["sides"][0]["end"])["sides"][0]["item"])
        self.assertEqual(
            "inactive_origin",
            e.reach(Selector(q("type-A", "detail", "never"), "seal"))["absent"][0][
                "reason"
            ],
        )
        row["sides"][0]["end"]["source"] = "forged"
        self.assertEqual(
            "detail", e.chain_trace("d0", "seal")["findings"][0]["sides"][0]["source"]
        )

    def test_C02_C03_zero_and_one_hop_scope_does_not_carry(self):
        d = Design()
        d.connection(q("link", "plan"), 0, "P", "d0")
        d.state(q("type-A", "detail"), 1, {"seal": False})
        d.state(q("d0", "test"), 1, {"seal": True, "detail": ref("type-A")})
        self.assertFalse(report(d)["findings"])
        d.state(q("d0", "doc"), 1, {"seal": False})
        self.assertEqual(0, report(d)["findings"][0]["distance"])
        d.state(q("r", "notes"), 2, {"carry": rule()})
        self.assertEqual([0, 1], sorted(f["distance"] for f in report(d)["findings"]))
        d.withdraw(q("w", "clerk"), 3, Selector(q("d0", "test"), "detail"))
        self.assertEqual([0], [f["distance"] for f in report(d)["findings"]])

    def test_C04_C05_unbounded_path_and_cycle_retraction(self):
        d = Design(maintain=False)
        d.state(
            q("r", "notes"),
            0,
            {"carry": rule("next", "seal", "seal", "equal", "referent")},
        )
        d.state(q("0", "catalog"), 1, {"seal": False})
        d.state(q("1001", "doc"), 1, {"seal": True})
        # Both grounds travel the cycle. Only the final place is reported.
        for i in range(1002):
            d.state(q(str(i), "plan"), 1, {"next": ref(str((i + 1) % 1002))})
        scope = {"P": {str(i) for i in range(1002)}}
        e = ChainEngine(d.read(1), scope)
        (r,) = e.chain_report("seal", ["1001"])["findings"]
        self.assertEqual(1001, r["distance"])
        self.assertEqual(1002, len(r["support"]))
        self.assertEqual(2004, len(r["proof"]["edges"]))
        d.withdraw(q("w", "clerk"), 2, Selector(q("0", "catalog"), "seal"))
        e.update(d.read(2))
        self.assertFalse(e.chain_report("seal", ["1001"])["findings"])
        d.withdraw(q("w2", "clerk"), 3, Selector(q("1001", "doc"), "seal"))
        e.update(d.read(3))
        self.assertFalse(e.chain_trace("0", "seal")["sides"])

    def test_C06_C07_C22_redundant_route_then_replacement(self):
        d = door()
        d.state(q("d0", "alternate"), 2, {"detail": [ref("type-A"), ref("type-A")]})
        a = report(d, 2)
        (r,) = a["findings"]
        self.assertEqual(5, len(r["support"]))
        self.assertEqual({0, 1}, {h["index"] for h in r["support"] if "index" in h})
        d.state(q("d0", "alternate", "i3"), 3, {"detail": []})
        b = report(d, 3)
        self.assertTrue(compare_chains(a, b)["persisting"][0]["support_changed"])
        d.state(q("d0", "schedule", "i4"), 4, {"detail": None})
        c = report(d, 4)
        self.assertEqual(
            "lost_applicability", compare_chains(b, c)["cleared"][0]["reason"]
        )
        d.state(q("d0", "schedule", "i5"), 5, {"detail": [ref("type-A"), "string"]})
        self.assertEqual(
            "invalid_link_value", report(d)["limitations"][0]["limitation"]
        )

    def test_C08_one_source_two_grounds_same_ground_not_compared(self):
        d = door(detail=False)
        d.state(q("type-A", "spec"), 2, {"seal": False})
        (r,) = report(d)["findings"]
        self.assertEqual(["spec", "spec"], r["family"][2:])
        d.state(q("d0", "sheet"), 2, {"detail": ref("type-A")})
        self.assertEqual(1, len(report(d)["findings"]))

    def test_C09_rule_disagreement_sparse_and_withdrawal(self):
        d = door()
        d.connection(q("rule-1", "register"), 2, "P", "rule-1")
        d.state(q("rule-1", "other"), 2, {"carry": rule(dst="secondary")})
        d.state(q("rule-1", "notes", "i3"), 3, {"note": "still valid"})
        e = engine(d)
        self.assertTrue(e.chain_report("carry")["findings"])
        self.assertTrue(e.chain_trace("d0", "secondary")["sides"])
        self.assertTrue(e.chain_report("seal")["findings"])
        d.withdraw(q("w", "clerk"), 4, Selector(q("rule-1", "notes"), "carry"))
        self.assertFalse(report(d)["findings"])
        self.assertTrue(engine(d).chain_trace("d0", "secondary")["sides"])

    def test_C10_invalid_rule_atomic_update(self):
        r = rule()
        self.assertEqual(r, validate_rule(r))
        for bad in [
            None,
            {},
            {"@carry": None},
            {"@carry": r["@carry"], "x": 1},
            rule("*"),
            rule(src="@p"),
            rule(direction="x"),
            rule(test="exec"),
            {"@carry": dict(r["@carry"], scope="P")},
            {"@carry": dict(r["@carry"], pairs=r["@carry"]["pairs"] * 2)},
        ]:
            with self.assertRaisesRegex(WriteError, "invalid_carry"):
                validate_rule(bad)
        for value in [{"nested": [r]}, r, {"test": {"@carry": {}}}]:
            with self.assertRaisesRegex(WriteError, "invalid_carry"):
                validate_values(value)
        d = door()
        e = engine(d)
        d.state(q("type-A", "foreign"), 3, {"invalid": [rule()]})
        with self.assertRaisesRegex(WriteError, "invalid_carry"):
            e.update(d.read(3))
        self.assertTrue(e.chain_report()["findings"])

    def test_C16_correlated_whole_assertion_candidates_and_after(self):
        d = Design(maintain=False)
        d.state(q("r", "notes"), 1, {"carry": rule()})
        for i, t in enumerate("AB"):
            d.state(q(t, "sheet"), 1, {"seal": bool(i)})
            d.state(q("d", "schedule", t), 2, {"detail": ref(t), "seal": bool(i)})
        rows = d.read(2)
        scopes = {"P": {"d"}}
        e = ChainEngine(rows, scopes)
        self.assertEqual(2, e.stats["candidates"])
        report = e.chain_report("seal", ["d"])
        self.assertFalse(report["findings"])
        self.assertFalse(report["ambiguous"])
        d.state(q("A", "sheet", "i3"), 3, {"seal": True})
        e.update(d.read(3))
        report = e.chain_report("seal", ["d"])
        self.assertEqual("ambiguous", report["status"])
        a, b = (q("d", "schedule", x) for x in "AB")
        for order, expected in [([(a, b)], True), ([(b, a)], False)]:
            r = ChainEngine(d.read(3), scopes, after=order).chain_report("seal", ["d"])
            self.assertEqual(bool(r["findings"]), expected)
        r = ChainEngine(d.read(3), scopes, after=[(a, b), (b, a)]).chain_report()
        self.assertEqual("inconsistent_order", r["limitations"][0]["limitation"])

    def test_C18_limit_is_never_the_first_answer(self):
        d = Design()
        d.state(q("a", "sheet"), 2, {"seal": False})
        d.state(q("a", "sheet", "other"), 2, {"seal": True})
        d.state(q("a", "spec"), 2, {"seal": True})
        r = ChainEngine(d.read(3), max_candidates=1).chain_report()
        self.assertFalse(r["complete"])
        self.assertFalse(r["findings"])
        self.assertEqual("evaluation_limit", r["limitations"][0]["limitation"])
        d.state(q("other", "sheet"), 1, {"seal": False})
        d.state(q("other", "spec"), 1, {"seal": True})
        e = ChainEngine(d.read(3), max_candidates=1)
        self.assertEqual(["other"], [f["item"] for f in e.chain_report()["findings"]])
        self.assertTrue(e.chain_report(items=["other"])["complete"])

    def test_C19_multiple_membership_routes_and_cycles(self):
        d = door()
        for i, (start, end) in enumerate(
            [("P", "room"), ("room", "d0"), ("d0", "room")]
        ):
            d.connection(q(f"path{i}", "register"), 1, start, end)
        (r,) = report(d)["findings"]
        h = next(h for h in r["support"] if h["receiver"] == "d0")
        self.assertEqual(4, len(h["membership_graph"]))
        self.assertTrue(
            {"path0", "path1", "path2"}.issubset({r["item"] for r in r["basis"]})
        )

    def test_C19_scope_entry_and_exit_independent_of_report_filter(self):
        d = door()
        d.connection(q("room-12", "register", "b"), 2, "P", "room-12", False)
        e = engine(d, 1)
        self.assertTrue(e.chain_report()["findings"])
        e.update(d.read(2))
        self.assertFalse(e.chain_report()["findings"])
        self.assertEqual(
            "outside_rule_scope", e.chain_report()["excluded"][0]["reason"]
        )
        d.connection(q("room-12", "register", "c"), 3, "P", "room-12")
        e.update(d.read(3))
        self.assertTrue(e.chain_report()["findings"])
        self.assertEqual(
            e.chain_report(),
            ChainEngine(d.read(3), frame=e.frame, method="sql").chain_report(),
        )

    def test_C21_combination_and_directed_requirement(self):
        d = door()
        d.state(q("d0", "plan", "two"), 2, {"room": None})
        d.state(q("room-12", "acoustic", "two"), 2, {"class": None})
        for line in ("A", "B"):
            d.declare(q(line, "minutes"), 2, "P", line)
        d.state(q("d0", "plan", "three", "A"), 3, {"room": ref("room-12")})
        d.state(q("room-12", "acoustic", "three", "B"), 3, {"class": ref("C")})
        for options in ([], ["A"], ["B"]):
            self.assertFalse(report(d, 3, mode="preview", members=options)["findings"])
        self.assertTrue(report(d, 3, mode="preview", members=["A", "B"])["findings"])
        d.direct(q("P", "minutes"), 4, "A")
        (f,) = report(d, 4, mode="option", option="B")["findings"]
        self.assertTrue(any(r["source"] == "minutes" for r in f["basis"]))
        self.assertFalse(report(d, 4)["findings"])

    def test_C23_proposal_and_conditional_projection_preserve_base(self):
        d = door()
        d.declare(q("A", "minutes"), 1, "P", "design")
        proposal = q("type-A", "consultant", "two", "A")
        d.state(proposal, 2, {"seal": True})
        base = report(d, 2)
        preview = report(d, 2, mode="preview", members=["A"])
        self.assertEqual(2, len(preview["findings"]))
        rows = d.read(2, "preview", project="P", members=["A"])
        del rows[Field("type-A", "detail", "seal")]
        self.assertFalse(
            ChainEngine(rows, frame={"scope": "P"}).chain_report()["findings"]
        )
        self.assertEqual(base, report(d, 2))
        d.direct(
            q("P", "minutes"),
            3,
            "A",
            by={Field("type-A", "consultant", "seal"): "detail"},
        )
        self.assertFalse(report(d, 3, mode="directed")["findings"])
        self.assertTrue(report(d, 3, mode="governing")["findings"])
        d.state(q("type-A", "detail", "four"), 4, {"seal": True})
        self.assertFalse(report(d, 4)["findings"])

    def test_C24_explicit_empty_is_distinct_from_route_loss(self):
        d = door()
        d.state(q("type-A", "detail", "two"), 2, None)
        (f,) = report(d, 2)["findings"]
        self.assertIsNone(f["sides"][0]["value"])
        d.state(q("d0", "schedule", "three"), 3, None)
        (replacement,) = report(d, 3)["findings"]
        self.assertEqual(["schedule", "spec"], replacement["family"][2:])
        self.assertFalse(
            any(h["link"]["source"] == "schedule" for h in replacement["support"])
        )

    def test_C31_request_at_origin(self):
        d = door(detail=False)
        req = q("type-A", "detail", "ask")
        d.request(req, 1, "seal")
        e = engine(d, 1)
        (g,) = e.chain_gaps("seal")["gaps"]
        self.assertEqual(g["input"], {"item": "type-A", "property": "seal"})
        self.assertEqual("outstanding", d.answer(req, 1)["state"])
        d.state(q("type-A", "detail", "reply"), 2, {"seal": False})
        self.assertEqual("fulfilled", d.answer(req, 2)["state"])
        self.assertTrue(report(d, 2)["findings"])
        self.assertFalse(engine(d, 2).chain_gaps("seal")["gaps"])

    def test_C32_inherited_retained_outside_parent_scope(self):
        d = door()
        d.connection(q("set", "register"), 1, "P", "set")
        d.state(q("set", "hardware"), 2, {"door": ref("d0")})
        d.state(q("r", "general"), 2, {"carry": rule("door")})
        (r,) = engine(d).chain_report("seal", ["set"])["findings"]
        self.assertTrue(r["inherited"])
        self.assertEqual(r["distance"], 5)
        d.state(q("set", "sheet"), 3, {"detail": ref("type-A")})
        (r,) = engine(d).chain_report("seal", ["set"])["findings"]
        self.assertFalse(r["inherited"])

    def test_C33_project_rollup(self):
        d = door(n=40)
        d.state(q("d0", "additional"), 2, {"detail": ref("type-A")})
        d.state(q("d39", "plan", "b"), 2, {"room": ref("silent")})
        r = report(d, 2)
        self.assertEqual(
            (39, 1, 1),
            (len(r["findings"]), len(r["groups"]), r["coverage"]["evaluations"]),
        )
        self.assertEqual(39, r["groups"][0]["distinct_items"])
        self.assertEqual(4, len(r["findings"][0]["support"]))
        e = engine(d, 2)
        for finding in r["findings"]:
            self.assertEqual(
                [finding], e.chain_trace(finding["item"], "seal")["findings"]
            )

    def test_C35_shared_detail_project_scope(self):
        d = door()
        d.state(q("door-Q", "other"), 1, {"detail": ref("type-A")})
        d.connection(q("door-Q", "register"), 1, "Q", "door-Q")
        r = ChainEngine(d.read(1), frame={"scope": "Q"}).chain_trace("door-Q", "seal")
        self.assertFalse(r["sides"])
        self.assertTrue(r["excluded"])

    def test_C39_identity_determinism_exact_numbers(self):
        d = Design()
        val = Decimal("0.1234567890123456789012345678901234")
        d.state(q("a", "first"), 1, {"x": val, "y": False})
        d.state(
            q("a", "second"),
            1,
            {"x": Decimal("0.1234567890123456789012345678901233"), "y": 0},
        )
        rows = d.read(1)
        r = ChainEngine(rows).chain_report()
        self.assertEqual(2, len(r["findings"]))
        self.assertEqual(str(val), r["findings"][0]["sides"][0]["value"]["@decimal"])
        self.assertEqual(r, json.loads(json.dumps(r)))
        self.assertEqual(
            r, ChainEngine(dict(reversed(list(rows.items())))).chain_report()
        )


def ordered(i, k):
    return {"interpretation": i, "interpretation_version": k, "scope": "P"}


def limits(specs, value, heading=None, other_issue=False):
    d = Design(maintain=False)
    d.connection(q("d", "register"), 1, "P", "d")
    if value is not None:
        d.state(q("d", "schedule"), 1, {"rating": value})
    if heading is not None:
        d.state(
            q("schedule", "schedule", "i2" if other_issue else "i1"),
            1,
            {"duration_unit": heading},
        )
    for i, (role, v) in enumerate(specs):
        d.state(q("d", f"plan-{i}"), 1, {f"cls{i}": ref(f"C{i}")})
        d.state(q(f"C{i}", f"spec-{i}"), 1, {"bound": v})
        d.state(
            q(f"r{i}", "notes"), 1, {"carry": rule(f"cls{i}", "bound", "rating", role)}
        )
    return d


def bounded(d, interpretation="ordinal", version="1"):
    return ChainEngine(d.read(2), frame=ordered(interpretation, version)).chain_trace(
        "d", "rating"
    )


class Ordered(unittest.TestCase):
    def test_C11_combinations_and_both_minima(self):
        d = limits([("at_least", 30), ("at_least", 35)], 32)
        r = bounded(d)
        self.assertEqual(["below"], [f["kind"] for f in r["findings"]])
        self.assertEqual(
            ["below", "compatible", "match"],
            sorted(f["kind"] for f in r["comparisons"]),
        )
        d = limits([("at_least", 35), ("at_most", 34), ("at_most", 35)], None)
        r = bounded(d)
        self.assertEqual(["excluded"], [f["kind"] for f in r["findings"]])
        self.assertEqual(3, len(r["gaps"]))
        self.assertTrue(all(g["kind"] == "open_bound" for g in r["gaps"]))
        self.assertEqual(
            "above", bounded(limits([("at_most", 1)], 2))["findings"][0]["kind"]
        )

    def test_C12_all_nine_role_compositions(self):
        roles = ("equal", "at_least", "at_most")
        for a, b in product(roles, repeat=2):
            d = Design()
            d.state(q("a", "source"), 1, {"x": 5})
            d.state(q("b", "doc"), 1, {"a": ref("a")})
            d.state(q("c", "doc"), 1, {"b": ref("b")})
            d.state(
                q("rule", "notes"),
                1,
                {"one": rule("a", "x", "y", a), "two": rule("b", "y", "z", b)},
            )
            expected = {
                (x, z)
                for x, y, z in product(range(5), repeat=3)
                if {"equal": x == y, "at_least": x <= y, "at_most": x >= y}[a]
                and {"equal": z == y, "at_least": z >= y, "at_most": z <= y}[b]
            }
            roles_by_order = {
                (True, True): [],
                (False, True): ["at_least"],
                (True, False): ["at_most"],
                (False, False): ["plain"],
            }
            outcomes = roles_by_order[((4, 1) in expected, (1, 4) in expected)]
            for method in ("queue", "sql"):
                result = ChainEngine(
                    d.read(1), {"P": {"b", "c"}}, method=method
                ).chain_trace("c", "z")
                self.assertEqual(outcomes, [s["role"] for s in result["sides"]], (a, b))
                if not outcomes:
                    self.assertEqual("opposed_bounds", result["excluded"][0]["reason"])

    def test_C13_exact_duration_header_and_failure_cases(self):
        threshold = [("at_least", {"amount": 1, "unit": "h"})]
        for d in (
            limits(threshold, 45, "min"),
            limits(threshold, {"amount": 45, "unit": "min"}),
        ):
            r = bounded(d, "duration-minutes")
            self.assertEqual(-15, r["findings"][0]["comparison"]["difference"])
        opposite = limits(
            [("at_least", {"amount": 45, "unit": "min"})], {"amount": 1, "unit": "h"}
        )
        self.assertEqual(
            "match", bounded(opposite, "duration-minutes")["comparisons"][0]["kind"]
        )
        for d in [
            limits(threshold, 45),
            limits(threshold, 45, "min", True),
            limits(threshold, True, "min"),
            limits(threshold, {"amount": 45, "unit": "min"}, "h"),
            limits(threshold, "TBD", "min"),
            limits(threshold, {"amount": 45, "unit": "mm"}),
        ]:
            r = bounded(d, "duration-minutes")
            self.assertFalse(r["findings"])
            self.assertFalse(r["complete"])
            self.assertEqual("not_comparable", r["limitations"][0]["limitation"])
        d = limits(
            [("at_least", Decimal("0.1234567890123456789012345678901234"))],
            Decimal("0.1234567890123456789012345678901233"),
        )
        self.assertEqual(
            {"@decimal": "-1E-34"},
            bounded(d)["findings"][0]["comparison"]["difference"],
        )

    def test_C14_C15_unavailable_and_recovery_are_explicit(self):
        d = limits([("at_least", 35)], 30)
        self.assertEqual(
            "interpretation_unavailable",
            bounded(d, "retired")["limitations"][0]["limitation"],
        )
        self.assertEqual(
            "interpretation_unavailable",
            bounded(d, "ordinal", "2")["limitations"][0]["limitation"],
        )
        engine = ChainEngine(d.read(1), frame=ordered("ordinal", "1"))
        first = engine.chain_report()
        d.state(q("d", "schedule", "two"), 2, {"rating": "TBD"})
        engine.update(d.read(2))
        unknown = engine.chain_report()
        self.assertEqual("limited", unknown["status"])
        self.assertFalse(compare_chains(first, unknown)["cleared"])
        d.state(q("d", "schedule", "three"), 3, {"rating": 32})
        engine.update(d.read(3))
        changed = engine.chain_report()
        self.assertTrue(compare_chains(first, changed)["changed"])
        d.state(q("d", "schedule", "four"), 4, {"rating": 36})
        engine.update(d.read(4))
        self.assertEqual(
            "alignment",
            compare_chains(changed, engine.chain_report())["cleared"][0]["reason"],
        )

    def test_C20_distribution_filters_inputs_before_traversal(self):
        d = door()
        for source in (
            "schedule",
            "detail",
            "plan",
            "register",
            "acoustic",
            "spec",
            "notes",
        ):
            d.issue(q(source, source), 1, [] if source == "notes" else ["architect"])

        def visible(at):
            snapshot = d.participant(at, "architect", project="P")
            return ChainEngine(
                snapshot["positions"], frame={"scope": "P", "perspective": "architect"}
            ).chain_report()

        self.assertFalse(visible(1)["findings"])
        d.distribute(
            q("notes", "clerk", "forward"), 2, q("notes", "notes"), ["architect"]
        )
        self.assertTrue(visible(2)["findings"])

    def test_C31_inventory_and_dead_ends(self):
        d = door()
        d.state(q("orphan", "acoustic"), 2, {"need": True})
        d.connection(q("orphan", "register"), 2, "P", "orphan")
        e = engine(d)
        self.assertTrue(any(g["item"] == "orphan" for g in e.dead_ends()["gaps"]))
        r = e.chain_gaps(inventory=[("d0", "room"), ("orphan", "room")])
        self.assertEqual(
            ["orphan"], [g["item"] for g in r["gaps"] if g["kind"] == "missing_link"]
        )


class Differential(unittest.TestCase):
    def test_C40_permutation_invariance(self):
        d = door()
        rows = d.read(1)
        items = list(rows)
        full = ChainEngine(rows).chain_report()
        for ordering in permutations(items[:3]):
            permuted = {k: rows[k] for k in list(ordering) + items[3:]}
            self.assertEqual(full, ChainEngine(permuted, method="sql").chain_report())

    def test_C40_incremental_vs_fresh_vs_recursive_sql(self):
        # Each snapshot can add and drop cycles, targets, roles and grounds.
        rng = Random(3012)
        members = {"P": {f"i{i}" for i in range(8)}}
        inc = ChainEngine({}, members)

        def put(rows, item, source, key, value):
            origins = frozenset({Selector(q(item, source), key)})
            rows[Field(item, source, key)] = (Position("stated", value, origins, 1),)

        rows = {}
        for step in range(100):
            i = f"i{rng.randrange(8)}"
            put(rows, i, "sheet", "x", rng.randrange(50))
            put(
                rows,
                i,
                "plan",
                "link",
                [ref(f"i{rng.randrange(8)}") for _ in range(rng.randrange(3))],
            )
            if step % 7 == 0:
                test = rng.choice(("equal", "at_least", "at_most"))
                direction = rng.choice(("referrer", "referent"))
                put(
                    rows, "r", "notes", "carry", rule("link", "x", "x", test, direction)
                )
            if step % 3 == 0:
                rows.pop(Field(f"i{rng.randrange(8)}", "sheet", "x"), None)
            frame = ordered("ordinal", "1")
            inc.update(rows, members, frame)
            fresh = ChainEngine(rows, members, frame)
            sql = ChainEngine(rows, members, frame, method="sql")
            self.assertEqual(fresh.chain_report("x"), inc.chain_report("x"), step)
            self.assertEqual(fresh.chain_report("x"), sql.chain_report("x"), step)
            self.assertEqual(set(fresh.graphs[0].by_place), set(sql.graphs[0].by_place))
        self.assertGreater(inc.stats["reused_walks"], 0)

    def test_C40_local_edit_only_invalidates_ground_using_changed_edge(self):
        d = door(n=40)
        e = engine(d, 1)
        d.state(q("d0", "plan", "two"), 2, {"room": None})
        metrics = e.update(d.read(2), frame={"scope": "P"})
        self.assertEqual(metrics["computed_walks"], 1)
        self.assertGreater(metrics["reused_walks"], 80)
        self.assertEqual(39, len(e.chain_report()["findings"]))

    def test_C40_delta_changed_evidence_and_safe_fallback(self):
        d = door(n=20)
        e = engine(d, 1)
        with self.assertRaisesRegex(WriteError, "no_previous_snapshot"):
            e.delta()
        d.state(q("d0", "plan", "new"), 2, {"room": ref("room-12")})
        e.update(d.read(2))
        delta = e.delta("seal")
        self.assertEqual(
            ("focused", 1, 2),
            (delta["mode"], delta["examined_places"], delta["comparisons"]),
        )
        self.assertEqual(["d0"], delta["changed_items"])
        self.assertTrue(delta["persisting"][0]["support_changed"])
        d.state(q("type-A", "detail", "reissue"), 3, {"seal": True})
        e.update(d.read(3))
        self.assertEqual(20, len(e.delta("seal")["cleared"]))
        e.update(d.read(3))
        self.assertEqual(0, e.delta()["examined_places"])
        e.update(d.read(3), frame={"scope": "P", "cutoff": 3})
        self.assertEqual("frame", e.delta()["fallback_reason"])
        d.connection(q("d0", "register", "gone"), 4, "P", "d0", False)
        e.update(d.read(4))
        self.assertEqual("scope", e.delta()["fallback_reason"])
        d.state(q("d1", "plan", "b"), 1, {"room": ref("unrated")})
        e.update(d.read(5))
        self.assertEqual("unsettled_selection", e.delta()["fallback_reason"])

    def test_C40_focused_vs_full_on_random_link_and_value_changes(self):
        rng = Random(3103)
        d = door(n=12)
        e = engine(d, 1)
        for step in range(2, 34):
            old = e.chain_report("seal")
            if step % 4 == 0:
                d.state(
                    q("C", "spec", str(step)),
                    step,
                    {"needs_seal": bool(rng.randrange(2))},
                )
            else:
                d.state(
                    q(f"d{rng.randrange(12)}", "plan", str(step)),
                    step,
                    {"room": rng.choice([ref("room-12"), ref("unknown"), None])},
                )
            e.update(d.read(step))
            focus = e.delta("seal")
            new = e.chain_report("seal")
            full = compare_chains(old, new)
            for bucket in (
                "cleared",
                "introduced",
                "changed",
                "ambiguous",
                "limitations",
            ):
                self.assertEqual(full[bucket], focus[bucket], (step, bucket))
            for bucket in ("support_changed", "origins_changed"):
                self.assertEqual(
                    [x for x in full["persisting"] if x[bucket]],
                    [x for x in focus["persisting"] if x[bucket]],
                )


if __name__ == "__main__":
    unittest.main()
