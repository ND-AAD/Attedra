"""Whole-issue order in direct decisions, history, structural previews and replay."""

import os
import unittest
from itertools import permutations

from attedra_ref.chain_history import report
from attedra_ref.design import Design, Field, Quad, Selector
from attedra_ref.errors import WriteError
from test_chain_fixes import project
from test_issue_order import BASE, FIELDS, account, cases

DSN = os.environ.get("ATTEDRA_DSN")
FINISH = Field("door", "sheet", "finish")


def q(item, context, source="sheet", option=None):
    return Quad(item, context, source, option)


def decision_setup(d):
    d.declare(q("A", "open", "minutes"), 0, "P", "set")
    d.state(q("door", "base", "spec"), 1, {"finish": "red"})
    for context, color in (("a", "brown"), ("b", "red")):
        d.issue(q("sheet", context), 2)
        d.state(q("door", context), 2, {"finish": color})
    d.state(q("door", "proposal", option="A"), 3, {"finish": "green"})


def sequence(d):
    first = d.state(q("window", "a"), 2, {"glass": 1})
    return d.state(q("window", "b"), 2, {"glass": 2}, after=first)


def final_values(issues, edges, withdrawal):
    """Independently replay every order of the sparse schedule, then withdraw."""
    values = set()
    for order in permutations(range(len(issues))):
        if any(order.index(a) > order.index(b) for a, b in edges):
            continue
        current = list(BASE)
        for i in order:
            for k, value in enumerate(issues[i]):
                if value is not None:
                    current[k] = None if withdrawal == (i, k) else value
        values.add(tuple(current))
    return values


def resolved(position):
    if position.state == "withdrawn":
        return None
    v = position.value
    return v["id"] if isinstance(v, dict) else v


def read_field(rows, item, prop):
    return {resolved(p) for p in rows[Field(item, "schedule", prop)]}


class WholeIssue(unittest.TestCase):
    def test_direct_and_joint_positions_match_all_164_schedules(self):
        for i, case in enumerate(cases()):
            with self.subTest(case=i):
                expected = final_values(*case)
                d = account(*case)
                rows = d.read(3)
                for field, values in zip(FIELDS, zip(*expected), strict=True):
                    self.assertEqual(set(values), read_field(rows, *field))
                actual = set()
                for candidate in d.outcomes(3)["candidates"]:
                    result = []
                    for field in FIELDS:
                        (value,) = read_field(candidate["positions"], *field)
                        result.append(value)
                    actual.add(tuple(result))
                self.assertEqual(expected, actual)

    def test_late_sequence_evidence_reconstructs_history_and_permits_directive(self):
        d = Design()
        decision_setup(d)
        self.assertTrue(d.work(2, "base", "P")["findings"])
        sequence(d)
        (position,) = d.read(2)[FINISH]
        self.assertEqual("red", position.value)
        self.assertEqual({Selector(q("door", "b"), "finish")}, position.origins)
        self.assertFalse(d.work(2, "base", "P")["findings"])
        self.assertFalse(d.history("P", mode="base"))
        d.direct(q("P", "adopt", "minutes"), 4, "A")
        self.assertEqual(1, len(d.outstanding(4, "P")))
        self.assertFalse(any(d.transition_check("P").values()))

    def test_cross_source_edges_rule_out_an_impossible_joint_order(self):
        d = Design(maintain=False)
        for source in ("sheet", "spec"):
            d.state(q("door", "a", source), 2, {"seal": False})
        for source, other in (("sheet", "spec"), ("spec", "sheet")):
            d.state(q("door", "b", source), 2, {"seal": True}, after=q("door", "a", other))
        # If both earlier rows won, the four edges would form a cycle.
        outcomes = d.outcomes(2, limit=3)["candidates"]
        results = {tuple(c["positions"][Field("door", s, "seal")][0].value
                         for s in ("sheet", "spec")) for c in outcomes}
        self.assertEqual({(True, True), (False, True), (True, False)}, results)
        for method in ("queue", "sql"):
            self.assertEqual(3, report(d, "P", 2, method=method)["coverage"]["candidates"])

    def test_tied_directive_can_follow_the_whole_proposing_issuance(self):
        d = Design()
        d.declare(q("A", "open", "minutes"), 0, "P", "set")
        d.state(q("door", "plan", option="A"), 1, {"finish": "red"})
        other = d.state(q("window", "plan", option="A"), 1, {"glass": "low-e"})
        d.direct(q("P", "adopt", "owner"), 1, "A", after=other)
        self.assertEqual(2, len(d.outstanding(1, "P")))

    def test_issuance_members_on_different_options_must_move_together(self):
        d = project()
        for name in ("A", "B"):
            d.declare(q(name, "open", "minutes"), 0, "P", name + "-set")
        for context, value in (("a", False), ("b", True)):
            d.issue(q("plan", context, "plan"), 2)
            d.state(q("door", context, "plan", "A"), 2, {"seal": value})
            d.state(q("X", context, "plan", "B"), 2, {"seal": value})
        frame = dict(mode="preview", project="P", members=["A", "B"])
        self.assertEqual(2, len(d.outcomes(2, **frame)["candidates"]))
        for method in ("queue", "sql"):
            result = report(d, at=2, method=method, **frame)
            self.assertEqual("clear", result["status"])
            self.assertEqual(2, result["coverage"]["candidates"])
        first = d.state(q("window", "a", "plan", "A"), 2, {"glass": 1})
        d.state(q("window", "b", "plan", "B"), 2, {"glass": 2}, after=first)
        rows = d.read(2, **frame)
        for item, line in (("door", "A"), ("X", "B")):
            (position,) = rows[Field(item, "plan", "seal")]
            self.assertIs(True, position.value)
            self.assertEqual({Selector(q(item, "b", "plan", line), "seal")}, position.origins)

    def test_order_uses_visible_and_corrected_intermediate_issues_only(self):
        d = Design(maintain=False)
        for context, color in (("a", "brown"), ("c", "red")):
            d.issue(q("sheet", context), 2, ["reader"])
            d.state(q("door", context), 2, {"finish": color})
            d.state(q("door", context, "unrelated"), 2, {"finish": color})
        middle = d.issue(q("sheet", "b"), 2)
        a = d.state(q("window", "a"), 2, {"width": 1})
        b = d.state(q("window", "b"), 2, {"width": 2}, after=a)
        other = d.state(q("frame", "b"), 2, {"width": 2})
        d.state(q("frame", "c"), 2, {"width": 3}, after=other)
        self.assertEqual(2, len(d.read(2)[Field("door", "unrelated", "finish")]))
        self.assertEqual(["red"], [p.value for p in d.read(2)[FINISH]])
        self.assertEqual(2, len(d.participant(2, "reader", project="P")["positions"][FINISH]))
        d.distribute(q("mail", "send", "clerk"), 3, middle, ["reader"])
        self.assertEqual(1, len(d.participant(3, "reader", project="P")["positions"][FINISH]))
        d.correct(q("remove", "late", "clerk"), 4, b, erroneous=True)
        self.assertEqual(2, len(d.read(2)[FINISH]))
        d.correct(q("restore", "late", "clerk"), 5, b, values={"width": 4})
        self.assertEqual(["red"], [p.value for p in d.read(2)[FINISH]])

    def test_contradiction_on_sibling_row_is_rejected_atomically(self):
        d = Design(maintain=False)
        a = d.state(q("door", "a"), 2, {"finish": "brown"})
        b = d.state(q("window", "b"), 2, {"glass": 2})
        d.state(q("door", "b"), 2, {"finish": "red"}, after=a)
        before = d.read(2)
        with self.assertRaisesRegex(WriteError, "inconsistent_order"):
            d.state(q("window", "a"), 2, {"glass": 1}, after=b)
        self.assertEqual(before, d.read(2))
        # Different effective dates are independent, unless retimed to the same tick.
        later = d.state(q("window", "a"), 3, {"glass": 1}, after=b)
        with self.assertRaisesRegex(WriteError, "inconsistent_order"):
            d.correct(q("change", "late", "clerk"), 4, later, effective=2)
        self.assertEqual(before, d.read(2))

    @unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
    def test_reopened_history_and_archive_use_the_same_order(self):
        import psycopg
        from attedra_ref.native import NativeSession
        from attedra_ref.native_archive import export_archive, restore_archive
        from attedra_ref.scratch import scratch_store

        dsn = self.enterContext(scratch_store(DSN, native=True))
        with psycopg.connect(dsn) as conn:
            s = NativeSession(conn)
            with s.batch():
                decision_setup(s)
            sequence(s)
            s.direct(q("P", "adopt", "minutes"), 4, "A")
            archive, checksum = export_archive(conn)
        fresh = self.enterContext(scratch_store(DSN, native=True))
        with psycopg.connect(fresh) as conn:
            restore_archive(conn, archive, trusted_sha256=checksum)
        for db in (dsn, fresh):
            with psycopg.connect(db) as conn:
                s = NativeSession(conn)
                self.assertFalse(s.work(2, "base", "P")["findings"])
                self.assertEqual(["duty"], [r["kind"] for r in s.history("P", mode="base")])
                self.assertEqual(1, len(s.outstanding(4, "P")))
                self.assertFalse(any(s.audit().values()))
