"""Finite issue-order oracle. The expected side never calls an Attedra resolver.

One schedule can describe both an opening and the two details it may cite.
Every revision at tick 2 is a whole issue, including its omitted fields.
An optional tick-3 withdrawal selects one exact property of a tick-2 issue.
"""

from itertools import permutations
from random import Random
import unittest

from attedra_ref.chain_history import report
from attedra_ref.design import Design, Quad, Selector


SEED = 0xA77E04
FIELDS = (("door", "detail"), ("door", "seal"), ("X", "seal"), ("Y", "seal"))
BASE = ("X", False, True, False)


def cases():
    """(Issue values, earlier/later issue pairs, optional withdrawal selector)."""
    together = (("X", False, False, True), ("X", True, True, False))
    yield together, ((0, 1),), None
    yield together, (), (0, 1)
    yield (("X", False, True, None), ("X", False, True, None)), ((0, 1),), None
    yield (
        (
            ("X", False, True, False),
            ("X", True, True, False),
            ("Y", False, True, False),
        ),
        (),
        None,
    )
    rng = Random(SEED)
    for _ in range(160):
        n = rng.randint(2, 4)
        issues = []
        for _ in range(n):
            # An omitted property carries forward from its actual predecessor.
            detail = rng.choice(("X", "Y", None))
            seal = rng.choice((True, False, None) if detail else (True, False))
            issues.append(
                (
                    detail,
                    seal,
                    rng.choice((True, False, None)),
                    rng.choice((True, False, None)),
                )
            )
        edges = tuple((rng.randrange(j), j) for j in range(1, n) if rng.random() < 0.45)
        eligible = [
            (i, k)
            for i, row in enumerate(issues)
            for k, value in enumerate(row)
            if value is not None
        ]
        withdrawal = rng.choice(eligible) if rng.random() < 0.5 else None
        yield tuple(issues), edges, withdrawal


def oracle(issues, edges, withdrawal):
    """Replay raw assignments in every admissible permutation, with no graph engine."""
    outcomes = []
    witnesses = set()
    for order in permutations(range(len(issues))):
        if any(order.index(a) > order.index(b) for a, b in edges):
            continue
        values = list(BASE)
        carriers = [-1] * len(BASE)
        for index in order:
            for k, value in enumerate(issues[index]):
                if value is not None:
                    values[k], carriers[k] = value, index
        if withdrawal:
            target, k = withdrawal
            if carriers[k] == target:
                values[k] = None
        detail, direct, x, y = values
        carried = {"X": x, "Y": y, None: None}[detail]
        # The report sees only the selected detail and the door. Empty
        # positions do not enter a pair. False is itself a stated value.
        findings = set()
        if direct is not None and carried is not None and direct != carried:
            findings.add((detail, direct, carried))
            for k in (0, 1, 2 if detail == "X" else 3):
                witnesses.add((detail, direct, carried, *FIELDS[k], str(carriers[k])))
        outcomes.append(findings)
    assert outcomes
    possible = set.union(*outcomes)
    definite = set.intersection(*({row[0] for row in outcome} for outcome in outcomes))
    return definite, possible, witnesses, len(outcomes)


def q(item, context, source="schedule"):
    return Quad(item, str(context), source, None)


def ref(item):
    return {"@ref": "item", "id": item}


def account(issues, edges, withdrawal):
    d = Design(maintain=False)
    d.connection(q("membership", "base", "register"), 0, "P", "door")
    d.state(
        q("rule", "base", "notes"),
        0,
        {
            "mapping": {
                "@carry": {
                    "scope": ref("P"),
                    "toward": "referrer",
                    "along": "detail",
                    "pairs": [["seal", "seal", "equal"]],
                }
            }
        },
    )
    for index, row in enumerate((BASE, *issues), -1):
        tick = 1 if index == -1 else 2
        by_item = {}
        for (item, prop), value in zip(FIELDS, row, strict=True):
            if value is not None:
                by_item.setdefault(item, {})[prop] = (
                    ref(value) if prop == "detail" else value
                )
        d.issue(q("schedule", index), tick)
        for item, values in by_item.items():
            # Only the door row references the predecessor. That evidence
            # orders the two schedule issues, including their detail rows.
            after = next((q("door", a) for a, b in edges if b == index), None)
            d.state(
                q(item, index), tick, values, after=after if item == "door" else None
            )
    if withdrawal:
        target, k = withdrawal
        item, prop = FIELDS[k]
        d.issue(q("editor", "stop", "editor"), 3)
        d.withdraw(
            q("withdrawal", "stop", "editor"), 3, Selector(q(item, target), prop)
        )
    return d


def observed(result):
    """Read public finding witnesses, including evidence in grouped alternatives."""
    assert result["complete"], result["limitations"]
    definite, possible, witnesses = set(), set(), set()

    def include(row, certain):
        for choice in row.get("alternatives", [row]):
            values = {s["ground"]["item"]: s["value"] for s in choice["sides"]}
            direct = values.pop("door")
            ((detail, carried),) = values.items()
            if certain:
                definite.add(detail)
            possible.add((detail, direct, carried))
            for origin in choice["basis"]:
                if origin["source"] == "schedule":
                    witnesses.add(
                        (
                            detail,
                            direct,
                            carried,
                            origin["item"],
                            origin["property"],
                            origin["context"],
                        )
                    )

    for row in result["findings"]:
        include(row, True)
    for event in result["ambiguous"]:
        if event["collection"] == "findings":
            for row in event["candidates"]:
                if row:
                    include(row, False)
    return definite, possible, witnesses


class WholeIssueDifferential(unittest.TestCase):
    def test_complete_order_oracle(self):
        for index, case in enumerate(cases()):
            expected, possible, witnesses, count = oracle(*case)
            d = account(*case)
            for method in ("queue", "sql"):
                with self.subTest(
                    seed=SEED, index=index, case=case, orders=count, method=method
                ):
                    result = report(
                        d, "P", 3, property="seal", items=["door"], method=method
                    )
                    self.assertEqual((expected, possible, witnesses), observed(result))
