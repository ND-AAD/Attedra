"""Transactional checks. Every test uses its own disposable PostgreSQL schema."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from decimal import Decimal
import importlib
import os
from pathlib import Path
import sys
from threading import Barrier
import unittest
from unittest.mock import patch

import psycopg
from attedra_ref.design import Quad, Selector
from attedra_ref.errors import WriteError
from attedra_ref.native import NativeSession
from attedra_ref.scratch import scratch_store

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples"))
from coordination import DIRECTIVE, populate  # noqa: E402

DSN = os.environ.get("ATTEDRA_DSN")


@unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
class NativeTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.dsn = self.stack.enter_context(scratch_store(DSN, native=True))
        self.db = self.stack.enter_context(psycopg.connect(self.dsn))
        self.s = NativeSession(self.db)

    def test_coordination_reopen_and_addressed_audit(self):
        with self.s.batch():
            populate(self.s, "revised")
        with psycopg.connect(self.dsn) as fresh:
            other = NativeSession(fresh)
            self.assertEqual(
                [2, 1, 0], [len(other.outstanding(at, "P")) for at in (6, 7, 8)]
            )
            self.assertEqual(
                other.chain_history("P"), other.recorded_history("P")["chains"]
            )
            self.assertEqual(2, len(other.record(DIRECTIVE)["values"]["@targets"]))
            self.assertEqual(
                ["door-107"],
                [
                    x["item"]
                    for x in other.chain_report("P", 9, property="acoustic_seal")[
                        "findings"
                    ]
                ],
            )
            self.assertEqual({"differences": [], "unverified": []}, other.audit())
            self.assertEqual([], other.transition_check("P")["differences"])

    def test_O17_concurrent_retries_canonical_selection_and_atomic_collision(self):
        def race(fn):
            gate = Barrier(2)

            def worker(i):
                with psycopg.connect(self.dsn) as c:
                    gate.wait(timeout=20)
                    return fn(NativeSession(c), i)

            with ThreadPoolExecutor(2) as pool:
                return list(pool.map(worker, [0, 1]))

        a = Quad("A", "declare", "owner", None)
        self.assertEqual([a, a], race(lambda s, i: s.declare(a, 1, "P", "S")))
        self.s.declare(Quad("B", "declare", "owner", None), 1, "P", "T")
        ids = race(
            lambda s, i: s.register(
                Quad(f"selection-{i}", "register", "owner", None),
                2,
                "P",
                ("B", "A") if i else ("A", "B"),
            )
        )
        self.assertEqual(ids[0], ids[1])
        self.s.state(
            Quad("door", "study", "A-601", "A"), 3, {"width": Decimal("32.005")}
        )
        race(lambda s, i: s.direct(DIRECTIVE, 6, "A"))
        (target,) = self.s.record(DIRECTIVE)["values"]["@targets"]
        q = Quad(*(target[k] for k in Quad._fields))
        self.assertEqual({"width": Decimal("32.005")}, self.s.record(q)["values"])
        with self.assertRaises(WriteError):
            with self.s.batch():
                self.s.state(Quad("trial", "c", "S", None), 8, {"ok": True})
                self.s.state(q, 8, {"width": 33})
        with self.assertRaisesRegex(WriteError, "not_found"):
            self.s.record(Quad("trial", "c", "S", None))
        self.assertEqual(1, len(self.s.outstanding(6, "P")))

    def test_same_decision_suite_over_postgres(self):
        # Reuse the public in-memory acceptance cases verbatim. Each new session
        # receives its own schema, including tests comparing independent histories.
        for filename in sorted((ROOT / "conformance").glob("test_*.py")):
            if not filename.name.startswith(("test_design", "test_options")):
                continue
            module = importlib.import_module(filename.stem)

            def suite_cases(suite):
                for case in suite:
                    if isinstance(case, unittest.TestSuite):
                        yield from suite_cases(case)
                    else:
                        yield case

            for case in suite_cases(
                unittest.defaultTestLoader.loadTestsFromModule(module)
            ):
                with self.subTest(case=case.id()), ExitStack() as stores:

                    def new_session():
                        dsn = stores.enter_context(scratch_store(DSN, native=True))
                        return NativeSession(stores.enter_context(psycopg.connect(dsn)))

                    with patch.object(module, "Design", new_session):
                        result = unittest.TestResult()
                        case.run(result)
                    self.assertTrue(
                        result.wasSuccessful(), str(result.errors + result.failures)
                    )

    def scratch(self, native=True):
        dsn = self.stack.enter_context(scratch_store(DSN, native=native))
        return self.stack.enter_context(psycopg.connect(dsn))

    def test_O50_reordered_archive_preserves_original_admission(self):
        from copy import deepcopy
        from attedra_ref.native_archive import export_archive, restore_archive
        from attedra_ref.native_codec import digest

        def prepare(s):
            s.declare(Quad("A", "declare", "owner", None), 1, "P", "set")
            s.state(Quad("door", "proposal", "drawing", "A"), 2, {"seal": True})

        def backfill(s):
            s.state(Quad("door", "backfill", "drawing", "A"), 3, {"finish": "oak"})

        prepare(self.s)
        reviewed = self.s.difference("A", 4)
        self.s.direct(DIRECTIVE, 6, "A", requires=reviewed)
        backfill(self.s)
        self.assertTrue(self.s.drift(DIRECTIVE))
        archive, sha = export_archive(self.db)
        for _ in range(2):
            fresh = self.scratch()
            restore_archive(fresh, archive, trusted_sha256=sha)
            other = NativeSession(fresh)
            self.assertEqual(self.s.drift(DIRECTIVE), other.drift(DIRECTIVE))
            self.assertEqual(
                DIRECTIVE, other.direct(DIRECTIVE, 6, "A", requires=reviewed)
            )
            for records in archive["tables"].values():
                records.reverse()
        current = NativeSession(self.scratch())
        prepare(current)
        backfill(current)
        with self.assertRaisesRegex(WriteError, "incomplete_directive"):
            current.direct(DIRECTIVE, 6, "A", requires=reviewed)
        corrupt = deepcopy(archive)
        row = next(
            r for r in corrupt["tables"]["assertions"] if r[0:3] == list(DIRECTIVE[:3])
        )
        row[-1] = row[-1].replace("literal-typed-v1", "made-up")
        for checksum in (sha, digest(corrupt)):
            empty = self.scratch()
            with self.assertRaisesRegex(WriteError, "admission_unverified"):
                restore_archive(empty, corrupt, trusted_sha256=checksum)
            self.assertEqual(
                0, empty.execute("SELECT count(*) FROM items").fetchone()[0]
            )

    def test_O01_rehearse_legacy_copy_and_recovery(self):
        from attedra_ref.native_archive import copy_legacy, _snapshot

        triple = self.scratch(False)
        triple.execute("""INSERT INTO items(id,kind) VALUES ('door','subject'),('c','context'),('a','source');
            INSERT INTO connections VALUES ('door','c','{}');
            INSERT INTO assertions VALUES ('door','c','a','{"width":0.3333333333333333333333333333333333}',
            '2026-01-01T12:01:01+00','architect'),('a','c','a',
            '{"@action":"direct_option","target":{"@ref":"assertion","item":"door","context":"c","source":"a"}}',
            NULL,NULL), ('c','c','a',
            '{"@carry":"legacy extension","@chain":{"note":"unchanged"}}',NULL,NULL)""")
        triple.commit()
        original = _snapshot(triple, False)
        copy_legacy(triple, self.db)
        old = self.s.record(Quad("c", "c", "a", None))
        self.assertEqual("0.1.0", old["origin_format"])
        self.assertEqual("legacy extension", old["values"]["@carry"])
        with self.assertRaisesRegex(WriteError, "legacy_snapshot"):
            self.s.read(1)
        restored = self.scratch(False)
        copy_legacy(self.db, restored, reverse=True)
        self.assertEqual(original, _snapshot(restored, False))
        self.assertEqual(original, _snapshot(triple, False))
        with self.assertRaisesRegex(WriteError, "destination_not_empty"):
            copy_legacy(triple, self.db)

    def test_native_wire_example_13_9(self):
        from attedra_ref.values import parse_json_text

        text = (
            (ROOT / "Design_Options.md")
            .read_text()
            .split("## 13.9 ", 1)[1]
            .split("```json", 1)[1]
        )
        sub, expect, direct, capture = parse_json_text(text.split("```", 1)[0])

        def put(ref, at, values):
            return self.s.insert(dict(ref._asdict(), values=values), at=at)

        with self.s.batch():
            put(
                Quad("sets", "start", "owner", None),
                0,
                {"@action": "declare_set", "@project": {"@ref": "item", "id": "P"}},
            )
            put(
                Quad("seal-A", "start", "owner", None),
                0,
                {
                    "@action": "declare_option",
                    "@set": {"@ref": "item", "id": "sets"},
                    "@parents": [],
                },
            )
            put(
                Quad("detail-A", "issue-01", "A-501", None), 1, {"acoustic_seal": False}
            )
            put(
                Quad("stc-35", "spec-issue-1", "spec-08", None),
                1,
                {"door_acoustic_seal": True},
            )
            put(
                Quad("detail-A", "issue-02", "A-501", "seal-A"),
                2,
                {"acoustic_seal": True, "finish": "oak"},
            )
            self.s.insert(sub, at=3)
            self.s.insert(expect, at=3, expectation=True)
            ref = self.s.insert(direct, at=4)
            self.s.insert(capture, at=5)
        self.assertEqual("accepted", self.s.adoption(ref, 4)["standing"])
        self.assertEqual("captured", self.s.adoption(ref, 5)["standing"])
        self.assertEqual("open", self.s.standing("seal-A", 5))
        self.assertEqual(ref, self.s.insert(direct, at=4))
        self.assertEqual(direct["values"], self.s.record(ref)["values"])
        self.assertEqual(direct["values"]["@basis"], self.s.reviewed_basis(ref))
        self.assertEqual(
            Selector(
                Quad("detail-A", "e-accepted-19-nov", "A-501", None), "acoustic_seal"
            ),
            self.s.adoption(ref, 4)["duties"][0][0].expectation,
        )
        self.assertFalse(any(self.s.audit().values()))

    def test_recovery_refuses_quad_source_in_forward_mode(self):
        from attedra_ref.native_archive import copy_legacy

        self.s.declare(Quad("A", "declare", "owner", None), 0, "P", "set")
        q = Quad("door", "study", "schedule", "A")
        self.s.state(q, 1, {"seal": True})
        empty = self.scratch()
        with self.assertRaisesRegex(WriteError, "schema_mismatch"):
            copy_legacy(self.db, empty)
        self.assertFalse(empty.execute("SELECT 1 FROM items").fetchall())
        self.assertEqual({"seal": True}, self.s.record(q)["values"])

    def test_item_only_legacy_snapshot_remains_read_only(self):
        from attedra_ref.native_archive import copy_legacy

        old = self.scratch(False)
        old.execute("INSERT INTO items(id,kind) VALUES ('door','subject')")
        copy_legacy(old, self.db)
        with self.assertRaisesRegex(WriteError, "legacy_snapshot"):
            self.s.state(Quad("door", "issue", "plan", None), 1, {"seal": True})
        restored = self.scratch(False)
        counts = copy_legacy(self.db, restored, reverse=True)
        self.assertEqual({"items": 1, "connections": 0, "assertions": 0}, counts)

    def test_wire_order_and_invalid_retry_types(self):
        from attedra_ref.chains import as_ref

        q = Quad("door", "first", "plan", None)
        row = dict(q._asdict(), values={"seal": False})
        self.s.insert(row, at=1)
        for args in ({"at": True}, {"at": 1, "expectation": 0}):
            with self.subTest(args=args), self.assertRaises(WriteError):
                self.s.insert(row, **args)
        later = q._replace(context="next")
        body = {"seal": True, "@after": as_ref(Selector(q))}
        self.s.insert(dict(later._asdict(), values=body), at=1)
        self.assertEqual(q, self.s.exact(later).after)
        self.assertEqual({"seal": True}, self.s.exact(later).data)
        self.assertEqual(body, self.s.record(later)["values"])
        self.assertFalse(any(self.s.audit().values()))

    @staticmethod
    def directive_body(option, sources, entry, targets):
        from attedra_ref.native import item

        return {
            "@action": "direct_option",
            "@project": item("P"),
            "@option": item(option),
            "@frame": {
                "scope": item("P"),
                "cutoff": 3,
                "perspective": "record",
                "design": {"mode": "option", "project": "P", "option": option},
            },
            "@basis": sources,
            "@requires": [entry],
            "@targets": targets,
        }

    def test_wire_coequal_origins_require_complete_evidence(self):
        from attedra_ref.chains import as_ref

        sources = []
        for line in ("A", "B"):
            self.s.declare(Quad(line, "declare", "owner", None), 0, "P", line + "-set")
            q = Quad("door", "study", "schedule", line)
            self.s.state(q, 1, {"seal": True})
            sources.append(as_ref(Selector(q, "seal")))
        self.s.declare(Quad("C", "declare", "owner", None), 2, "P", "set", ("A", "B"))
        target = Quad("door", "expected", "schedule", None)
        self.s.insert(
            dict(target._asdict(), values={"seal": True}), at=3, expectation=True
        )
        entry = {"from": sources, "expectation": as_ref(Selector(target, "seal"))}
        body = self.directive_body("C", sources, entry, [as_ref(Selector(target))])

        def submit():
            self.s.insert(dict(DIRECTIVE._asdict(), values=body), at=6)

        for incomplete in (sources[0], [sources[0], sources[0]]):
            entry["from"] = incomplete
            with self.subTest(incomplete=incomplete), self.assertRaises(WriteError):
                submit()
        entry["from"] = list(reversed(sources))
        submit()
        self.assertEqual(1, len(self.s.outstanding(6, "P")))
        self.assertFalse(any(self.s.audit().values()))

    def test_typed_record_preserves_inherited_origins_and_required_acts(self):
        from attedra_ref.chains import as_ref

        sources = []
        for line in ("A", "B"):
            self.s.declare(Quad(line, "declare", "owner", None), 0, "P", line + "-set")
            q = Quad("door", "study", "schedule", line)
            self.s.state(q, 1, {"seal": True})
            sources.append(as_ref(Selector(q, "seal")))
        self.s.declare(Quad("C", "declare", "owner", None), 2, "P", "set", ("A", "B"))
        self.s.connection(Quad("membership", "study", "plan", "C"), 3, "P", "door")
        self.s.direct(DIRECTIVE, 6, "C")
        values = self.s.record(DIRECTIVE)["values"]
        (statement,) = (r for r in values["@requires"] if "expectation" in r)
        (edge,) = (r for r in values["@requires"] if "act" in r)
        self.assertEqual(sources, statement["from"])
        self.assertTrue(all(s in values["@basis"] for s in sources))
        self.assertEqual("connect", edge["act"]["kind"])
        self.assertFalse(any(self.s.audit().values()))

    def test_original_dev1_typed_directive_receipt_survives_transfer(self):
        from attedra_ref import native
        from attedra_ref.native_archive import export_archive, restore_archive

        self.s.declare(Quad("A", "declare", "owner", None), 0, "P", "set")
        self.s.connection(Quad("membership", "study", "plan", "A"), 1, "P", "door")
        record = native._record
        with patch.object(native, "_record", lambda event, design, **kw: record(event, None)):
            self.s.direct(DIRECTIVE, 6, "A")
        archive, sha = export_archive(self.db)
        other = self.scratch()
        restore_archive(other, archive, trusted_sha256=sha)
        self.assertEqual(
            self.s.record(DIRECTIVE), NativeSession(other).record(DIRECTIVE)
        )

    def test_wire_structural_directive_uses_section_13_3_act(self):
        from attedra_ref.chains import as_ref
        from attedra_ref.native import item
        from attedra_ref.native_archive import export_archive, restore_archive

        self.s.declare(Quad("A", "declare", "owner", None), 0, "P", "set")
        q = Quad("membership", "study", "plan", "A")
        self.s.connection(q, 1, "P", "door")
        source = as_ref(Selector(q))
        act = {
            "kind": "connect",
            "connection": {"@ref": "connection", "from": "P", "to": "door"},
            "by": item("plan"),
        }
        entry = {"from": source, "act": act}
        body = self.directive_body("A", [source], entry, [])
        self.s.insert(dict(DIRECTIVE._asdict(), values=body), at=6)
        self.assertEqual(1, len(self.s.outstanding(6, "P")))
        self.s.connection(Quad("membership", "issue", "other", None), 7, "P", "door")
        archive, sha = export_archive(self.db)
        other = self.scratch()
        restore_archive(other, archive, trusted_sha256=sha)
        self.assertEqual(
            "captured", NativeSession(other).adoption(DIRECTIVE, 7)["standing"]
        )

    def test_O16_uncited_suppressor_and_stale_plan(self):
        from coordination import carry, item

        q = Quad("door", "early", "plan", "A")
        self.s.declare(Quad("A", "declaration", "owner", None), 0, "P", "set")
        self.s.state(q, 1, {"room": item("quiet")})
        before = self.s.plan_removal(q)
        self.assertEqual([], before["reasons"])
        with self.s.batch():
            self.s.connection(
                Quad("door", "membership", "register", None), 0, "P", "door"
            )
            self.s.state(
                Quad("rule", "rules", "notes", None), 0, carry("room", "seal", "seal")
            )
            self.s.state(
                Quad("door", "prior", "plan", None), 0, {"room": item("studio")}
            )
            self.s.state(Quad("studio", "req", "spec", None), 2, {"seal": True})
            self.s.state(Quad("door", "schedule", "schedule", None), 2, {"seal": False})
            self.s.state(Quad("door", "late", "plan", "A"), 4, {"room": item("studio")})
        plan = self.s.plan_removal(q)
        self.assertIn(("P", "chains"), plan["affected"])
        with self.assertRaisesRegex(WriteError, "plan_stale"):
            self.s.confirm_removal(before)
        with self.assertRaisesRegex(WriteError, "removal_blocked"):
            self.s.confirm_removal(plan)
        self.assertEqual(q, self.s.exact(q).ref)
        orphan = Quad("orphan", "irrelevant", "register", None)
        self.s.state(orphan, 20, {"comment": "trial"})
        self.s.confirm_removal(self.s.plan_removal(orphan))
        with self.assertRaisesRegex(WriteError, "not_found"):
            self.s.record(orphan)

    def test_wire_decimal_replay_and_typed_tamper_detection(self):
        from attedra_ref.native_archive import export_archive

        q = Quad("measure", "issue", "schedule", None)
        values = {
            "positive": Decimal("1e3"),
            "small": Decimal("1e-8"),
            "zero": Decimal("-0.00"),
            "checked": True,
        }
        self.s.insert(dict(q._asdict(), values=values), at=1)
        self.assertEqual(values, self.s.exact(q).data)
        self.db.execute(
            """UPDATE assertions SET "values"=jsonb_set("values",'{checked}','1')"""
        )
        with self.assertRaisesRegex(WriteError, "admission_unverified"):
            export_archive(self.db)

    def test_replay_must_recreate_every_admission(self):
        from attedra_ref.native_archive import export_archive
        from attedra_ref.native_codec import pack
        from attedra_ref.values import to_json_text

        q = Quad("door", "issue", "schedule", None)
        self.s.state(q, 1, {"seal": True})
        # Empty selections resolve to base without inserting an assertion. A
        # stored admission can never legitimately replay to such a no-op.
        call = pack(((q, 1, "P", ()), {}))
        self.db.execute(
            """UPDATE assertions SET receipt=receipt || %s::jsonb WHERE admission=1""",
            (to_json_text({"op": "register", "call": call}),),
        )
        with self.assertRaisesRegex(WriteError, "admission_unverified"):
            export_archive(self.db)

    def test_removal_plan_protects_the_snapshot_boundary_of_a_batch(self):
        tail = Quad("orphan", "trial", "register", None)
        with self.s.batch():
            self.s.declare(Quad("A", "declare", "owner", None), 0, "P", "set")
            self.s.state(Quad("door", "issue", "plan", None), 1, {"seal": False})
            self.s.state(Quad("door", "issue", "spec", None), 1, {"seal": True})
            self.s.state(tail, 1, {"comment": "trial"})
        self.assertTrue(self.s.recorded_history("P")["direct"])
        plan = self.s.plan_removal(tail)
        self.assertIn("admission_dependency", plan["reasons"])
        with self.assertRaisesRegex(WriteError, "removal_blocked"):
            self.s.confirm_removal(plan)

    def test_copy_refuses_same_store_without_waiting(self):
        from attedra_ref.native_archive import copy_legacy

        with psycopg.connect(self.dsn) as second:
            second.execute("SET LOCAL lock_timeout='2s'")
            with self.assertRaisesRegex(WriteError, "store_busy"):
                copy_legacy(self.db, second, reverse=True)

    def test_C37_C39_rule_edit_failure_atomicity_reopen_and_recovery(self):
        from attedra_ref import native
        from attedra_ref.native_archive import export_archive, restore_archive

        with self.s.batch():
            populate(self.s, "revised")
        new = Quad("rule-detail", "notes-issue-2", "A-001", None)
        original = self.s.recorded_history("P")
        flush = native._flush
        with psycopg.connect(self.dsn) as reader:
            concurrent = NativeSession(reader)

            def interrupted(conn, a):
                flush(conn, a)
                self.assertEqual(original, concurrent.recorded_history("P"))
                self.assertEqual(
                    1,
                    len(
                        concurrent.chain_report("P", 10, property="acoustic_seal")[
                            "findings"
                        ]
                    ),
                )
                raise RuntimeError("simulated interruption after maintenance")

            with (
                patch.object(native, "_flush", interrupted),
                self.assertRaisesRegex(RuntimeError, "interruption"),
            ):
                self.s.state(new, 10, {"carry": None})
            self.assertEqual(original, self.s.recorded_history("P"))
            with self.assertRaisesRegex(WriteError, "not_found"):
                self.s.record(new)
            for _ in range(2):
                self.s.state(new, 10, {"carry": None})
            self.assertFalse(
                concurrent.chain_report("P", 10, property="acoustic_seal")["findings"]
            )
            changed = concurrent.recorded_history("P")
            self.assertNotEqual(original, changed)
        archive, sha = export_archive(self.db)
        other = self.scratch()
        restore_archive(other, archive, trusted_sha256=sha)
        self.assertEqual(changed, NativeSession(other).recorded_history("P"))
        self.assertEqual(
            self.s.chain_report("P", 3), NativeSession(other).chain_report("P", 3)
        )

    def test_unknown_period_snapshot_fails_audit_and_export(self):
        from attedra_ref.native_archive import export_archive

        with self.s.batch():
            populate(self.s, "options")
        self.db.execute("""UPDATE assertions SET "values"=jsonb_set("values",'{snapshot}',to_jsonb('unknown'::text))
                            WHERE source_id='@attedra/history'""")
        self.assertIn(("P", "snapshot", 1), self.s.audit()["differences"])
        with self.assertRaisesRegex(WriteError, "admission_unverified"):
            export_archive(self.db)
