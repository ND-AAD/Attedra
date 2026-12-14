"""A fresh session can resume current work without replaying unrelated projects."""
import os
import unittest
from unittest.mock import patch

import psycopg
from attedra_ref import native, maintenance
from attedra_ref.design import Quad
from attedra_ref.errors import WriteError
from attedra_ref.scratch import scratch_store

DSN = os.environ.get("ATTEDRA_DSN")
PLAN = Quad("door", "change", "sheet", "A")
FIRST = Quad("P", "minutes", "owner", None)


@unittest.skipUnless(DSN, "requires disposable PostgreSQL")
class CurrentWork(unittest.TestCase):
    def setUp(self):
        self.dsn = self.enterContext(scratch_store(DSN, native=True))
        self.conn = self.enterContext(psycopg.connect(self.dsn))
        self.s = native.NativeSession(self.conn)
        with self.s.batch():
            self.s.declare(Quad("A", "open", "owner", None), 0, "P", "A-set")
            self.s.state(PLAN, 1, {"seal": True})
            self.s.direct(FIRST, 2, "A")
            self.s.declare(Quad("C", "open", "other", None), 0, "Q", "C-set")
            self.s.state(Quad("wall", "base", "writer", None), 1, {"color": "blue"})
            self.s.state(Quad("wall", "study", "writer", "C"), 2, {"color": "red"})

    def check_latest(self, at):
        with psycopg.connect(self.dsn) as conn:
            cold = native.NativeSession(conn)
            reference = native.NativeSession(conn, incremental=False).snapshot()
            with patch.object(native, "_rows", side_effect=AssertionError("full replay")):
                for mode, project, option in [
                    ("base", "P", None), ("directed", "P", None),
                    ("governing", "P", None), ("option", "P", "A"),
                    ("option", "Q", "C"),
                ]:
                    want = reference.work(at, mode, project, option)
                    result = cold.work(at, mode, project, option)
                    self.assertEqual(want, result)
                    result.clear()
                    self.assertEqual(want, cold.work(at, mode, project, option))
        self.assertFalse(any(self.s.audit().values()))

    def test_scoped_reopen_does_not_visit_unrelated_admissions(self):
        self.check_latest(2)
        self.check_latest(5)
        expected = self.s.outstanding(2, "P")
        self.assertEqual(expected, self.s.work(2, "directed", "P")["duties"])
        with self.s.batch():
            self.s.state(PLAN._replace(option=None, context="issue"), 3, {"seal": True})
            self.assertEqual({}, self.s.work(3, "directed", "P")["duties"])
        self.check_latest(3)
        self.assertEqual(expected, self.s.work(2, "directed", "P")["duties"])
        with self.assertRaisesRegex(WriteError, "wrong_project"):
            self.s.work(3, "option", "P", "C")
        with self.assertRaisesRegex(WriteError, "untracked_selection"):
            self.s.work(3, "preview", "P")

    def test_replayed_after_backfill_rollback_and_rebuild(self):
        with self.assertRaisesRegex(ValueError, "abort"):
            with self.conn.transaction():
                self.s.cancel(Quad("P", "undo", "chair", None), 3, FIRST)
                self.assertFalse(self.s.work(3, "directed", "P")["duties"])
                raise ValueError("abort")
        self.assertTrue(self.s.work(3, "directed", "P")["duties"])
        self.s.state(Quad("door", "earlier", "spec", None), 0, {"seal": False})
        self.check_latest(3)
        self.s.rebuild_indexes()
        self.check_latest(4)

    def test_untrusted_or_incomplete_cache_falls_back(self):
        expected = self.s.snapshot().work(2, "directed", "P")
        for edit in (
            "UPDATE items SET period_cache=NULL WHERE id='P'",
            "UPDATE items SET period_cache=period_cache-'digest' WHERE id='P'",
            "UPDATE assertions SET dep_keys=NULL WHERE admission=1",
        ):
            with self.conn.transaction(force_rollback=True):
                self.conn.execute(edit)
                with patch.object(native, "_rows", wraps=native._rows) as rows:
                    self.assertEqual(expected, self.s.work(2, "directed", "P"))
                    rows.assert_called()
        with patch.object(maintenance, "VERSION", 6):
            with patch.object(native, "_rows", wraps=native._rows) as rows:
                self.assertEqual(expected, self.s.work(2, "directed", "P"))
                rows.assert_called()
