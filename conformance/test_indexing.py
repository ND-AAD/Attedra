"""Cold PostgreSQL indexes, rollback and checkpoint reuse."""

from contextlib import ExitStack
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import psycopg
from attedra_ref import maintenance
from attedra_ref.native import NativeSession
from attedra_ref.native_archive import export_archive
from attedra_ref.scratch import scratch_store
from test_maintenance_invariants import initial, item, q

DSN = os.environ.get("ATTEDRA_DSN")


@unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
class IndexTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.dsn = stack.enter_context(scratch_store(DSN, native=True))
        self.db = stack.enter_context(psycopg.connect(self.dsn))
        self.s = NativeSession(self.db)

    def seed(self):
        with self.s.batch():
            for op, args, kwargs in initial():
                getattr(self.s, op)(*args, **kwargs)
            for i in range(128):
                self.s.state(q(f"extra-{i}", "scan", 2), 2, {"seal": True})

    def test_cold_recovery_and_new_incoming_edge(self):
        self.seed()
        with psycopg.connect(self.dsn) as fresh:
            s = NativeSession(fresh)
            ref = q("type", "catalog", 3)
            s.state(ref, 3, {"detail": item("extra-3")})
            stats = s.last_maintenance
            self.assertGreaterEqual(stats["isolated_skipped"], 127)
            self.assertLess(stats["loaded_admissions"], 12)
            self.assertEqual(stats["evaluated_ticks"], 2)
            self.assertEqual(stats["index_rows_written"], 2)
            self.assertEqual(
                [e["ref"] for e in s.dependencies(item="extra-3")],
                [q("extra-3", "scan", 2), ref],
            )
            self.assertEqual(len(s.dependencies(item="extra-3", at=2)), 1)
            self.assertIn(
                q("mapping-1", "notes", 1),
                [e["ref"] for e in s.dependencies(property="seal")],
            )
            self.assertIn(
                q("type", "catalog", 1), [e["ref"] for e in s.dependencies(item="A")]
            )
            s.state(q("extra-12", "scan", 4), 4, {"seal": False})
            self.assertEqual(s.last_maintenance["evaluated_ticks"], 1)
            s.state(q("extra-new", "scan", 5), 5, {"note": "OK"})
            self.assertEqual(s.last_maintenance["evaluated_ticks"], 0)
            self.assertFalse(any(s.audit().values()))

    def test_dependency_on_exact_quad(self):
        self.seed()
        key = q("extra-17", "scan", 2)
        ref = q("extra-17", "scan", 3)
        self.s.state(ref, 3, {"seal": False}, after=key)
        self.assertEqual([r["ref"] for r in self.s.dependencies(reference=key)], [ref])
        self.assertEqual(self.s.last_maintenance["isolated_skipped"], 0)
        self.assertFalse(any(self.s.audit().values()))

    def test_bad_digest_falls_back_and_partial_index_rebuilds(self):
        self.seed()
        with self.db.transaction():
            self.db.execute(
                "UPDATE items SET period_cache=period_cache-'digest' WHERE id='P'"
            )
        self.assertTrue(self.s.audit()["differences"])
        self.s.state(q("door", "spec", 3), 3, {"seal": False})
        self.assertEqual(self.s.last_maintenance["isolated_skipped"], 0)
        self.assertEqual(
            self.s.last_maintenance["projects"]["P"]["chains"]["strategy"], "full"
        )
        self.assertFalse(any(self.s.audit().values()))
        with self.db.transaction():
            self.db.execute(
                "UPDATE assertions SET dep_keys=NULL WHERE item_id='extra-10'"
            )
        self.assertTrue(self.s.audit()["differences"])
        self.s.state(q("door", "spec", 4), 4, {"seal": True})
        self.assertEqual(self.s.last_maintenance["isolated_skipped"], 0)
        self.assertFalse(any(self.s.audit().values()))

    def test_reindex_preserves_archive(self):
        self.seed()
        before = export_archive(self.db)
        with self.db.transaction():
            self.db.execute("UPDATE assertions SET dep_keys=NULL, isolated=false")
            self.db.execute("UPDATE items SET period_cache=NULL")
            migration = (
                Path(__file__).resolve().parents[1] / "reference" / "maintenance.sql"
            )
            self.db.execute(migration.read_text())
            self.s.rebuild_indexes()
        self.assertEqual(before, export_archive(self.db))
        self.assertTrue(self.s.dependencies(item="extra-10"))

    def test_failure_at_end_of_flush_is_atomic(self):
        self.seed()
        before = export_archive(self.db)
        persist = maintenance.persist

        def fail(conn, a):
            persist(conn, a)
            raise RuntimeError("after persist")

        with (
            patch.object(maintenance, "persist", fail),
            self.assertRaisesRegex(RuntimeError, "after persist"),
        ):
            self.s.state(q("type", "catalog", 3), 3, {"detail": item("extra-8")})
        with psycopg.connect(self.dsn) as fresh:
            self.assertEqual(before, export_archive(fresh))
            self.assertEqual(len(NativeSession(fresh).dependencies(item="extra-8")), 1)

    def test_exact_convergence_then_bounded_retention(self):
        with self.s.batch():
            self.s.connection(q("door", "scope", 1), 1, "P", "door", True)
            for t in (1, 4, 8):
                self.s.state(q("door", "spec", t), t, {"seal": True})
        self.s.state(q("door", "spec", 2), 2, {"seal": False})
        stats = self.s.last_maintenance["projects"]["P"]["direct"]
        self.assertEqual(
            (stats["seed"], stats["converged"], stats["evaluated"]), (1, 4, 2)
        )
        with self.s.batch():
            for t in range(9, 32):
                self.s.state(q("door", "spec", t), t, {"seal": bool(t % 2)})
        self.assertEqual(self.s.last_maintenance["checkpoint_count"], maintenance.LIMIT)
        self.assertFalse(any(self.s.audit().values()))

    def test_review_introducing_first_project(self):
        with self.s.batch():
            self.s.state(q("door", "a", 1), 1, {"finish": "oak"})
            self.s.state(q("door", "b", 1), 1, {"finish": "steel"})
        self.s.review(q("r", "chair", 2), 2, "P", ("door", "finish", "a", "b"))
        self.assertEqual(len(self.s.recorded_history("P")["direct"]), 1)
        self.assertEqual(
            self.s.dependencies(reference=q("door", "a", 1))[0]["ref"],
            q("r", "chair", 2),
        )
        self.assertFalse(any(self.s.audit().values()))

    def test_lookup_includes_retimed_links(self):
        self.seed()
        link = q("type", "catalog", 9)
        fix = q("repair", "chair", 11)
        self.s.state(link, 9, {"detail": item("X")})
        self.s.correct(fix, 11, link, effective=3, values={"detail": item("Y")})
        for name, ref in [("X", link), ("Y", fix)]:
            self.assertFalse(self.s.dependencies(item=name, at=2))
            (row,) = self.s.dependencies(item=name, at=5)
            self.assertEqual((row["ref"], row["earliest"]), (ref, 3))
        self.assertFalse(any(self.s.audit().values()))

    def test_prior_version_cache_cannot_seed_new_periods(self):
        # The previous version's digest alone cannot guarantee current review semantics.
        with patch.object(maintenance, "VERSION", 6):
            self.seed()
            self.assertFalse(any(self.s.audit().values()))
        with psycopg.connect(self.dsn) as conn:
            fresh = NativeSession(conn)
            self.assertIn(("P", "checkpoint"), fresh.audit()["differences"])
            fresh.state(q("door", "spec", 3), 3, {"seal": False})
            info = fresh.last_maintenance
            self.assertEqual(0, info["isolated_skipped"])
            for kind in maintenance.KINDS:
                self.assertEqual("full", info["projects"]["P"][kind]["strategy"])
            self.assertFalse(any(fresh.audit().values()))

    def test_swapped_valid_caches_are_refused(self):
        self.seed()
        self.s.connection(q("elsewhere", "scope", 3), 3, "Q", "elsewhere", True)
        with self.db.transaction():
            self.db.execute("""UPDATE items i SET period_cache=j.period_cache
                       FROM items j WHERE (i.id,j.id) IN (('P','Q'),('Q','P'))""")
        self.assertIn(("P", "checkpoint"), self.s.audit()["differences"])
        self.s.state(q("unrelated", "scan", 4), 4, {"seal": True})
        self.assertEqual(self.s.last_maintenance["isolated_skipped"], 0)
        self.assertFalse(any(self.s.audit().values()))
