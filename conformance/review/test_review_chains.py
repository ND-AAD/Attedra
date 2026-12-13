"""Independent checks of the 0.3.0 development profile and draft §§4–8.

The queue and SQL engines share graph compilation, tie selection and comparison.
Construct expected answers from the raw graph or whole issues before using either.
"""

from itertools import permutations, product
import unittest

from attedra_ref import chain_history
from attedra_ref.chain_history import periods, report
from attedra_ref.chains import ChainEngine, compare_chains
from attedra_ref.design import Design, Field, Quad, Selector


def q(item, source, context="1", option=None):
    return Quad(item, str(context), source, option)


def ref(item):
    return {"@ref": "item", "id": item}


def rule(direction="referrer", test="equal"):
    return {
        "@carry": {
            "scope": ref("P"),
            "along": "detail",
            "toward": direction,
            "pairs": [["seal", "seal", test]],
        }
    }


NODES = "XYZ"


def distances(edges):
    """Floyd–Warshall on the intended directed arcs, before link encoding."""
    dist = {
        (a, b): 0 if a == b else 1 if (a, b) in edges else float("inf")
        for a, b in product(NODES, repeat=2)
    }
    for k, a, b in product(NODES, repeat=3):
        dist[a, b] = min(dist[a, b], dist[a, k] + dist[k, b])
    return dist


def graph_rows(edges, direction):
    d = Design(maintain=False)
    d.state(q("mapping", "notes"), 1, {"carry": rule(direction)})
    d.state(q("X", "sheet"), 1, {"seal": False})
    d.state(q("Y", "sheet"), 1, {"seal": True})
    links = edges if direction == "referent" else [(b, a) for a, b in edges]
    for item in NODES:
        targets = sorted(b for a, b in links if a == item)
        d.state(q(item, "plan"), 1, {"detail": list(map(ref, targets))})
    return d.read(1)


class GraphOracle(unittest.TestCase):
    def test_all_three_item_graphs_and_reverse_encodings(self):
        """C04–08, C40. All 64 loop-free digraphs, including directed cycles."""
        arcs = list(permutations(NODES, 2))
        scopes = {"P": set(NODES)}
        for direction in ("referent", "referrer"):
            engine = ChainEngine({}, scopes)
            prior = set()
            for mask in range(1 << len(arcs)):
                with self.subTest(direction=direction, mask=mask):
                    edges = {e for i, e in enumerate(arcs) if mask & (1 << i)}
                    dist = distances(edges)
                    conflicts = {v for v in NODES if max(dist["X", v], dist["Y", v]) < 3}
                    rows = graph_rows(edges, direction)
                    engine.update(rows)
                    sql = ChainEngine(rows, scopes, method="sql")
                    delta = engine.delta("seal")
                    self.assertEqual(
                        prior - conflicts,
                        {r["before"]["item"] for r in delta["cleared"]},
                    )
                    self.assertEqual(conflicts - prior, {r["item"] for r in delta["introduced"]})
                    prior = conflicts
                    for place in NODES:
                        trace = engine.chain_trace(place, "seal")
                        self.assertEqual(trace, sql.chain_trace(place, "seal"))
                        self.assertEqual(int(place in conflicts), len(trace["findings"]))
                        expected = {g: dist[g, place] for g in "XY" if dist[g, place] < 3}
                        self.assertEqual(
                            expected,
                            {s["ground"]["item"]: s["distance"] for s in trace["sides"]},
                        )
                        self.assertEqual(len(expected), len(trace["sides"]))
                        for side in trace["sides"]:
                            self.check_proof(side, edges, dist, rows, direction)

    def check_proof(self, side, edges, dist, rows, direction):
        start, end = side["ground"]["item"], side["item"]
        proof, support = side["proof"], side["support"]
        states = proof["states"]
        arcs = []
        for src, idx, dst in proof["edges"]:
            a, b = states[src]["item"], states[dst]["item"]
            hop = support[idx]
            owner, target = (a, b) if direction == "referent" else (b, a)
            self.assertEqual((owner, b), (hop["link"]["item"], hop["receiver"]))
            self.assertEqual("mapping", hop["rule"]["item"])
            (link,) = rows[Field(owner, "plan", "detail")]
            self.assertEqual(ref(target), link.value[hop["index"]])
            arcs.append((a, b))
        # Every arc on any walk to this side, including non-shortest cycles.
        self.assertCountEqual(
            arcs, [(a, b) for a, b in edges if dist[start, a] < 3 and dist[b, end] < 3]
        )
        path = [start] + [support[i]["receiver"] for i in side["route"]]
        self.assertEqual(end, path[-1])
        self.assertEqual(dist[start, end], len(path) - 1)
        self.assertTrue(all(e in edges for e in zip(path, path[1:])))


# Only A disagrees. A shares its link with B and its value with C.
ISSUES = {"A": ("X", False), "B": ("X", True), "C": ("Y", False)}
CATALOG = {"X": True, "Y": False}


def project(*, bounds=False):
    d = Design(maintain=False)
    d.connection(q("member", "register"), 0, "P", "door")
    rules = (
        {"min": rule(test="at_least"), "max": rule(test="at_most")} if bounds else {"carry": rule()}
    )
    d.state(q("mapping", "notes"), 1, rules)
    for item, value in CATALOG.items():
        d.state(q(item, "spec"), 1, {"seal": 35 if bounds else value})
    d.state(q("door", "plan"), 1, {"detail": ref("X"), "seal": 30 if bounds else False})
    return d


def issue_order(order, *, ordered):
    d = project()
    prev = None
    for name in order:
        item, value = ISSUES[name]
        prev = d.state(
            q("door", "plan", name),
            2,
            {"detail": ref(item), "seal": value},
            after=prev if ordered else None,
        )
    return d


class WholeIssueOrders(unittest.TestCase):
    def test_C16_every_explicit_order_uses_one_whole_issue(self):
        for order in permutations(ISSUES):
            d = issue_order(order, ordered=True)
            winner = order[-1]
            item, value = ISSUES[winner]
            for method in ("queue", "sql"):
                with self.subTest(order=order, method=method):
                    result = ChainEngine(d.read(2), method=method).chain_trace("door", "seal")
                    self.assertTrue(result["complete"])
                    self.assertFalse(result["ambiguous"])
                    self.assertEqual(value != CATALOG[item], bool(result["findings"]))
                    (pair,) = result["comparisons"]
                    self.assertEqual([value, CATALOG[item]], [s["value"] for s in pair["sides"]])
                    self.assertEqual(winner, pair["sides"][0]["end"]["context"])
                    self.assertEqual(winner, pair["support"][0]["link"]["context"])
                    self.assertEqual(item, pair["sides"][1]["end"]["item"])

    def test_C16_coincident_values_cannot_hide_a_feasible_winner(self):
        """§4.4. Requiring both origins of each value to win drops A."""
        outcomes = []
        for order in permutations(ISSUES):
            item, value = ISSUES[order[-1]]
            outcomes.append(CATALOG[item] != value)
        self.assertCountEqual([True] * 2 + [False] * 4, outcomes)
        actual = []
        for order in permutations(ISSUES):
            d = issue_order(order, ordered=False)
            for method in ("queue", "sql"):
                result = report(d, "P", 2, property="seal", method=method)
                actual.append(result["status"])
        self.assertEqual(["ambiguous"] * 12, actual)

    def test_C16_possible_disagreement_cannot_end_established_period(self):
        """§8.4. A is feasible, so there is no definite ending at tick 2."""
        d = issue_order("ABC", ordered=False)
        (story,) = periods(d, "P", mode="base")
        self.assertEqual(1, story["begin"]["at"])
        self.assertIsNone(story["end"])


ORDERED = dict(interpretation="ordinal", version="1")


class HistoryAndEvidence(unittest.TestCase):
    def test_C18_limit_propagates_to_receivers_but_not_independent_conflicts(self):
        d = project()
        for value in (True, False):
            d.state(q("X", "spec", str(value)), 2, {"seal": value})
        d.state(q("lever", "schedule"), 2, {"seal": True})
        d.state(q("lever", "spec"), 2, {"seal": False})
        engine = ChainEngine(d.read(2), max_candidates=1)
        result = engine.chain_report("seal")
        self.assertEqual({"X", "door"}, {e["item"] for e in result["limitations"]})
        self.assertEqual(["lever"], [r["item"] for r in result["findings"]])
        self.assertTrue(engine.chain_trace("lever", "seal")["complete"])
        self.assertEqual("limited", engine.chain_trace("door", "seal")["status"])

    def test_C19_membership_changes_only_in_the_rule_scope(self):
        d = project()
        local = rule()
        local["@carry"]["scope"] = ref("Q")
        d.state(q("mapping", "notes", 2), 2, {"carry": local})
        entered = d.connection(q("q_member", "register", 3), 3, "Q", "door")
        left = d.connection(q("q_member", "register", 4), 4, "Q", "door", False)
        # The door stays in reporting scope P even after the rule moves to Q.
        first, second = periods(d, "P", mode="base")
        self.assertEqual((1, 2), (first["begin"]["at"], first["end"]["at"]))
        self.assertEqual((3, 4), (second["begin"]["at"], second["end"]["at"]))
        self.assertEqual("carry_ended", second["end"]["cause"])
        self.assertIn(entered, second["begin"]["records"])
        self.assertIn(left, second["end"]["records"])
        (hop,) = second["changes"][0]["findings"][0]["support"]
        self.assertEqual("Q", hop["scope"])
        self.assertEqual("q_member", hop["membership"][0]["origins"][0]["item"])

    def test_C20_later_distribution_controls_withdrawal_visibility(self):
        d = project()
        for source in ("plan", "register", "spec", "notes"):
            d.issue(q(source, source), 1, ["architect"])
        d.withdraw(q("withdraw", "clerk", 2), 2, Selector(q("door", "plan"), "detail"))
        release = d.issue(q("clerk", "clerk", 2), 2, ["owner"])
        d.distribute(q("clerk", "clerk", 3), 3, release, ["architect"])
        for method in ("queue", "sql"):
            for at in (1, 2, 3):
                for party, until in [(None, 2), ("architect", 3)]:
                    with self.subTest(method=method, at=at, party=party):
                        result = report(d, "P", at, participant=party, method=method)
                        self.assertEqual(at < until, bool(result["findings"]))
                        if at < until:
                            self.assertNotIn("clerk", str(result))
                        else:
                            (absent,) = result["absent"]
                            self.assertEqual("withdrawn", absent["reason"])
                            self.assertEqual("2", absent["origins"][0]["context"])

    def test_C29_late_agreement_splits_history_then_correction_rejoins_it(self):
        d = project()
        prefix = periods(d, "P")
        resumed = d.state(q("X", "spec", 6), 6, {"seal": True})
        original = periods(d, "P")
        agreement = d.state(q("X", "spec", 4), 4, {"seal": False})
        old, new = periods(d, "P")
        self.assertEqual(dict(at=4, cause="alignment", records=(agreement,)), old["end"])
        self.assertEqual((6, (resumed,)), (new["begin"]["at"], new["begin"]["records"]))
        if hasattr(chain_history, "incremental"):
            self.assertEqual((old, new), chain_history.incremental(d, "P", start=4, seed=prefix))
        d.correct(q("X", "clerk", 7), 7, agreement, erroneous=True)
        self.assertEqual(original, periods(d, "P", method="sql"))
        if hasattr(chain_history, "incremental"):
            self.assertEqual(original, chain_history.incremental(d, "P", start=4, seed=prefix))
        self.assertIsNone(prefix[0]["end"])

    def test_C06_remove_alternate_then_last_route(self):
        d = project()
        extra = d.state(q("door", "other", 2), 2, {"detail": ref("X")})
        first = d.withdraw(q("w", "clerk", 3), 3, Selector(extra, "detail"))
        last = d.withdraw(q("w", "clerk", 4), 4, Selector(q("door", "plan"), "detail"))
        (story,) = periods(d, "P", mode="base")
        self.assertEqual([1, 2, 1], [len(c["findings"][0]["support"]) for c in story["changes"]])
        self.assertEqual((first,), story["changes"][-1]["records"])
        self.assertEqual(dict(at=4, cause="carry_ended", records=(last,)), story["end"])

    def test_C11_alignment_requires_the_failed_comparison_to_pass(self):
        d = project(bounds=True)
        revision = d.state(q("door", "plan", 2), 2, {"seal": 35})
        before, after = [report(d, "P", t, **ORDERED) for t in (1, 2)]
        self.assertEqual("alignment", compare_chains(before, after)["cleared"][0]["reason"])
        (story,) = periods(d, "P", mode="base", **ORDERED)
        self.assertEqual(dict(at=2, cause="alignment", records=(revision,)), story["end"])

    def test_existing_maximum_pass_is_not_alignment_after_minimum_loss(self):
        """§§7.4, 8.5. The minimum disappears. The maximum never failed."""
        d = project(bounds=True)
        d.withdraw(q("w", "clerk", 2), 2, Selector(q("mapping", "notes"), "min"))
        before, after = [report(d, "P", t, **ORDERED) for t in (1, 2)]
        self.assertCountEqual(["below", "match"], [r["kind"] for r in before["comparisons"]])
        self.assertEqual(["match"], [r["kind"] for r in after["comparisons"]])
        delta = compare_chains(before, after)
        (story,) = periods(d, "P", mode="base", **ORDERED)
        self.assertEqual(
            ("lost_applicability", "carry_ended"),
            (delta["cleared"][0]["reason"], story["end"]["cause"]),
        )

    def test_C07_bad_referent_in_P_cannot_limit_disjoint_property_in_Q(self):
        """§§3.1, 7.2. A malformed forward link currently limits every scope."""
        d = project()
        d.state(q("mapping", "notes", 2), 2, {"carry": rule("referent")})
        d.state(q("door", "plan", 2), 2, {"detail": [ref("door"), "bad"]})
        d.connection(q("lever", "register"), 0, "Q", "lever")
        d.state(q("lever", "schedule"), 1, {"finish": "brass"})
        self.assertFalse(report(d, "P", 2, property="seal")["complete"])
        self.assertTrue(report(d, "Q", 2, property="finish")["complete"])

    def test_C27_identical_reissues_update_trace_only(self):
        """Draft §8.3. Exact reissues currently append 20 support changes."""
        d = project()
        for tick in range(2, 22):
            d.state(q("door", "plan", tick), tick, {"detail": ref("X")})
        (latest,) = report(d, "P", 21)["findings"]
        self.assertEqual("21", latest["support"][0]["link"]["context"])
        (story,) = periods(d, "P", mode="base")
        self.assertEqual(["initial"], [c["cause"] for c in story["changes"]])

    def test_C30_endpoint_withdrawal_is_distinct_from_link_loss(self):
        """Draft §8.5. A single end withdrawal has an unambiguous cause."""
        d = project()
        action = d.withdraw(q("w", "clerk", 2), 2, Selector(q("X", "spec"), "seal"))
        (story,) = periods(d, "P", mode="base")
        self.assertEqual(dict(at=2, cause="withdrawal", records=(action,)), story["end"])

    def test_option_retirement_excludes_unrelated_contemporaneous_cost(self):
        """§8.5. Retirement currently cites the entire batch as its cause."""
        d = project()
        d.declare(q("A", "minutes", 0), 0, "P", "layout")
        d.state(q("door", "plan", 2, "A"), 2, {"detail": None})
        action = d.retire(q("A", "minutes", 3), 3)
        d.state(q("cost", "estimator", 3), 3, {"price": 120})
        (clearing,) = periods(d, "P", mode="option", option="A")
        self.assertEqual((action,), clearing["end"]["records"])
