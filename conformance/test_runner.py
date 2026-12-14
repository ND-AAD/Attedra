"""Exercise isolation and matching independently of semantic fixture results."""
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import run
import psycopg
from attedra_ref.api import Session
from attedra_ref.errors import WriteError
from attedra_ref.scratch import scratch_store
from attedra_ref.values import compact_ref, parse_compact, parse_record


class HarnessTests(unittest.TestCase):
    def test_compact_selector_preserves_separator_text_in_property(self):
        target = {"@ref": "assertion", "item": "door", "context": "issued", "source": "sheet"}
        for extra in ({}, {"support": target}):
            ref = {**target, **extra, "property": "rating#1|A^support:detail->door"}
            text = compact_ref(ref)
            self.assertEqual(ref, parse_compact(text))
            self.assertIsNone(parse_record(text))

    @unittest.skipUnless(os.environ.get("ATTEDRA_DSN"), "requires a PostgreSQL test database")
    def test_fixed_snapshot_rejection_preserves_caller_transaction(self):
        with scratch_store(os.environ["ATTEDRA_DSN"]) as dsn, psycopg.connect(dsn) as conn:
            session = Session(conn)
            for level in ("REPEATABLE READ", "SERIALIZABLE"):
                for opened in (False, True):
                    with self.subTest(level=level, opened=opened), conn.transaction():
                        conn.execute("SET TRANSACTION ISOLATION LEVEL " + level)
                        if opened:
                            conn.execute("SELECT * FROM items").fetchall()
                        with self.assertRaises(WriteError) as rejected:
                            session.create_item("pending", "door")
                        self.assertEqual("isolation_not_supported", rejected.exception.code)
                        self.assertEqual(0, conn.execute("SELECT count(*) FROM items").fetchone()[0])
            session.create_item("accepted", "door")
            self.assertEqual("planned", session.plan_removal("accepted")["status"])

    def test_results_do_not_change_the_release_digest(self):
        with TemporaryDirectory() as directory, patch.object(run, "PACKAGE", Path(directory)):
            root = Path(directory)
            (root / "conformance").mkdir()
            (root / "scripts").mkdir()
            (root / "README.md").write_text("source")
            digest = run.package_hash()
            for name in ("results.json", "results.subset.json", "cases.results.subset.json"):
                (root / "conformance" / name).write_text("evidence")
            (root / "scripts" / "locality_results.json").write_text("benchmark")
            (root / "CONFORMANCE.md").write_text("report")
            self.assertEqual(digest, run.package_hash())
            (root / "conformance" / "run.py").write_text("new source")
            self.assertNotEqual(digest, run.package_hash())

    def test_fixture_with_results_suffix_counts_towards_digest(self):
        with TemporaryDirectory() as directory, patch.object(run, "PACKAGE", Path(directory)):
            fixtures = Path(directory) / "conformance" / "fixtures"
            fixtures.mkdir(parents=True)
            digest = run.package_hash()
            (fixtures / "T01_50_expected_results.json").write_text("{}")
            self.assertNotEqual(digest, run.package_hash())

    def test_result_replacement_preserves_previous_run_on_failure(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "results.json"
            path.write_text("previous")
            with patch.object(run.os, "replace", side_effect=OSError), self.assertRaises(OSError):
                run._write_results(path, {"total": 0})
            self.assertEqual("previous", path.read_text())
            run._write_results(path, {"total": 1})
            self.assertEqual({"total": 1}, json.loads(path.read_text()))
            self.assertEqual([path], list(path.parent.iterdir()))

    def test_recovery_distinguishes_boolean_and_numeric_evidence(self):
        self.assertNotEqual(run._typed_result({"v": [True]}), run._typed_result({"v": [1]}))

    def test_overlapping_patterns(self):
        for order in ([1, 2], [2, 1]):
            run.match(["~unordered", "~any", 1], order)
        with self.assertRaises(run.Mismatch):
            run.match(["~unordered", 1, 1], [1, 2])
        with self.assertRaises(run.Mismatch):
            run.match(["~unordered", 1], [True])

    @unittest.skipUnless(os.environ.get("ATTEDRA_DSN"), "requires a PostgreSQL test database")
    def test_scratch_isolation_and_nested_operations(self):
        with scratch_store(os.environ["ATTEDRA_DSN"]) as outer, psycopg.connect(outer) as conn:
            session = Session(conn)
            session.create_item("keep", "door")
            plan = session.plan_removal("keep")["plan"]
            with conn.transaction():
                conn.execute("INSERT INTO items (id,kind) VALUES ('pending','door')")
                session.create_item("new", "door")
                with self.assertRaises(WriteError):
                    session.create_item("new", "other")
                self.assertEqual([], session.read("transition_check", {"frame": {}})["differences"])
                with self.assertRaisesRegex(WriteError, "idle connection"):
                    session.confirm_removal(plan)
                self.assertEqual(3, conn.execute("SELECT count(*) FROM items").fetchone()[0])
            with scratch_store(outer) as inner, psycopg.connect(inner) as other:
                self.assertEqual(0, other.execute("SELECT count(*) FROM items").fetchone()[0])
            self.assertEqual(3, conn.execute("SELECT count(*) FROM items").fetchone()[0])
            conn.rollback()
            self.assertEqual("removed", session.confirm_removal(plan)["status"])


    @unittest.skipUnless(os.environ.get("ATTEDRA_DSN"), "requires a PostgreSQL test database")
    def test_quad_storage_preserves_base_uniqueness(self):
        with scratch_store(os.environ["ATTEDRA_DSN"], native=True) as dsn, psycopg.connect(dsn) as conn:
            for name in ("door", "issue", "sheet", "X", "Y"):
                conn.execute("INSERT INTO items (id,kind,origin_format) VALUES (%s, 'item', '0.2.0')", (name,))

            def insert(option, version="0.2.0", value="{}"):
                with conn.transaction():
                    conn.execute('INSERT INTO assertions (item_id,context_id,source_id,option_id,'
                                 'origin_format,"values") VALUES (%s,%s,%s,%s,%s,%s::jsonb)',
                                 ("door", "issue", "sheet", option, version, value))

            insert(None, "0.1.0")
            insert("X", value="null")
            with self.assertRaises(psycopg.errors.UniqueViolation):
                insert(None)
            with self.assertRaises(psycopg.errors.UniqueViolation):
                insert("X")
            with self.assertRaises(psycopg.errors.CheckViolation):
                insert("Y", "0.1.0")
            with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                insert("missing")
            with self.assertRaises(psycopg.errors.NotNullViolation):
                insert("Y", value=None)
            insert("Y")
            self.assertEqual(3, conn.execute("SELECT count(*) FROM assertions").fetchone()[0])


@unittest.skipUnless(os.environ.get("ATTEDRA_DSN"), "requires a PostgreSQL test database")
class BaseIntegrityTests(unittest.TestCase):
    target = "door|issued|sheet"
    ref = {"@ref": "assertion", "item": "door", "context": "issued", "source": "sheet"}

    def setUp(self):
        self.dsn = self.enterContext(scratch_store(os.environ["ATTEDRA_DSN"]))
        self.conn = self.enterContext(psycopg.connect(self.dsn))
        self.session = Session(self.conn)
        for name in ("door", "sheet", "schedule", "note"):
            self.session.create_item(name, "item")
        self.session.create_item("issued", "event", definition={
            "@context": {"role": "event", "at": "2026-01-01Z"}})
        self.session.assert_("door", "issued", "sheet", '{"finish":"oak","width":910}')

    def test_definition_is_an_exact_dependent_even_after_planning(self):
        s = self.session
        plan = s.plan_removal(self.target)["plan"]
        s.create_item("index", "item", definition={"pages": [[{**self.ref, "property": "finish"}]]})
        s.create_item("text", "item", definition={"page": self.target})
        self.assertEqual(["index"], s.read("exact", {"ref": self.target})["dependents"])
        self.assertEqual({"status": "refused", "dependents": ["index"]}, s.plan_removal(self.target))
        with self.assertRaises(WriteError) as stale:
            s.confirm_removal(plan)
        self.assertEqual("plan_stale", stale.exception.code)
        self.assertEqual("found", s.read("exact", {"ref": self.target})["status"])

    def test_tuple_cannot_bypass_definition_validation_and_zero_is_scale_independent(self):
        with self.assertRaises(WriteError) as invalid:
            self.session.create_item("catalog", "item", definition={"page": (self.ref,)})
        self.assertEqual("10.2.4", invalid.exception.code)
        self.session.assert_("note", "issued", "sheet", '{"zero":0e-20000}')
        result = self.session.read("exact", {"ref": "note|issued|sheet"})
        self.assertEqual({"zero": 0}, result["values"])

    def test_stale_plan_cannot_be_revived(self):
        s = self.session
        plan = s.plan_removal("note")["plan"]
        s.create_item("index", "item", definition={"page": {"@ref": "item", "id": "note"}})
        with self.assertRaises(WriteError) as stale:
            s.confirm_removal(plan)
        self.assertEqual("plan_stale", stale.exception.code)
        s.confirm_removal(s.plan_removal("index")["plan"])
        with self.assertRaises(WriteError) as ended:
            s.confirm_removal(plan)
        self.assertEqual("plan_unknown", ended.exception.code)
        self.assertEqual("planned", s.plan_removal("note")["status"])

    def test_selectors_never_authorize_whole_record_removal(self):
        for text in (self.target + "#finish", self.target + "^support:" + self.target,
                     "door|issued", "door|issued|sheet|B", "", None):
            with self.subTest(target=text):
                self.assertEqual("refused", self.session.plan_removal(text)["status"])
        self.assertEqual("planned", self.session.plan_removal(self.target)["status"])

    def test_base_ids_cannot_be_mistaken_for_compact_syntax(self):
        s = self.session
        for token in ("#", "|", "^support:", "->"):
            name = "sheet" + token + "CD"
            with self.subTest(token=token):
                with self.assertRaises(WriteError) as invalid:
                    s.create_item(name, "document")
                self.assertEqual("10.2.4", invalid.exception.code)
                with self.assertRaises(WriteError) as invalid:
                    s.assert_("door", "issued", name, '{"finish":"pine"}')
                self.assertEqual("10.2.4", invalid.exception.code)
        s.create_item("sheet%23CD", "document#kind")
        receipt = s.assert_("door", "issued", "sheet%23CD", '{"finish":"pine"}')
        reopened = Session(self.enterContext(psycopg.connect(self.dsn)))
        self.assertEqual("pine", reopened.read("exact", {"ref": receipt["ref"]})["values"]["finish"])
        self.assertEqual("oak", reopened.read("exact", {"ref": self.target})["values"]["finish"])

    def test_legacy_ambiguous_receipts_never_return_a_shorter_record(self):
        s = self.session
        with self.conn.transaction():
            for name in ("sheet#CD", self.target):
                self.conn.execute("INSERT INTO items (id, kind) VALUES (%s, 'document')", (name,))
            self.conn.execute("""INSERT INTO assertions (item_id, context_id, source_id, "values")
                                 VALUES ('door', 'issued', 'sheet#CD', '{"finish":"pine"}')""")
        for text in (self.target + "#CD", self.target + "^support:" + self.target,
                     self.target + "|B", self.target):
            with self.subTest(ref=text):
                self.assertEqual("not_found", s.read("exact", {"ref": text})["status"])
                self.assertEqual("refused", s.plan_removal(text)["status"])
        self.assertEqual("found", s.read("item", {"id": self.target})["status"])
        with self.assertRaises(WriteError) as replay:
            s.assert_("door", "issued", "sheet", '{"finish":"oak","width":910}')
        self.assertEqual("10.2.4", replay.exception.code)

    def test_after_orders_tied_statements_transitively_without_reversing_dates(self):
        s = self.session
        for name, day in (("middle", 1), ("last", 1), ("early", 2), ("later", 3)):
            s.create_item(name, "event", definition={
                "@context": {"role": "event", "at": f"2026-01-0{day}Z"}})

        def put(context, after, **values):
            s.assert_("door", context, "sheet", json.dumps(
                {**values, "@after": {**self.ref, "context": after}}))

        def position():
            return s.read("source_position", {"subject": "door", "source": "sheet",
                                              "frame": {"cutoff": "2026-01-04Z"}})

        put("middle", "issued", width=920)
        put("last", "middle", finish="pine")
        self.assertEqual("pine", position()["properties"]["finish"]["value"])
        s.assert_("door", "later", "sheet", '{"finish":"ash"}')
        put("early", "later", finish="paint")
        result = position()
        self.assertEqual("ash", result["properties"]["finish"]["value"])
        self.assertIn({"discrepancy": "after_disagrees_with_time", "record": "door|early|sheet",
                       "after": "door|later|sheet"}, result["discrepancies"])

    def test_opaque_adapter_evidence_protects_records(self):
        from attedra_ref.adapter import OPAQUE, from_native, to_legacy
        from attedra_ref.values import to_json_text

        record = from_native({"item": "note", "context": "issued", "source": "sheet",
                              "option": None, "values": {"@action": "declare_option",
                              "@basis": [{**self.ref, "option": None}]}})
        payload = to_legacy(record)["record"]["values"]
        self.assertIn(OPAQUE, payload)
        self.session.assert_("note", "issued", "sheet", to_json_text(payload))
        for target in ("note|issued|sheet", "schedule", self.target):
            with self.subTest(target=target):
                result = self.session.plan_removal(target)
                self.assertEqual("refused", result["status"])
                self.assertEqual(OPAQUE, result["extension"])

    def test_base_session_rejects_native_references_even_on_replay(self):
        from attedra_ref.values import to_json_text

        s = self.session
        s.assert_("note", "issued", "sheet", to_json_text({"page": self.ref}))
        s.create_item("catalog", "item", definition={"page": self.ref})
        for option in (None, "B"):
            page = {**self.ref, "option": option}
            for op in (lambda: s.create_item("index", "item", definition={"page": page}),
                       lambda: s.create_item("catalog", "item", definition={"page": page}),
                       lambda: s.assert_("schedule", "issued", "sheet", to_json_text({"page": page})),
                       lambda: s.assert_("note", "issued", "sheet", to_json_text({"page": page}))):
                with self.subTest(option=option), self.assertRaises(WriteError) as rejected:
                    op()
                self.assertEqual("format_mismatch", rejected.exception.code)

    def test_malformed_coordinates_and_out_of_range_recorded_at_are_write_errors(self):
        s = self.session
        for op in (lambda: s.assert_(["door"], "issued", "sheet", "{}"),
                   lambda: s.connect("door", {}, "2026-01-01Z"),
                   lambda: s.assert_("note", "issued", "sheet", "{}", "0001-01-01+14:00")):
            with self.subTest(op=op), self.assertRaises(WriteError) as rejected:
                op()
            self.assertEqual("10.2.4", rejected.exception.code)
        self.assertEqual("not_found", s.read("exact", {"ref": "note|issued|sheet"})["status"])

    def test_simultaneous_writes_cannot_both_claim_a_schedule_ordinal(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event

        s = self.session
        definition = {"@context": {"role": "milestone", "stage": "A", "ordinal": 1,
                                   "schedule": {"@ref": "item", "id": "schedule"}}}
        ready = Event()

        def compete():
            with psycopg.connect(self.dsn) as conn:
                conn.execute("SET LOCAL lock_timeout = '5s'")
                ready.set()
                try:
                    return Session(conn).create_item("second", "milestone", definition=definition)
                except WriteError as exc:
                    return exc.code

        with ThreadPoolExecutor(max_workers=1) as workers:
            with self.conn.transaction():
                s.create_item("first", "milestone", definition=definition)
                future = workers.submit(compete)
                self.assertTrue(ready.wait(5))
                with self.assertRaises(TimeoutError):
                    future.result(timeout=0.1)
            self.assertEqual("10.2.3", future.result(timeout=6))


class TimePrecisionTests(unittest.TestCase):
    def test_deep_fractional_lateness_is_exact(self):
        from attedra_ref.instants import late_by, parse_instant

        deadline = parse_instant("2026-01-01T00:00:00.00000000000000000000Z")
        evidence = parse_instant("2026-01-01T00:00:00.00000000000000000001Z")
        self.assertEqual("PT0.00000000000000000001S", late_by(evidence, deadline))


if __name__ == "__main__":
    unittest.main()
