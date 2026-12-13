"""Host-only proposal issuance, with a separate application ledger schema."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from attedra_ref.agent import CoordinationAgent
from attedra_ref.agent_issuance import ProposalHost
from attedra_ref.design import Quad
from attedra_ref.errors import WriteError

ROOT = Path(__file__).resolve().parents[1]
# Local checkout paths must precede imports of the example and reference packages.
sys.path.insert(0, str(ROOT))
from examples.coordination import LABELS, populate  # noqa: E402

DSN = os.environ.get("ATTEDRA_DSN")


@unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
class AgentHost(unittest.TestCase):
    def setUp(self):
        import psycopg
        from attedra_ref.native import NativeSession
        from attedra_ref.scratch import scratch_store
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.dsn = stack.enter_context(scratch_store(DSN, native=True))
        app_dsn = stack.enter_context(scratch_store(DSN, native=True))
        with psycopg.connect(app_dsn) as hostdb:
            self.schema = hostdb.execute("SELECT current_schema()").fetchone()[0]
        self.s = NativeSession(stack.enter_context(psycopg.connect(self.dsn)))
        with self.s.batch():
            populate(self.s, "issued")
        self.agent = CoordinationAgent(self.s.snapshot(), at=3, labels=LABELS)
        sim = self.agent.ask("Change Detail A")["data"]["simulation"]
        self.handle, self.sha = sim["review"]["handle"], sim["review"]["digest"]
        self.args = self.agent, "review-7", self.handle, self.sha
        self.allow = True
        self.host = self.make_host(self.s)
        self.host.install()

    def make_host(self, session):
        def authorize(name, op, project):
            return name == "coordinator" and self.allow and project in ("P", None)
        return ProposalHost(session, "coordinator", authorize, schema=self.schema)

    def test_AG16_racing_commands_receipt_and_authority(self):
        import psycopg
        from attedra_ref.native import NativeSession
        with self.assertRaisesRegex(WriteError, "unavailable"):
            self.host.issue(*self.args)
        self.assertEqual("approved", self.host.decide(*self.args, approve=True))
        self.allow = False
        with self.assertRaisesRegex(WriteError, "unavailable"):
            self.host.issue(*self.args)
        self.allow = True
        def race(_):
            with psycopg.connect(self.dsn) as db:
                return self.make_host(NativeSession(db)).issue(*self.args)
        with ThreadPoolExecutor(2) as workers:
            receipts = list(workers.map(race, range(2)))
        self.assertEqual(receipts[0], receipts[1])
        self.assertEqual(receipts[0], self.host.receipt("P", "review-7", self.sha))
        self.assertEqual(receipts[0], self.host.issue(*self.args))
        with self.assertRaisesRegex(WriteError, "stale_basis"):
            self.host.issue(self.agent, "review-7", self.handle, "0" * 64)
        state = self.s.snapshot()
        self.assertEqual(1, sum(e.ref.option == "coordination-study" for e in state._through(3)))
        self.assertFalse(state.outstanding(3, "P"))
        self.assertEqual(2, len(self.s.chain_report("P", 3)["findings"]))
        self.assertEqual([], self.s.audit()["differences"])

    def test_AG17_flush_failure_and_maintenance_roll_back_approval_consumption(self):
        from attedra_ref import native
        self.host.decide(*self.args, approve=True)
        before = self.s.snapshot()._events
        for name in ("_maintain", "_flush"):
            original = getattr(native, name)
            def stop(*args):
                original(*args)
                raise RuntimeError("simulated failure")
            with patch.object(native, name, stop):
                with self.assertRaisesRegex(RuntimeError, "simulated failure"):
                    self.host.issue(*self.args)
            self.assertIsNone(self.host.receipt("P", "review-7", self.sha))
            self.assertEqual(before, self.s.snapshot()._events)
        self.assertTrue(self.host.issue(*self.args))
        self.assertEqual([], self.s.audit()["differences"])

    def test_AG09_another_issue_blocks_stale_approval(self):
        self.host.decide(*self.args, approve=True)
        self.s.state(Quad("detail-A", "reissue", "A-501", None), 4, {"acoustic_seal": False})
        with self.assertRaisesRegex(WriteError, "stale_basis"):
            self.host.issue(*self.args)
        self.assertIsNone(self.host.receipt("P", "review-7", self.sha))

    def test_rejection_is_terminal(self):
        self.host.decide(*self.args, approve=True)
        self.host.decide(*self.args, approve=False)
        with self.assertRaisesRegex(WriteError, "unavailable"):
            self.host.issue(*self.args)
        with self.assertRaisesRegex(WriteError, "unavailable"):
            self.host.decide(*self.args, approve=True)

    def test_matching_bytes_do_not_transfer_approval_to_another_task_or_store(self):
        import psycopg
        from attedra_ref.native import NativeSession
        from attedra_ref.scratch import scratch_store

        self.host.decide(*self.args, approve=True)
        self.host.install()  # repeatable ledger migration
        other = CoordinationAgent(self.s.snapshot(), at=3, labels=LABELS)
        review = other.ask("Change Detail A")["data"]["simulation"]["review"]
        self.assertEqual(self.sha, review["digest"])
        with self.assertRaisesRegex(WriteError, "expired_snapshot"):
            self.host.issue(other, "review-7", review["handle"], self.sha)
        with scratch_store(DSN, native=True) as dsn, psycopg.connect(dsn) as conn:
            duplicate = NativeSession(conn)
            with duplicate.batch():
                populate(duplicate, "issued")
            with self.assertRaisesRegex(WriteError, "expired_snapshot"):
                self.make_host(duplicate).issue(*self.args)
        self.assertIsNone(self.host.receipt("P", "review-7", self.sha))
        receipt = self.host.issue(*self.args)
        self.assertEqual(receipt, self.host.issue(other, "review-7", review["handle"], self.sha))

    def test_legacy_unbound_approval_requires_a_new_request(self):
        self.host.decide(*self.args, approve=True)
        with self.s.conn.transaction():
            self.host._execute("ALTER TABLE {table} DROP COLUMN approval_scope")
        self.host.install()
        with self.assertRaisesRegex(WriteError, "expired_snapshot"):
            self.host.issue(*self.args)
        self.assertIsNone(self.host.receipt("P", "review-7", self.sha))
        fresh = self.agent, "review-8", self.handle, self.sha
        self.host.decide(*fresh, approve=True)
        self.assertTrue(self.host.issue(*fresh))

    def test_revocation_during_write_aborts_and_receipt_survives_expiry(self):
        from attedra_ref import native
        self.host.decide(*self.args, approve=True)
        flush = native._flush

        def revoke(*args):
            flush(*args)
            self.allow = False

        with patch.object(native, "_flush", revoke), self.assertRaisesRegex(WriteError, "unavailable"):
            self.host.issue(*self.args)
        self.allow = True
        self.assertIsNone(self.host.receipt("P", "review-7", self.sha))
        committed = self.host.issue(*self.args)
        with patch.object(self.agent, "_clock", return_value=self.agent._expiry):
            self.assertEqual(committed, self.host.issue(*self.args))
