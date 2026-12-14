"""Shared duties retain a stable selector across typed and wire admissions (§13.3)."""

import os
import unittest
from unittest.mock import patch

import psycopg

from attedra_ref import native
from attedra_ref.adapter import quad
from attedra_ref.chains import as_ref
from attedra_ref.design import Quad, Selector
from attedra_ref.errors import WriteError
from attedra_ref.native import NativeSession, item
from attedra_ref.native_archive import export_archive, restore_archive
from attedra_ref.scratch import scratch_store

DSN = os.environ.get("ATTEDRA_DSN")
FIRST = Quad("P", "first", "owner", None)
SECOND = Quad("P", "second", "owner", None)
SUPPORT = Quad("P", "support", "owner", None)
RELEASE = Quad("P", "release", "owner", None)
TARGET = Quad("door", "expected", "schedule", None)
STUDY = Quad("door", "study", "schedule", "A")


def wire(ref, line, at, target, props):
    origins = [as_ref(Selector(STUDY._replace(option=line), prop)) for prop in props]
    body = {
        "@action": "direct_option",
        "@project": item("P"),
        "@option": item(line),
        "@frame": {
            "scope": item("P"),
            "cutoff": at,
            "perspective": "record",
            "design": {"mode": "option", "project": "P", "option": line},
        },
        "@basis": origins,
        "@requires": [
            {"from": origin, "expectation": as_ref(Selector(target, prop))}
            for prop, origin in zip(props, origins, strict=True)
        ],
        "@targets": [as_ref(Selector(target))],
    }
    return dict(ref._asdict(), values=body)


def selector(session, ref):
    (entry,) = session.record(ref)["values"]["@requires"]
    target = entry["expectation"]
    return Selector(quad(target), target.get("property"))


@unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
class DutyIdentity(unittest.TestCase):
    def setUp(self):
        self.dsn = self.enterContext(scratch_store(DSN, native=True))
        self.session = NativeSession(self.enterContext(psycopg.connect(self.dsn)))

    def prepare(self, values, *, explicit=True, second_values=None):
        s = self.session
        with s.batch():
            if values is None:
                s.state(TARGET._replace(context="base"), 0, {"seal": True})
            for line in ("A", "B"):
                s.declare(Quad(line, "declare", "owner", None), 0, "P", line + "-set")
                proposed = second_values if line == "B" and second_values is not None else values
                s.state(STUDY._replace(option=line), 1, proposed)
            if explicit:
                s.insert(dict(TARGET._asdict(), values=values), at=2, expectation=True)
                props = list(values) if values is not None else [None]
                s.insert(wire(FIRST, "A", 3, TARGET, props), at=3)
            else:
                s.direct(FIRST, 3, "A")

    def restore(self):
        archive, checksum = export_archive(self.session.conn)
        dsn = self.enterContext(scratch_store(DSN, native=True))
        conn = self.enterContext(psycopg.connect(dsn))
        restore_archive(conn, archive, trusted_sha256=checksum)
        self.assertEqual((archive, checksum), export_archive(conn))
        return NativeSession(conn)

    def check_shared(self, s, unit):
        self.assertEqual({unit: {FIRST}}, s.outstanding(3, "P"))
        self.assertEqual({unit: {FIRST, SECOND}}, s.outstanding(4, "P"))
        self.assertEqual(s.outstanding(4, "P"), s.snapshot().outstanding(4, "P"))
        for ref in (FIRST, SECOND):
            self.assertEqual(unit, s.exact(ref).data.needs[0].expectation)
            self.assertEqual(unit, s.adoption(ref, 4)["duties"][0][0].expectation)
        self.assertFalse(any(s.audit().values()))

    def check_release(self, unit):
        s = self.session
        s.support(SUPPORT, 5, "P", expectation=unit)
        s.release(RELEASE, 6, expectation=unit)
        with psycopg.connect(self.dsn) as reopened:
            for other in (NativeSession(reopened), self.restore()):
                self.check_shared(other, unit)
                self.assertEqual(
                    {unit: {FIRST, SECOND, SUPPORT}}, other.outstanding(5, "P")
                )
                self.assertEqual(unit, other.exact(SUPPORT).data.needs[0].expectation)
                self.assertEqual(unit, other.exact(RELEASE).data)
                self.assertEqual({}, other.outstanding(6, "P"))
                for ref in (FIRST, SECOND):
                    self.assertEqual("released", other.adoption(ref, 6)["standing"])

    def test_typed_directive_keeps_wire_selector_at_every_cutoff(self):
        self.prepare({"seal": True})
        s = self.session
        unit = Selector(TARGET, "seal")
        self.assertEqual({unit: {FIRST}}, s.outstanding(3, "P"))
        s.direct(SECOND, 4, "B")
        self.assertEqual(SECOND, s.direct(SECOND, 4, "B"))
        for ref in (FIRST, SECOND):
            self.assertEqual(unit, selector(s, ref))
        self.check_release(unit)

    def test_wire_directive_reuses_a_live_generated_target(self):
        self.prepare({"seal": True}, explicit=False)
        s = self.session
        unit = selector(s, FIRST)
        self.assertTrue(unit.ref.context.startswith("@attedra/expect/"))
        payload = wire(SECOND, "B", 4, unit.ref, ["seal"])
        self.assertEqual(SECOND, s.insert(payload, at=4))
        self.assertEqual(SECOND, s.insert(payload, at=4))
        self.assertEqual(unit, selector(s, SECOND))
        self.check_release(unit)

    def test_wire_cannot_revive_or_anticipate_a_generated_target(self):
        self.prepare({"seal": True}, explicit=False)
        s = self.session
        unit = selector(s, FIRST)
        with self.assertRaisesRegex(WriteError, "incomplete_directive"):
            s.insert(wire(SECOND, "B", 2, unit.ref, ["seal"]), at=2)
        s.release(RELEASE, 4, unit)
        with self.assertRaisesRegex(WriteError, "inactive_expectation"):
            s.insert(wire(SECOND, "B", 5, unit.ref, ["seal"]), at=5)
        # A renewed demand gets a new identity, never one of the rejected addresses.
        s.direct(SECOND, 5, "B")
        self.assertNotEqual(unit, selector(s, SECOND))
        self.assertEqual({unit: {FIRST}}, s.outstanding(3, "P"))
        self.assertFalse(any(s.audit().values()))

    def test_whole_item_removal_keeps_the_explicit_quad(self):
        self.prepare(None)
        self.session.direct(SECOND, 4, "B")
        self.assertEqual(Selector(TARGET), selector(self.session, SECOND))
        self.check_release(Selector(TARGET))

    def test_two_properties_keep_one_row_and_independent_standings(self):
        values = {"seal": True, "finish": "oak"}
        self.prepare(values)
        s = self.session
        s.direct(SECOND, 4, "B")
        body = s.record(SECOND)["values"]
        self.assertEqual([as_ref(Selector(TARGET))], body["@targets"])
        self.assertCountEqual(
            [as_ref(Selector(TARGET, prop)) for prop in values],
            [r["expectation"] for r in body["@requires"]],
        )
        seal, finish = (Selector(TARGET, prop) for prop in values)
        s.release(RELEASE, 5, seal)
        restored = self.restore()
        self.assertEqual(values, restored.record(TARGET)["values"])
        self.assertEqual(
            {seal: {FIRST, SECOND}, finish: {FIRST, SECOND}},
            restored.outstanding(4, "P"),
        )
        self.assertEqual({finish: {FIRST, SECOND}}, restored.outstanding(5, "P"))

    def test_wire_reuses_only_the_required_property_of_a_shared_row(self):
        self.prepare({"seal": True, "finish": "oak"}, second_values={"seal": True})
        s = self.session
        peer = self.restore()
        s.direct(SECOND, 4, "B")
        payload = dict(SECOND._asdict(), values=s.record(SECOND)["values"])
        self.assertEqual([as_ref(Selector(TARGET, "seal"))], payload["values"]["@targets"])
        too_broad = {**payload["values"], "@targets": [as_ref(Selector(TARGET))]}
        with self.assertRaisesRegex(WriteError, "incomplete_directive"):
            peer.insert(dict(payload, values=too_broad), at=4)
        self.assertEqual(SECOND, peer.insert(payload, at=4))
        for session in (s, peer, self.restore()):
            account = session._account()
            support = {**as_ref(Selector(SECOND, "seal")), "support": as_ref(Selector(TARGET))}
            account.validate_selector(support)
            with self.assertRaisesRegex(WriteError, "unresolved_selector"):
                account.validate_selector(dict(support, property="finish"))
            self.assertEqual(
                {Selector(TARGET, "seal"): {FIRST, SECOND}, Selector(TARGET, "finish"): {FIRST}},
                session.outstanding(4, "P"),
            )
            self.assertFalse(any(session.audit().values()))

    def test_wire_reuse_respects_the_corrected_effective_tick(self):
        self.prepare({"seal": True}, explicit=False)
        s = self.session
        s.correct(Quad("P", "fix", "owner", None), 5, FIRST, effective=2)
        peer = self.restore()
        s.direct(SECOND, 2, "B")
        payload = dict(SECOND._asdict(), values=s.record(SECOND)["values"])
        self.assertEqual(SECOND, peer.insert(payload, at=2))
        self.assertEqual({selector(s, FIRST): {FIRST, SECOND}}, peer.outstanding(2, "P"))
        self.assertFalse(any(peer.audit().values()))

    def test_development_receipt_with_whole_target_preserves_original_bytes(self):
        self.prepare({"seal": True, "finish": "oak"}, second_values={"seal": True})
        original = native._record
        with patch.object(native, "_record", lambda e, d, **kw: original(e, d)):
            self.session.direct(SECOND, 4, "B")
        restored = self.restore()
        self.assertEqual([as_ref(Selector(TARGET))], restored.record(SECOND)["values"]["@targets"])
        self.assertEqual({FIRST}, restored.outstanding(4, "P")[Selector(TARGET, "finish")])

    def test_new_target_cannot_smuggle_an_unrequested_property(self):
        s = self.session
        s.declare(Quad("A", "declare", "owner", None), 0, "P", "A-set")
        s.state(STUDY, 1, {"seal": True})
        s.insert(dict(TARGET._asdict(), values={"seal": True, "finish": "oak"}),
                 at=2, expectation=True)
        for target in (Selector(TARGET), Selector(TARGET, "seal")):
            payload = wire(FIRST, "A", 3, TARGET, ["seal"])
            payload["values"]["@targets"] = [as_ref(target)]
            with self.assertRaisesRegex(WriteError, "incomplete_directive"):
                s.insert(payload, at=3)
        self.assertEqual({}, s.outstanding(3, "P"))

    def test_generated_target_keeps_independent_project_supports_on_wire(self):
        self.prepare({"seal": True}, explicit=False)
        s = self.session
        s.declare(Quad("C", "declare", "owner", None), 0, "Q", "C-set")
        s.state(STUDY._replace(option="C"), 1, {"seal": True})
        peer = self.restore()
        other = SECOND._replace(item="Q")
        unit = selector(s, FIRST)
        s.direct(other, 4, "C")
        self.assertEqual(unit, selector(s, other))
        payload = dict(other._asdict(), values=s.record(other)["values"])
        self.assertEqual(other, peer.insert(payload, at=4))
        for session in (s, peer):
            self.assertEqual({unit: {FIRST}}, session.outstanding(4, "P"))
            self.assertEqual({unit: {other}}, session.outstanding(4, "Q"))
            session.cancel(Quad("P", "undo", "owner", None), 5, FIRST)
            self.assertEqual({}, session.outstanding(5, "P"))
            self.assertEqual({unit: {other}}, session.outstanding(5, "Q"))
            session.state(STUDY._replace(option=None), 6, {"seal": True})
            self.assertEqual("withdrawn", session.adoption(FIRST, 6)["duties"][0][1])
            self.assertEqual("captured", session.adoption(other, 6)["duties"][0][1])
            self.assertFalse(any(session.audit().values()))

    def test_legacy_alias_receipt_stays_verifiable_without_renaming_original(self):
        self.prepare({"seal": True})
        s = self.session
        # Reproduce the 0.3.1 typed target encoding without changing a stored receipt.
        target = native._target
        with patch.object(native, "_target", lambda need, design: target(need, None)):
            s.direct(SECOND, 4, "B")
        alias = selector(s, SECOND)
        unit = Selector(TARGET, "seal")
        self.assertNotEqual(alias, unit)
        restored = self.restore()
        self.assertEqual(alias, selector(restored, SECOND))
        self.check_shared(restored, unit)
        restored.release(RELEASE, 5, alias)
        self.assertEqual(unit, restored.exact(RELEASE).data)
        self.assertEqual({}, restored.outstanding(5, "P"))
        self.assertFalse(any(restored.audit().values()))
