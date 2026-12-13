"""Native regressions at session, admission and archive boundaries."""

import os
import unittest

import psycopg
from attedra_ref.adapter import quad
from attedra_ref.design import Quad, Selector
from attedra_ref.errors import WriteError
from attedra_ref.native import NativeSession, item
from attedra_ref.native_archive import export_archive, restore_archive
from attedra_ref.native_codec import digest
from attedra_ref.scratch import scratch_store

DSN = os.environ.get("ATTEDRA_DSN")
BASE = Quad("door", "issue", "plan", None)
DECISION = Quad("P", "decision", "owner", None)


@unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
class NativeBoundaries(unittest.TestCase):
    def setUp(self):
        self.dsn = self.enterContext(scratch_store(DSN, native=True))
        self.session = NativeSession(self.enterContext(psycopg.connect(self.dsn)))

    def fresh(self):
        dsn = self.enterContext(scratch_store(DSN, native=True))
        return self.enterContext(psycopg.connect(dsn))

    def test_cancelled_and_parallel_plans_cannot_remove_a_new_admission(self):
        s = self.session
        s.state(BASE, 1, {"finish": "oak"})
        cancelled = s.plan_removal(BASE)
        s.cancel_removal(cancelled)
        with self.assertRaisesRegex(WriteError, "plan_unknown"):
            s.confirm_removal(cancelled)
        pending = s.plan_removal(BASE)
        with psycopg.connect(self.dsn) as conn:
            other = NativeSession(conn)
            with self.assertRaisesRegex(WriteError, "plan_unknown"):
                other.confirm_removal(pending)
            other.confirm_removal(other.plan_removal(BASE))
            other.state(BASE, 1, {"finish": "oak"})
        with self.assertRaisesRegex(WriteError, "plan_stale"):
            s.confirm_removal(pending)
        with self.assertRaisesRegex(WriteError, "plan_unknown"):
            s.confirm_removal(pending)
        self.assertEqual({"finish": "oak"}, s.record(BASE)["values"])

    def test_generated_selector_round_trips_through_support_and_release(self):
        s = self.session
        s.declare(Quad("A", "study", "owner", None), 0, "P", "set")
        s.state(BASE._replace(option="A"), 1, {"finish": "oak"})
        s.direct(DECISION, 2, "A")
        (requirement,) = s.record(DECISION)["values"]["@requires"]
        target = requirement["expectation"]
        unit = Selector(quad(target), target["property"])
        support = DECISION._replace(context="support")
        s.support(support, 3, "P", expectation=unit)
        saved, checksum = export_archive(s.conn)
        fresh = self.fresh()
        restore_archive(fresh, saved, trusted_sha256=checksum)
        other = NativeSession(fresh)
        self.assertEqual({unit: {DECISION, support}}, other.outstanding(3, "P"))
        self.assertEqual(unit, other.adoption(DECISION, 3)["duties"][0][0].expectation)
        self.assertEqual(unit, other.exact(support).data.needs[0].expectation)
        self.assertEqual(
            other.outstanding(3, "P"), other.snapshot().outstanding(3, "P")
        )
        other.release(DECISION._replace(context="release"), 4, expectation=unit)
        self.assertEqual("released", other.adoption(DECISION, 4)["standing"])
        self.assertFalse(any(other.audit().values()))

    def test_missing_replacement_item_aborts_authenticated_restore(self):
        s = self.session
        s.state(BASE, 1, {"detail": item("detail-A")})
        s.correct(DECISION, 2, BASE, values={"detail": item("detail-B")})
        saved, _ = export_archive(s.conn)
        items = saved["tables"]["items"]
        items[:] = [r for r in items if r[0] != "detail-B"]
        fresh = self.fresh()
        with self.assertRaisesRegex(WriteError, "admission_unverified"):
            restore_archive(fresh, saved, trusted_sha256=digest(saved))
        self.assertFalse(fresh.execute("SELECT 1 FROM items").fetchall())

    def test_reconnect_requires_a_previous_disconnect_on_the_selected_line(self):
        s = self.session
        edge = {"@ref": "connection", "from": "P", "to": "door"}
        payload = {"@action": "reconnect", "@targets": [edge]}
        record = dict(DECISION._asdict(), values=payload)
        s.connection(Quad("pair", "start", "plan", None), 1, "P", "door")
        s.connection(Quad("pair", "stop", "plan", None), 3, "P", "door", False)
        with self.assertRaises(WriteError):
            s.insert(record, at=2)
        s.insert(record, at=4)
        self.assertEqual(DECISION, s.insert(record, at=4))
        self.assertFalse(any(s.audit().values()))
