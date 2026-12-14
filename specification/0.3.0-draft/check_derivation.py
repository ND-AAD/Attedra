"""Check the static examples in the adjacent Chained_Assertions.md draft.

Run python3 -B check_derivation.py with Python 3.9 or later and its standard
sqlite3 module. The two evaluators share the same resolved graph. These checks
do not cover chronology, admission, options, recorded work or persistence.
"""

from collections import defaultdict, deque
from contextlib import closing
from copy import deepcopy
from itertools import product
import json
from operator import eq, ge, le
from pathlib import Path
from random import Random
import re
import sqlite3


DRAFT = Path(__file__).resolve().with_name("Chained_Assertions.md")
COORDINATES = ("item", "context", "source", "option")
ROLES = ("plain", "at_least", "at_most")
TESTS = ("equal", "at_least", "at_most")
DOOR = ("door-105", "acoustic_seal")
MEMBERS = {"P", "door-105", "room-12"}


def read_examples(text):
    """Read the three C01 blocks without depending on draft clause numbers."""
    heading = re.search(r"^(#{1,6})[ \t]+[^\n]*\bC01\b[^\n]*$", text, re.M)
    assert heading, "Expected a C01 heading"
    following = text[heading.end() :]
    level = len(heading[1])
    section = re.split(rf"^#{{1,{level}}}[ \t]", following, maxsplit=1, flags=re.M)[0]
    blocks = re.findall(r"^```json[ \t]*\n(.*?)\n```[ \t]*$", section, re.M | re.S)
    assert len(blocks) == 3, "Expected C01 input, request and finding as JSON blocks"
    records, request, finding = map(json.loads, blocks)
    assert request["read"] == "chain_report"
    assert request["frame"]["scope"] == {"@ref": "item", "id": "P"}
    assert request["frame"]["design"] == {"mode": "base"}
    assert request["frame"]["perspective"] == "record"
    assert request["frame"]["interpretation"] is None
    assert all(row["option"] is None for row in records)
    assert request["property"] == finding["property"]
    assert (finding["item"], finding["property"]) == DOOR
    assert (
        len({tuple(row[k] for k in COORDINATES) for row in records})
        == len(records)
        == 8
    )
    return records, finding


def selector(row, name):
    return {"@ref": "assertion", **{k: row[k] for k in COORDINATES}, "property": name}


def compile_example(rows, members):
    """Narrow C01 input grammar. All rules are in P, links are single refs."""
    fields = [(r, p, v) for r in rows for p, v in r["values"].items()]
    grounds = {}
    edges = []
    for row, prop, value in fields:
        if not isinstance(value, dict) or "@carry" not in value:
            origin = (row["source"], row["item"], prop)
            assert origin not in grounds
            grounds[origin] = (selector(row, prop), value)
            continue
        rule = value["@carry"]
        assert rule["scope"] == {"@ref": "item", "id": "P"}
        assert rule["toward"] in {"referent", "referrer"}
        for link, name, target in fields:
            if name != rule["along"]:
                continue
            assert target["@ref"] == "item"
            a, b = link["item"], target["id"]
            if rule["toward"] == "referrer":
                a, b = b, a
            if b not in members:
                continue
            for i, (src, dst, test) in enumerate(rule["pairs"]):
                assert test in TESTS
                proof = {
                    "link": selector(link, name),
                    "rule": selector(row, prop),
                    "pair": i,
                }
                edges.append(((a, src), (b, dst), test, proof))
    return grounds, edges


def compose(role, test):
    if test == "equal":
        return role
    if role == "plain" or role == test:
        return test
    return None


def queued_closure(seeds, edges):
    """Return one shortest proof per state and every additional supporting step."""
    outgoing = defaultdict(list)
    for i, (a, b, test, _) in enumerate(edges):
        outgoing[a].append((i, b, test))
    pending = deque(seeds)
    parent = dict.fromkeys(seeds)
    supports = defaultdict(set)
    while pending:
        src = pending.popleft()
        g, place, role = src
        for i, receiver, test in outgoing[place]:
            result = compose(role, test)
            if result is None:
                continue
            dst = (g, receiver, result)
            supports[dst].add((src, i))
            if dst not in parent:
                parent[dst] = (src, i)
                pending.append(dst)
    return parent, supports


def sql_closure(seeds, edges):
    """An independent recursive relation over the same already-compiled graph."""
    places = {p for _, p, _ in seeds} | {p for a, b, _, _ in edges for p in (a, b)}
    labels = sorted(places)
    ids = {p: i for i, p in enumerate(labels)}
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE seed(g INTEGER, p INTEGER, role TEXT)")
        db.execute("CREATE TABLE hop(a INTEGER, b INTEGER, op TEXT)")
        db.executemany(
            "INSERT INTO seed VALUES (?,?,?)",
            [(i, ids[p], r) for i, (_, p, r) in enumerate(seeds)],
        )
        db.executemany(
            "INSERT INTO hop VALUES (?,?,?)",
            [(ids[a], ids[b], t) for a, b, t, _ in edges],
        )
        rows = db.execute("""
            WITH RECURSIVE sides(g,p,role) AS (
                SELECT g,p,role FROM seed
                UNION
                SELECT g,b,CASE WHEN op='equal' THEN role ELSE op END
                FROM sides JOIN hop ON p=a
                WHERE role='plain' OR op='equal' OR op=role
            )
            SELECT g,p,role FROM sides
        """)
        return {(seeds[i][0], labels[p], role) for i, p, role in rows}


def evaluate(rows, members):
    grounds, edges = compile_example(rows, members)
    seeds = [(g, g[1:], "plain") for g in grounds]
    parent, supports = queued_closure(seeds, edges)
    assert set(parent) == sql_closure(seeds, edges)
    by_place = defaultdict(list)
    for state in sorted(parent):
        origin, place, role = state
        if place[1] != DOOR[1]:
            continue
        cursor = state
        route = []
        while parent[cursor] is not None:
            cursor, i = parent[cursor]
            route.append(edges[i][3])
        end, raw = grounds[origin]
        by_place[place].append((end, raw, role, route[::-1], len(supports[state])))
    return by_place


def check_door(records, finding):
    result = evaluate(records, MEMBERS)[DOOR]
    assert len(result) == len(finding["sides"]) == 2
    assert finding["kind"] == "conflict" and finding["inherited"] is False
    assert result[0][1] is False and result[1][1] is True
    assert len(finding["support"]) == 3
    for expected, (end, value, role, route, _) in zip(finding["sides"], result):
        assert expected["end"] == end and expected["role"] == role == "plain"
        assert expected["value"] is value
        assert all(type(i) is int and 0 <= i < 3 for i in expected["route"])
        assert [finding["support"][i] for i in expected["route"]] == route
    assert sum(len(s[3]) for s in result) == finding["distance"] == 3
    cited = [s[0] for s in result] + [
        h[k] for h in finding["support"] for k in ("link", "rule")
    ]
    assert len({json.dumps(r, sort_keys=True) for r in cited}) == len(records)
    for i in range(len(records)):
        assert len(evaluate(records[:i] + records[i + 1 :], MEMBERS)[DOOR]) == 1
    assert len(evaluate(records, MEMBERS - {"room-12"})[DOOR]) == 1
    assert not evaluate(records, MEMBERS - {"door-105"})[DOOR]
    direct = [r for r in records if "carry" not in r["values"]]
    assert not evaluate(direct, MEMBERS)[DOOR]
    print(
        "C01 verified two sides, distance 3, eight selectors, omissions and scope changes."
    )


def check_long_paths():
    for n in (1, 101, 1001):
        edges = [(i, i + 1, "equal", None) for i in range(n)]
        for graph in (edges, edges + [(n, 0, "equal", None)]):
            for seeds in ([], [("g", 0, "plain")]):
                parent, supports = queued_closure(seeds, graph)
                assert set(parent) == sql_closure(seeds, graph)
                assert len(parent) == (n + 1 if seeds else 0)
                if seeds:
                    assert sum(map(len, supports.values())) == len(graph)
    print(
        "Paths of 1, 101 and 1,001 hops checked with and without a cycle and a ground."
    )


def check_roles(text):
    """Identify the role table by its header, independent of section titles."""
    relation = dict(zip(ROLES, (eq, ge, le)))
    table = []
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            if table:
                break
            continue
        cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
        if not table and cells[0] != "Incoming":
            continue
        if not all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            table.append(cells)
    assert table and table[0] == ["Incoming", *TESTS], "Expected role table headers"
    assert all(len(row) == 4 for row in table)
    assert [row[0] for row in table[1:]] == list(ROLES)
    for first, test in product(ROLES, TESTS):
        second = ROLES[TESTS.index(test)]
        consequences = {
            (a, c)
            for a, b, c in product(range(6), repeat=3)
            if relation[first](b, a) and relation[second](c, b)
        }
        result = compose(first, test)
        assert table[1 + ROLES.index(first)][1 + TESTS.index(test)] == (
            result or "stop"
        )
        if result is None:
            assert len(consequences) == 36
        else:
            assert consequences == {
                (x, z) for x, z in product(range(6), repeat=2) if relation[result](z, x)
            }
    print(
        "All nine role combinations agree with relational composition on integers 0 to 5."
    )


def check_shared_detail(records):
    links = {p: row for row in records if row["item"] == DOOR[0] for p in row["values"]}
    assert set(links) == {"detail", "room"}
    rows = [row for row in records if row["item"] != DOOR[0]]
    doors = [f"door-{i}" for i in range(105, 145)]
    for name in doors:
        detail, room = deepcopy(links["detail"]), deepcopy(links["room"])
        detail["item"] = room["item"] = name
        if name == doors[-1]:
            room["values"]["room"]["id"] = "unrated"
        rows.extend((detail, room))
    rows.append({**links["detail"], "source": "A-602"})
    sides = evaluate(rows, MEMBERS | set(doors) | {"unrated"})
    assert {d for d in doors if len(sides[(d, DOOR[1])]) == 2} == set(doors[:-1])
    assert all({s[1] for s in sides[(d, DOOR[1])]} == {False, True} for d in doors[:-1])
    assert [s[1] for s in sides[(doors[-1], DOOR[1])]] == [False]
    assert sorted(s[-1] for s in sides[DOOR]) == [1, 2]
    print(
        "39 of 40 doors receive both sides. Two proofs supply the first door's detail."
    )


def check_random_graphs():
    rng = Random(3012)
    for case in range(200):
        size = rng.randrange(1, 20)
        edges = [
            (rng.randrange(size), rng.randrange(size), rng.choice(TESTS), None)
            for _ in range(rng.randrange(size * 4 + 1))
        ]
        seeds = [(i, rng.randrange(size), "plain") for i in range(rng.randrange(6))]
        expected = sql_closure(seeds, edges)
        for order in (edges, edges[::-1]):
            assert set(queued_closure(seeds, order)[0]) == expected, case
    print("Queue closure in both edge orders matches SQL on 200 seeded static graphs.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so assertions are active.")
    draft = DRAFT.read_text(encoding="utf-8")
    inputs, expected_finding = read_examples(draft)
    check_door(inputs, expected_finding)
    check_long_paths()
    check_roles(draft)
    check_shared_detail(inputs)
    check_random_graphs()
