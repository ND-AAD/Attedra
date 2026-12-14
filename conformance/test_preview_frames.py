"""Registered previews use a canonical selection and preserve the naming record."""

import os
import unittest

from attedra_ref.chain_history import compare, report
from attedra_ref.design import Design, Quad
from attedra_ref.errors import WriteError

PROJECT = "P"
REQUEST = Quad("door", "request", "sheet", None)
NAMED = Quad("study", "registered", "owner", None)
PROPOSAL = Quad("door", "proposal", "sheet", "A")
DSN = os.environ.get("ATTEDRA_DSN")


def populate(d):
    d.issue(Quad("register", "scope", "register", None), 0, ["reviewer"])
    d.connection(Quad("door", "scope", "register", None), 0, PROJECT, "door")
    for line in ("A", "B"):
        d.declare(Quad(line, "open", "owner", None), 0, PROJECT, line + "-set")
    d.issue(Quad("sheet", "proposal", "sheet", None), 1, ["reviewer"])
    d.state(PROPOSAL, 1, {"finish": "oak"})
    d.state(Quad("door", "other", "spec", "B"), 1, {"finish": "paint"})
    d.request(REQUEST, 2, "finish")
    d.register(NAMED, 3, PROJECT, ["B", "A"])


class PreviewFrames(unittest.TestCase):
    def setUp(self):
        self.d = Design()
        populate(self.d)

    def test_registration_replays_by_members_from_the_request_tick(self):
        d = self.d
        args = dict(project=PROJECT, mode="preview")
        expected = d.answer(REQUEST, 4, members=["A", "B"], **args)
        self.assertEqual(("fulfilled", 2), (expected["state"], expected["at"]))
        self.assertEqual(expected, d.answer(REQUEST, 4, members=NAMED, **args))
        self.assertEqual(expected, d.answer(REQUEST, 4, members=iter(["B", "A"]), **args))
        self.assertEqual("outstanding", d.answer(REQUEST, 4)["state"])

    def test_chain_reports_and_deltas_keep_the_registered_address(self):
        for method in ("queue", "sql"):
            for participant in (None, "reviewer"):
                with self.subTest(method=method, participant=participant):
                    args = dict(mode="preview", method=method, participant=participant)
                    actual = report(self.d, PROJECT, 4, members=NAMED, **args)
                    frame = actual["frame"]["design"]
                    self.assertEqual(["A", "B"], frame["members"])
                    self.assertEqual({"@ref": "assertion", **NAMED._asdict()}, frame.pop("registration"))
                    self.assertEqual(report(self.d, PROJECT, 4, members=["B", "A", "B"], **args), actual)
                    self.assertEqual("clear" if participant else "conflict", actual["status"])
        result = compare(self.d, PROJECT, 4, dict(mode="base"), dict(mode="preview", members=NAMED))
        self.assertEqual(["A", "B"], result["after"]["design"]["members"])
        self.assertEqual(1, len(result["introduced"]))

    def test_reject_invalid_premature_or_foreign_selections(self):
        for members, project, tick, code in (
            (NAMED, PROJECT, 2, "unavailable_at_cutoff"),
            (NAMED, "foreign", 4, "wrong_project"),
            (PROPOSAL, PROJECT, 4, "unavailable_at_cutoff"),
            (NAMED._replace(item="unknown"), PROJECT, 4, "not_found"),
            (["A", None], PROJECT, 4, "invalid_design"),
        ):
            with self.subTest(code=code, members=members):
                with self.assertRaisesRegex(WriteError, code):
                    report(self.d, project, tick, "preview", members=members)
                with self.assertRaisesRegex(WriteError, code):
                    self.d.answer(REQUEST, tick, "preview", project, members=members)
        with self.assertRaisesRegex(WriteError, "invalid_design"):
            report(self.d, PROJECT, 4, "base", members=NAMED)

    @unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
    def test_native_registration_is_stable_on_reopen(self):
        import psycopg
        from attedra_ref.native import NativeSession
        from attedra_ref.scratch import scratch_store

        with scratch_store(DSN, native=True) as dsn:
            with psycopg.connect(dsn) as conn:
                s = NativeSession(conn)
                with s.batch():
                    populate(s)
            with psycopg.connect(dsn) as conn:
                s = NativeSession(conn)
                args = dict(mode="preview", members=NAMED)
                self.assertEqual(report(self.d, PROJECT, 4, **args), s.chain_report(PROJECT, 4, **args))
                self.assertEqual(2, s.answer(REQUEST, 4, project=PROJECT, **args)["at"])
                self.assertFalse(any(s.audit().values()))
