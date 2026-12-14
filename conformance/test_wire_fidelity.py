"""§§13.1, 13.3 and 13.11. Record interchange and original admission evidence."""

from copy import deepcopy
import os
import unittest

import psycopg

from attedra_ref import adapter, native_wire
from attedra_ref.chains import as_ref
from attedra_ref.design import Decision, Field, Quad, Selector
from attedra_ref.errors import WriteError
from attedra_ref.native import Account, NativeSession, item
from attedra_ref.native_archive import export_archive, restore_archive
from attedra_ref.native_codec import pack
from attedra_ref.scratch import scratch_store


LINE = Quad("A", "declare", "owner", None)
BASE = Quad("door", "base", "schedule", None)
LATER = BASE._replace(context="later")
STUDY = Quad("door", "study", "consultant", "A")
DECISION = Quad("P", "decision", "minutes", None)
SEAL = Field("door", "schedule", "seal")
BINDING = {Field("door", "consultant", "seal"): "schedule"}
ORIGIN = Selector(STUDY, "seal")
TARGET = Quad("door", "expected", "schedule", None)


def row(ref, values):
    return dict(ref._asdict(), values=values)


def decision(cutoff=3):
    return {
        "@action": "direct_option",
        "@project": item("P"),
        "@option": item("A"),
        "@frame": {
            "scope": item("P"),
            "cutoff": cutoff,
            "perspective": "record",
            "design": {"mode": "option", "project": "P", "option": "A"},
        },
        "@basis": [as_ref(ORIGIN)],
        "@requires": [],
        "@targets": [],
    }


def bound(cutoff=3):
    body = decision(cutoff)
    body["@bindings"] = [{"from": as_ref(ORIGIN), "by": item("schedule")}]
    return body


def calls():
    return [
        ("declare", (LINE, 0, "P", "set"), {}),
        ("state", (BASE, 1, {"seal": False}), {}),
        ("state", (LATER, 1, {"seal": True}), {"after": BASE}),
        ("state", (STUDY, 2, {"seal": True}), {}),
        ("direct", (DECISION, 3, "A"), {"by": BINDING}),
    ]


def prepared():
    a = Account()
    for op, args, kwargs in calls()[:-1]:
        a.apply(op, args, kwargs)
    return a


class WireFidelity(unittest.TestCase):
    def test_original_032_receipts_and_new_projection(self):
        # Hashes produced by the unmodified 0.3.2 Account for calls() above.
        # Both earlier omissions are intentional in this historical fixture.
        hashes = (
            "b34a61bc2ba9c80c254cae21ced21d48e837c5e8eb846b32d16233b30180665c",
            "c6d9f4fdb5ac730186bb9df85423608ed6be3032b39f4a6cd132087a54620b17",
            "31373c91ef4f0fb898e8c0f5c50c394071ac1484782b5ffacff5a67343e47c72",
            "a36ba6278481177ec06237290f18fb494b944025db8e798aaf3254af46ba1f49",
            "96acb92756fd33553a520f0b38761712b3387bc49bcd393d27d8c33d35a824a2",
        )
        old, new = Account(), Account()
        for seq, (op, args, kwargs) in enumerate(calls(), 1):
            ref, tick = args[:2]
            receipt = dict(
                op=op,
                at=tick,
                call=pack((args, kwargs)),
                prior=old.head,
                wire=False,
                hash=hashes[seq - 1],
            )
            if op == "direct":
                body = decision()
                frozen = Decision("A", frozenset({"A"}), "P", (), BINDING, (ORIGIN,))
                receipt.update(frozen=pack(frozen), comparison="literal-typed-v1")
            elif op == "declare":
                body = {
                    "@action": "declare_option",
                    "@set": item("set"),
                    "@parents": [],
                }
            else:
                body = args[2]
            stored = ("0.2.0", body, receipt, seq)
            old.replay(ref, stored)
            self.assertEqual(old.rows[ref], stored)
            new.apply(op, args, kwargs)
        self.assertEqual(old.head, hashes[-1])
        self.assertEqual(old.design.read(1), new.design.read(1))
        self.assertEqual(old.design.exact(DECISION), new.design.exact(DECISION))
        self.assertEqual(new.rows[DECISION][1], bound())
        self.assertEqual(new.rows[LATER][1]["@after"], as_ref(Selector(BASE)))
        self.assertNotEqual(old.head, new.head)

    def test_steward_is_optional_and_singular(self):
        q = Quad("set", "declare", "owner", None)
        body = {"@action": "declare_set", "@project": item("P")}
        for steward in ([item("a"), item("b")], None, "a", as_ref(ORIGIN)):
            a = Account()
            with self.subTest(steward=steward), self.assertRaises(WriteError):
                native_wire.insert(a, row(q, {**body, "@steward": steward}), 0)
            self.assertEqual(a.rows, {})
        for addition in ({}, {"@steward": item("a")}):
            self.assertEqual(
                native_wire.insert(Account(), row(q, {**body, **addition}), 0), q
            )

    def test_old_wire_receipt_is_replayed_but_cannot_authorize_new_input(self):
        q = Quad("set", "declare", "owner", None)
        body = {
            "@action": "declare_set",
            "@project": item("P"),
            "@steward": [item("one"), item("two")],
        }
        # Captured directly from the 0.3.2 wire reader.
        receipt = dict(
            op="declare_set",
            at=0,
            call=pack(((q, 0), {})),
            wire=True,
            prior="0" * 64,
            hash="ef8016d22a951df4cf097ee1af7e427675f2bd717f58727f59da1e875e121d46",
        )
        a = Account()
        a.replay(q, ("0.2.0", body, receipt, 1))
        self.assertEqual(native_wire.insert(a, row(q, body), 0), q)
        with self.assertRaises(WriteError):
            native_wire.insert(Account(), dict(row(q, body), receipt=receipt), 0)
        changed = deepcopy(body)
        changed["@steward"].reverse()
        with self.assertRaisesRegex(WriteError, "admission_unverified"):
            Account().replay(q, ("0.2.0", changed, receipt, 1))

    def test_inherited_proposal_keeps_zero_difference_binding_and_basis(self):
        a = prepared()
        child = LINE._replace(item="B")
        a.apply("declare", (child, 2, "P", "other", ("A",)), {})
        a.apply("direct", (DECISION, 3, "B"), {"by": BINDING, "after": STUDY})
        values = a.rows[DECISION][1]
        self.assertEqual(values["@basis"], [as_ref(ORIGIN)])
        self.assertEqual(values["@bindings"], bound()["@bindings"])
        self.assertEqual(values["@after"], as_ref(Selector(STUDY)))
        peer = prepared()
        peer.apply("declare", (child, 2, "P", "other", ("A",)), {})
        native_wire.insert(peer, row(DECISION, values), 3)
        self.assertEqual(peer.design.exact(DECISION), a.design.exact(DECISION))
        replayed = Account()
        for ref, record in a.rows.items():
            replayed.replay(ref, record)
        self.assertEqual(replayed.head, a.head)

    def test_connection_order_and_whole_removal(self):
        a, peer = Account(), Account()
        for q, active, kw in ((BASE, True, {}), (LATER, False, {"after": BASE})):
            a.apply("connection", (q, 1, "P", "door", active), kw)
            native_wire.insert(peer, row(q, a.rows[q][1]), 1)
        self.assertEqual(peer.design.read(1), a.design.read(1))
        empty = LATER._replace(context="empty")
        a.apply("state", (empty, 2, None), {"after": LATER})
        self.assertIsNone(a.rows[empty][1])
        self.assertEqual(a.design.exact(empty).after, LATER)

    def test_cutoff_and_artifact_edition(self):
        a = prepared()
        for cutoff in ([], None, False, "2025-02-29Z", "yesterday"):
            with (
                self.subTest(cutoff=cutoff),
                self.assertRaisesRegex(WriteError, "invalid_frame"),
            ):
                native_wire.insert(a, row(DECISION, bound(cutoff)), 3)
        body = bound("2026-11-18T16:00:00-08:00")
        minutes = {"@ref": "artifact", "id": "minutes.pdf"}
        body["@basis"].append(minutes)
        body.update({"@party": item("owner"), "@issuance": item("issue")})
        for extra in ({}, {"edition": "  "}, {"edition": []}):
            minutes.update(extra)
            with (
                self.subTest(extra=extra),
                self.assertRaisesRegex(WriteError, "invalid_basis"),
            ):
                native_wire.insert(a, row(DECISION, body), 3)
        minutes["edition"] = "2026-11-18"
        native_wire.insert(a, row(DECISION, body), 3)
        with self.assertRaisesRegex(WriteError, "cutoff_tick_required"):
            a.reviewed_differences(DECISION)
        self.assertEqual(
            a.reviewed_differences(DECISION, cutoff_tick=1)["cutoff_tick"], 1
        )

    def test_review_compares_the_original_prefix(self):
        a = prepared()
        # The schedule showed a seal at review and no seal at admission.
        a.apply("state", (LATER._replace(context="again"), 2, {"seal": False}), {})
        native_wire.insert(a, row(TARGET, {"seal": True}), 2, expectation=True)
        body = bound(1)
        body["@targets"] = [as_ref(Selector(TARGET))]
        body["@requires"] = [
            {"from": as_ref(ORIGIN), "expectation": as_ref(Selector(TARGET, "seal"))}
        ]
        self.assertEqual(native_wire.insert(a, row(DECISION, body), 3), DECISION)
        result = a.reviewed_differences(DECISION)
        self.assertEqual(result["missing_origins"], (ORIGIN,))
        before, after = result["changed_base"][SEAL]
        self.assertEqual(
            ([p.value for p in before], [p.value for p in after]), ([True], [False])
        )
        self.assertEqual(a.design.drift(DECISION), {})
        # A correction received afterwards must not rewrite this diagnostic.
        a.apply(
            "correct",
            (Quad("door", "erratum", "schedule", None), 4, LATER),
            {"values": {"seal": False}},
        )
        self.assertEqual(a.reviewed_differences(DECISION), result)

    def test_mixed_index_never_exposes_removal_as_a_triple(self):
        target = {k: v for k, v in BASE._asdict().items() if k != "option"}
        raw = {
            "item": "P",
            "context": "support",
            "source": "letter",
            "values": {
                "@action": "establish",
                "@targets": [{"@ref": "assertion", **target}],
            },
        }
        legacy = adapter.from_legacy(raw)
        self.assertEqual(adapter.to_legacy(legacy)["record"], raw)
        removed = adapter.from_native(row(BASE, None))
        self.assertEqual(
            adapter.to_legacy(legacy, index={BASE: removed}),
            {
                "limitation": "legacy_unrepresentable",
                "records": [as_ref(Selector(BASE))],
            },
        )


DSN = os.environ.get("ATTEDRA_DSN")


@unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
class PersistentWireFidelity(unittest.TestCase):
    def fresh(self):
        dsn = self.enterContext(scratch_store(DSN, native=True))
        return NativeSession(self.enterContext(psycopg.connect(dsn)))

    def transfer(self, source, peer, ref, at):
        record = adapter.import_record(adapter.export_record(source.record(ref)))
        self.assertEqual(record.pop("origin_format"), adapter.NATIVE)
        self.assertEqual(peer.insert(record, at=at), ref)
        self.assertEqual(peer.insert(record, at=at), ref)
        self.assertEqual(source.record(ref), peer.record(ref))

    def test_typed_to_standalone_to_wire_and_archive(self):
        source, peer, restored = self.fresh(), self.fresh(), self.fresh()
        with source.batch():
            for op, args, kwargs in calls():
                getattr(source, op)(*args, **kwargs)
        peer.declare(LINE, 0, "P", "set")
        for _, args, _ in calls()[1:]:
            self.transfer(source, peer, args[0], args[1])
        archive, checksum = export_archive(source.conn)
        restore_archive(restored.conn, archive, trusted_sha256=checksum)
        self.assertEqual(export_archive(restored.conn), (archive, checksum))
        for s in (source, peer, restored):
            self.assertEqual(s.exact(LATER).after, BASE)
            self.assertEqual([p.value for p in s.read(1)[SEAL]], [True])
            self.assertEqual(s.exact(DECISION).data.by, BINDING)
            self.assertEqual(s.adoption(DECISION, 3)["standing"], "captured")
            self.assertEqual(s.outstanding(3, "P"), {})
            self.assertEqual(s.reviewed_differences(DECISION)["missing_origins"], ())
            self.assertFalse(any(s.audit().values()))

    def test_unordered_issues_stay_unordered(self):
        source, peer = self.fresh(), self.fresh()
        for q, value in ((BASE, False), (LATER, True)):
            source.state(q, 1, {"seal": value})
            self.transfer(source, peer, q, 1)
        self.assertCountEqual([p.value for p in peer.read(1)[SEAL]], [True, False])
        self.assertEqual(peer.read(1), source.read(1))

    def test_bad_steward_aborts_entire_batch(self):
        s = self.fresh()
        q = Quad("set", "declare", "owner", None)
        bad = {
            "@action": "declare_set",
            "@project": item("P"),
            "@steward": [item("one"), item("two")],
        }
        with self.assertRaises(WriteError), s.batch():
            s.state(BASE, 1, {"seal": False})
            s.insert(row(q, bad), at=0)
        for key in (BASE, q):
            with self.assertRaisesRegex(WriteError, "not_found"):
                s.record(key)
