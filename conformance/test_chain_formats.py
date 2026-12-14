"""D02 and C36. Executable rules require an explicit vocabulary at admission."""

from copy import deepcopy
import os
import unittest

import psycopg
from attedra_ref import adapter, native_wire
from attedra_ref.chains import ChainEngine
from attedra_ref.design import Field, Selector
from attedra_ref.errors import WriteError
from attedra_ref.native import Account, NativeSession
from attedra_ref.native_archive import export_archive, restore_archive
from attedra_ref.native_codec import digest, pack, unpack
from attedra_ref.scratch import scratch_store

from test_chains import engine, q, ref, rule

OLD = q("map", "notes", "old")
NEW = OLD._replace(context="new")
BODY = {"mapping": rule()}


def row(key=OLD, values=BODY):
    return dict(key._asdict(), values=deepcopy(values))


def explicit(record):
    return {"origin_format": "0.3.0", "record": record}


def setup(write):
    write("connection", q("d", "register"), 0, "P", "d")
    write("state", q("d", "schedule"), 0, {"detail": ref("type")})
    write("state", q("type", "detail"), 0, {"seal": False})
    write("state", q("d", "spec"), 0, {"seal": True})


def report(account, at=5, **frame):
    result = engine(account.design, at, **frame).chain_report("seal")
    assert result == engine(account.design, at, method="sql", **frame).chain_report(
        "seal"
    )
    return result


class ChainFormats(unittest.TestCase):
    def setUp(self):
        self.a = Account()
        setup(lambda op, *args: self.a.apply(op, args, {}))

    def test_explicit_activation_is_separate_from_record_bytes(self):
        old = adapter.from_native(row())
        new = adapter.from_native(explicit(row()))
        self.assertEqual(new, adapter.from_native(row(), origin_format=adapter.CHAIN))
        self.assertEqual("format_mismatch", adapter.replay_status(old, new))
        for record in old, new:
            self.assertEqual(
                record, adapter.import_record(adapter.export_record(record))
            )
        self.assertEqual("legacy_unrepresentable", adapter.to_legacy(new)["limitation"])
        self.assertTrue(adapter.to_legacy(old)["unsupported"])
        for invalid in (
            {"record": row()},
            {"origin_format": "0.0.0", "record": row()},
            explicit(old),
            dict(explicit(row()), values=BODY),
        ):
            with self.assertRaises(WriteError) as error:
                adapter.from_native(invalid)
            self.assertEqual("format_mismatch", error.exception.code)
        with self.assertRaisesRegex(WriteError, "format_mismatch"):
            adapter.from_native(explicit(row()), origin_format=adapter.NATIVE)

    def test_rule_shaped_extension_retries_and_separate_reissue(self):
        a = self.a
        native_wire.insert(a, row(), 1)
        original = a.head
        self.assertFalse(a.carries)
        self.assertEqual("0.2.0", a.rows[OLD][0])
        self.assertEqual([], report(a)["findings"])
        self.assertIn("unsupported", {x["reason"] for x in report(a)["excluded"]})
        self.assertEqual(OLD, native_wire.insert(a, row(), 1))
        with self.assertRaisesRegex(WriteError, "format_mismatch"):
            native_wire.insert(a, explicit(row()), 1)
        self.assertEqual(original, a.head)
        native_wire.insert(a, explicit(row(NEW)), 2)
        self.assertEqual(1, len(report(a)["findings"]))
        self.assertEqual([], report(a, 1)["findings"])
        with self.assertRaisesRegex(WriteError, "format_mismatch"):
            native_wire.insert(a, row(NEW), 2)
        b = Account()
        for key, stored in a.rows.items():
            b.replay(key, stored)
        self.assertEqual(a.rows, b.rows)
        self.assertEqual(report(a), report(b))

    def test_unknown_extension_shape_and_correction_stay_opaque(self):
        a = self.a
        malformed = {"mapping": {"@carry": "a future syntax"}, "other": 42}
        native_wire.insert(a, row(values=malformed), 1)
        self.assertEqual(42, a.design.read(1)[Field("map", "notes", "other")][0].value)
        self.assertFalse(report(a)["findings"])
        a.apply("correct", (q("fix", "notes"), 2, OLD), {"values": BODY})
        self.assertFalse(a.carries)
        self.assertFalse(report(a)["findings"])
        with self.assertRaisesRegex(WriteError, "invalid_carry"):
            native_wire.insert(a, explicit(row(NEW, malformed)), 3)
        self.assertNotIn(NEW, a.rows)

    def test_mixed_origins_and_withdrawal(self):
        a = self.a
        for line in ("A", "B"):
            a.apply("declare", (q(line, "owner"), 0, "P", "set-" + line), {})
        old, new = OLD._replace(option="A"), NEW._replace(option="B")
        native_wire.insert(a, row(old), 1)
        native_wire.insert(a, explicit(row(new)), 1)
        frame = dict(mode="preview", members=["A", "B"])
        (finding,) = report(a, **frame)["findings"]
        origins = finding["support"][0]["rule_origins"]
        self.assertEqual(["B"], [r["option"] for r in origins])
        a.apply(
            "withdraw",
            (q("revoked", "notes", "out", "B"), 2, Selector(new, "mapping")),
            {},
        )
        self.assertFalse(report(a, **frame)["findings"])

    def test_old_proposal_cannot_be_promoted_by_a_directive(self):
        a = self.a
        a.apply("declare", (q("A", "owner"), 0, "P", "set"), {})
        native_wire.insert(a, row(OLD._replace(option="A")), 1)
        decision = q("P", "chair")
        a.apply("direct", (decision, 2, "A"), {})
        (target,) = a.rows[decision][1]["@targets"]
        self.assertEqual(adapter.NATIVE, a.rows[adapter.quad(target)][0])
        self.assertFalse(report(a, mode="directed")["findings"])
        self.assertEqual(
            pack(a.design.exact(decision)), pack(unpack(pack(a.design.exact(decision))))
        )

    def test_active_requirement_needs_an_executable_base_issue(self):
        a = self.a
        a.apply("declare", (q("A", "owner"), 0, "P", "set"), {})
        native_wire.insert(a, explicit(row(OLD._replace(option="A"))), 1)
        a.apply("direct", (q("P", "chair"), 2, "A"), {})
        native_wire.insert(a, row(), 3)
        self.assertTrue(a.design.outstanding(3, "P"))
        self.assertFalse(report(a)["findings"])
        self.assertTrue(report(a, mode="directed")["findings"])
        native_wire.insert(a, explicit(row(NEW)), 4)
        self.assertFalse(a.design.outstanding(4, "P"))
        self.assertTrue(report(a)["findings"])

    def test_tied_issues_with_different_formats_remain_uncertain(self):
        a = self.a
        native_wire.insert(a, row(), 1)
        native_wire.insert(a, explicit(row(NEW)), 1)
        result = report(a)
        self.assertTrue(result["ambiguous"])
        self.assertFalse(result["findings"])
        bounded = ChainEngine(a.design.read(1), max_candidates=1).chain_report()
        self.assertFalse(bounded["complete"])
        self.assertFalse(bounded["findings"])

    def test_historical_unmarked_wire_promotion_cannot_authorize_a_rule(self):
        a = Account()
        native_wire.insert(a, explicit(row()), 1)
        fmt, body, receipt, seq = deepcopy(a.rows[OLD])
        receipt.pop("origin_format")
        receipt.pop("hash")
        receipt["hash"] = digest((receipt["prior"], seq, OLD, fmt, body, receipt))
        with self.assertRaisesRegex(WriteError, "admission_unverified"):
            Account().replay(OLD, (fmt, body, receipt, seq))


@unittest.skipUnless(os.environ.get("ATTEDRA_DSN"), "needs disposable PostgreSQL")
class PersistedFormats(unittest.TestCase):
    def fresh(self):
        dsn = self.enterContext(scratch_store(os.environ["ATTEDRA_DSN"], native=True))
        return NativeSession(self.enterContext(psycopg.connect(dsn)))

    def test_cold_archive_opaque_and_explicit_origins(self):
        s = self.fresh()
        with s.batch():
            setup(lambda op, *args: getattr(s, op)(*args))
            s.insert(row(), at=1)
            s.insert(row(NEW), at=2, origin_format=adapter.CHAIN)
        archive, sha = export_archive(s.conn)
        restored = self.fresh()
        restore_archive(restored.conn, archive, trusted_sha256=sha)
        self.assertEqual((archive, sha), export_archive(restored.conn))
        for account in (s, restored):
            self.assertEqual("0.2.0", account.record(OLD)["origin_format"])
            self.assertEqual("0.3.0", account.record(NEW)["origin_format"])
            self.assertFalse(account.chain_report("P", 1)["findings"])
            self.assertEqual(1, len(account.chain_report("P", 2)["findings"]))
            self.assertFalse(any(account.audit().values()))
            self.assertEqual(NEW, account.insert(explicit(row(NEW)), at=2))
            with self.assertRaisesRegex(WriteError, "format_mismatch"):
                account.insert(row(NEW), at=2)
