"""Native profile checks against the common rules, §13 and the 0.3 draft."""

from copy import deepcopy
from decimal import Decimal
import os
import unittest
from unittest.mock import patch

import psycopg

from attedra_ref import native_archive as archive
from attedra_ref.adapter import quad
from attedra_ref.chains import as_ref
from attedra_ref.design import Field, Quad, Selector
from attedra_ref.errors import WriteError
from attedra_ref.native import NativeSession, item
from attedra_ref.native_codec import digest
from attedra_ref.scratch import scratch_store


DSN = os.environ.get("ATTEDRA_DSN")
BASE = Quad("door", "issued", "sheet", None)
DECISION = Quad("P", "decision", "owner", None)
NOTE = Quad("note", "checked", "clerk", None)
EDGE = {"@ref": "connection", "from": "P", "to": "door"}


def row(ref, values):
    return {**ref._asdict(), "values": values}


def proposal(s):
    s.declare(Quad("A", "declare", "chair", None), 0, "P", "set")
    s.state(BASE._replace(option="A"), 1, {"finish": "oak"})
    s.direct(DECISION, 2, "A")


@unittest.skipUnless(DSN, "needs disposable PostgreSQL")
class NativeReview(unittest.TestCase):
    def setUp(self):
        self.dsn = self.enterContext(scratch_store(DSN, native=True))
        self.db = self.enterContext(psycopg.connect(self.dsn))
        self.s = NativeSession(self.db)

    def reject(self, fn):
        """A refused command must leave all authoritative rows unchanged."""
        before = archive.export_archive(self.db)
        with self.assertRaises(WriteError):
            fn()
        self.assertEqual(before, archive.export_archive(self.db))

    def test_same_spelling_on_different_lines_requires_exact_reference(self):
        with self.s.batch():
            self.s.declare(Quad("A", "start", "chair", None), 0, "P", "set")
            self.s.state(BASE, 1, {"finish": True})
            self.s.state(BASE._replace(option="A"), 1, {"finish": 1})
        for line, expected in ((None, True), ("A", 1)):
            value = self.s.record(BASE._replace(option=line))["values"]["finish"]
            self.assertIs(type(expected), type(value))
            self.assertEqual(expected, value)
        bad = as_ref(Selector(BASE._replace(option="B"), "finish"))
        self.reject(lambda: self.s.insert(row(NOTE, {"citations": [[bad]]}), at=2))
        self.reject(lambda: self.s.state(BASE, 1, {"finish": 1}))

    def test_typed_and_wire_paths_reject_nonexistent_property(self):
        """§§2.4.3, 10.2.2, 13.1. A citation cannot select an absent field."""
        self.s.state(BASE, 1, {"finish": "oak"})
        missing = {"citation": as_ref(Selector(BASE, "hinge"))}
        self.reject(lambda: self.s.insert(row(NOTE, missing), at=2))
        self.reject(lambda: self.s.state(NOTE, 2, missing))

    def test_replacement_correction_cannot_introduce_dangling_reference(self):
        """§§8.3, 10.2.2. Replacement contents are subject to write validation."""
        self.s.state(BASE, 1, {"finish": "oak"})
        broken = {"evidence": [{"section": as_ref(Selector(NOTE._replace(item="missing")))}]}
        self.reject(lambda: self.s.correct(NOTE, 2, BASE, values=broken))

    def test_replacement_interns_referenced_item_like_initial_statement(self):
        """Native typed calls intern identities. Verify the table, not just the index."""
        self.s.state(BASE, 1, {"detail": item("detail-X")})
        self.s.correct(NOTE, 2, BASE, values={"detail": item("detail-Y")})
        self.assertEqual(
            item("detail-Y"), self.s.read(1)[Field("door", "sheet", "detail")][0].value
        )
        ids = self.db.execute("SELECT id FROM items WHERE id LIKE 'detail-%'").fetchall()
        self.assertCountEqual([("detail-X",), ("detail-Y",)], ids)

    def test_an_ordinary_citation_cannot_create_a_connection(self):
        """§10.2.2. Only a connect act can introduce a pair."""
        self.reject(lambda: self.s.insert(row(NOTE, {"relation": EDGE}), at=1))

    def test_disconnect_requires_an_active_pair(self):
        """§§8.6.6, 10.2.8. The new act is earlier than the known connect."""
        self.s.connection(Quad("pair", "issued", "plan", None), 4, "P", "door")
        self.reject(lambda: self.s.connection(NOTE, 2, "P", "door", False))

    def test_wire_disconnect_and_reconnect_preserve_pair_history(self):
        """The retained §§8.6.2–3 forms use @targets for both lifecycle acts."""
        self.s.state(BASE, 1, {"finish": "oak"})
        self.s.connection(Quad("pair", "issued", "plan", None), 1, "P", "door")
        for tick, action in enumerate(("disconnect", "reconnect"), 2):
            try:
                self.s.insert(
                    row(NOTE._replace(context=action), {"@action": action, "@targets": [EDGE]}),
                    at=tick,
                )
            except WriteError as exc:
                self.fail(f"valid {action} refused with {exc.code}")
        self.assertEqual([{"door"}, set(), {"door"}], [self.s.inventory("P", t) for t in (1, 2, 3)])

    def test_wire_registration_treats_members_as_a_set(self):
        """§§13.2, 13.11. Duplicates and list order have no semantic effect."""
        for line in "AB":
            self.s.declare(Quad(line, "start", "chair", None), 0, "P", line + "-set")
        ref = Quad("AB", "register", "chair", None)
        for order in ("AB", "BA", "AAB"):
            with self.subTest(order=order):
                body = {
                    "@action": "register_selection",
                    "@project": item("P"),
                    "@members": [item(line) for line in order],
                }
                try:
                    self.assertEqual(ref, self.s.insert(row(ref, body), at=1))
                except WriteError as exc:
                    self.fail(f"same selection {order} refused with {exc.code}")
        self.assertEqual(
            3,
            self.db.execute(
                "SELECT count(*) FROM assertions WHERE admission IS NOT NULL"
            ).fetchone()[0],
        )

    def test_partial_withdrawal_names_the_base_carrier_in_required_act(self):
        """§13.2, O46. Retain the option act in 'from' and the base carrier in 'target'."""
        self.s.declare(Quad("A", "start", "chair", None), 0, "P", "set")
        self.s.state(BASE, 1, {"finish": "pine"})
        local = BASE._replace(context="proposal", option="A")
        self.s.state(local, 2, {"finish": "oak"})
        carrier = Selector(local, "finish")
        act = self.s.withdraw(NOTE._replace(option="A"), 3, carrier)
        self.s.declare(
            Quad("part", "declare", "chair", None),
            4,
            "P",
            source="A",
            takes=[carrier, Selector(act)],
        )
        self.s.direct(DECISION, 5, "part")
        (entry,) = self.s.record(DECISION)["values"]["@requires"]
        self.assertEqual(as_ref(Selector(act)), entry["from"])
        self.assertEqual(
            {"kind": "withdraw", "target": as_ref(Selector(BASE, "finish"))}, entry["act"]
        )

    def test_exact_generated_expectation_can_be_released(self):
        """§13.3. The published selector must identify the same live duty."""
        proposal(self.s)
        (entry,) = self.s.record(DECISION)["values"]["@requires"]
        target = entry["expectation"]
        unit = Selector(quad(target), target["property"])
        self.assertEqual({"finish": "oak"}, self.s.record(unit.ref)["values"])
        try:
            self.s.release(NOTE, 3, unit)
        except WriteError as exc:
            self.fail(f"release of exact public expectation refused with {exc.code}")
        self.assertFalse(self.s.outstanding(3, "P"))
        self.assertEqual("released", self.s.adoption(DECISION, 3)["duties"][0][1])

    def test_generated_rule_expectation_keeps_origin_format(self):
        """Draft §§3.3, 11.1. A native rule tagged as an old extension is inert."""
        self.s.declare(Quad("A", "start", "chair", None), 0, "P", "set")
        values = {
            "constraint": {
                "@carry": {
                    "scope": item("P"),
                    "along": "detail",
                    "toward": "referrer",
                    "pairs": [["x", "y", "equal"]],
                }
            }
        }
        ref = BASE._replace(option="A")
        self.s.state(ref, 1, values)
        self.s.direct(DECISION, 2, "A")
        (target,) = self.s.record(DECISION)["values"]["@targets"]
        expected = self.s.record(quad(target))
        self.assertEqual(values, expected["values"])
        self.assertEqual("0.3.0", self.s.record(ref)["origin_format"])
        self.assertEqual("0.3.0", expected["origin_format"])

    def test_consumed_plan_cannot_remove_an_identical_recreation(self):
        """§§8.5.4–5. An identical admission hash does not renew permission."""
        self.s.state(BASE, 1, {"finish": "oak"})
        plan = self.s.plan_removal(BASE)
        self.assertFalse(plan["reasons"])
        self.s.confirm_removal(plan)
        self.s.state(BASE, 1, {"finish": "oak"})
        self.reject(lambda: self.s.confirm_removal(plan))

    def test_capture_and_receipts_survive_interrupted_restore_and_cold_retry(self):
        """Drop the disposable writer connection after SQL insertion but before commit."""
        with self.s.batch():
            proposal(self.s)
            self.s.state(BASE, 3, {"finish": "oak", "gap": Decimal("0.100000000000000000001")})
        saved, checksum = archive.export_archive(self.db)
        dsn = self.enterContext(scratch_store(DSN, native=True))
        original = archive._write

        def interrupt(connection, *args):
            original(connection, *args)
            connection.close()
            raise ConnectionAbortedError("after insertion")

        with psycopg.connect(dsn) as interrupted, patch.object(archive, "_write", interrupt):
            with self.assertRaises(WriteError) as err:
                archive.restore_archive(interrupted, saved, trusted_sha256=checksum)
            self.assertEqual("admission_unverified", err.exception.code)
            self.assertTrue(interrupted.closed)
        with psycopg.connect(dsn) as target:
            for table in ("items", "connections", "assertions"):
                self.assertEqual(0, target.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
            archive.restore_archive(target, saved, trusted_sha256=checksum)
        with psycopg.connect(dsn) as reopened:
            restored = NativeSession(reopened)
            self.assertEqual((saved, checksum), archive.export_archive(reopened))
            self.assertEqual("captured", restored.adoption(DECISION, 3)["standing"])
            self.assertEqual(self.s.recorded_history("P"), restored.recorded_history("P"))
            self.assertFalse(any(restored.audit().values()))

    def test_recovery_checks_pair_inventory_against_admitted_connect(self):
        """A checksum can faithfully cover an already inconsistent source inventory."""
        self.s.connection(NOTE, 1, "P", "door")
        self.s.state(BASE, 1, {"finish": "oak"})
        original, checksum = archive.export_archive(self.db)
        broken = deepcopy(original)
        self.assertEqual(1, len(broken["tables"]["connections"]))
        broken["tables"]["connections"].clear()
        for pin in (checksum, digest(broken)):
            with self.subTest(original_checksum=pin == checksum):
                dsn = self.enterContext(scratch_store(DSN, native=True))
                with psycopg.connect(dsn) as other:
                    with self.assertRaises(WriteError):
                        archive.restore_archive(other, broken, trusted_sha256=pin)
                    self.assertFalse(other.execute("SELECT 1 FROM assertions").fetchall())

    def test_cold_backfill_preserves_issuer_and_exact_capture(self):
        """O33, O49, O50. Backfill and wrong issuer cannot satisfy an owed revision."""
        self.s.declare(Quad("A", "start", "chair", None), 0, "P", "set")
        origin = BASE._replace(source="consultant", option="A")
        self.s.state(origin, 1, {"finish": "oak"})
        self.s.direct(DECISION, 4, "A", by={Field("door", "consultant", "finish"): "sheet"})
        with psycopg.connect(self.dsn) as fresh:
            s = NativeSession(fresh)
            s.state(BASE._replace(source="consultant"), 5, {"finish": "oak"})
            s.state(BASE._replace(context="early"), 2, {"finish": "oak"})
            self.assertTrue(s.drift(DECISION))
            self.assertEqual(1, len(s.outstanding(5, "P")))
            s.state(BASE, 6, {"finish": "oak"})
            (duty,) = s.adoption(DECISION, 6)["duties"]
            self.assertEqual(("captured", {Selector(BASE, "finish")}), duty[1:])
            self.assertFalse(any(s.audit().values()))

    def test_two_project_cold_histories_follow_independent_truth_table(self):
        """C35, C40. One shared detail, opposite requirements, 16 cold commits.

        Build expected periods directly from a tick -> boolean table. Deliberately
        exceed the dev2 checkpoint limit, backfill three dates, then erase one
        change by correction. The oracle never calls Design or the graph engine.
        """
        with self.s.batch():
            for project, required in (("P", True), ("Q", False)):
                door = "door-" + project
                self.s.connection(Quad(door, "start", "index", None), 0, project, door)
                self.s.state(Quad(door, "start", "plan", None), 0, {"detail": item("X")})
                self.s.state(Quad(door, "start", "spec", None), 0, {"seal": required})
                self.s.state(
                    Quad("map-" + project, "start", "notes", None),
                    0,
                    {
                        "mapping": {
                            "@carry": {
                                "scope": item(project),
                                "along": "detail",
                                "toward": "referrer",
                                "pairs": [["seal", "seal", "equal"]],
                            }
                        }
                    },
                )
            for i in range(16):
                self.s.state(Quad(f"detached-{i}", "start", "survey", None), 0, {"width": i})

        def issue(t):
            return Quad("X", str(t), "sheet", None)

        table = {}
        for t in (1, 2, 3, 5, 6, 7, 9, 10, 11, 12, 14, 15, 8, 4, 13, 16):
            with psycopg.connect(self.dsn) as writer:
                s = NativeSession(writer)
                if t == 16:
                    s.correct(NOTE, t, issue(4), erroneous=True)
                    del table[4]
                else:
                    table[t] = bool(t % 2)
                    s.state(issue(t), t, {"seal": table[t]})
                if hasattr(s, "last_maintenance") and t in (2, 14):
                    self.assertGreaterEqual(s.last_maintenance["isolated_skipped"], 16)
            with psycopg.connect(self.dsn) as reader:
                s = NativeSession(reader)
                for project, required in (("P", True), ("Q", False)):
                    with self.subTest(admission=t, project=project):
                        wanted = []
                        for tick, seal in sorted(table.items()):
                            opened = bool(wanted and wanted[-1][1] is None)
                            if seal != required and not opened:
                                wanted.append([tick, None])
                            if seal == required and opened:
                                wanted[-1][1] = tick
                        periods = s.recorded_history(project)["chains"]
                        actual = [
                            [p["begin"]["at"], p["end"]["at"] if p["end"] else None]
                            for p in periods
                            if p["address"] == ("base", None)
                        ]
                        self.assertEqual(wanted, actual)
                        report = s.chain_report(project, max(table), property="seal")
                        self.assertTrue(report["complete"])
                        expected = ["door-" + project] if table[max(table)] != required else []
                        self.assertEqual(expected, [f["item"] for f in report["findings"]])
                self.assertFalse(any(s.audit().values()))

    def test_ambiguous_order_survives_commit_reopen_and_restore(self):
        """C16, C39. Replaying one shared mistake can produce a clean audit."""
        from test_review_chains import ISSUES, CATALOG, q, rule

        with self.s.batch():
            self.s.connection(q("membership", "index"), 0, "P", "door")
            self.s.state(q("mapping", "notes"), 1, {"carry": rule()})
            for detail, seal in CATALOG.items():
                self.s.state(q(detail, "spec"), 1, {"seal": seal})
            self.s.state(q("door", "plan"), 1, {"detail": item("X"), "seal": False})
        with self.s.batch():
            for name, (detail, value) in ISSUES.items():
                self.s.state(q("door", "plan", name), 2, {"detail": item(detail), "seal": value})
        saved, checksum = archive.export_archive(self.db)
        destination = self.enterContext(scratch_store(DSN, native=True))
        with psycopg.connect(destination) as target:
            archive.restore_archive(target, saved, trusted_sha256=checksum)
        for label, dsn in (("reopened", self.dsn), ("restored", destination)):
            with self.subTest(account=label), psycopg.connect(dsn) as reader:
                s = NativeSession(reader)
                audit = s.audit()
                answer = s.chain_report("P", 2, property="seal")
                (story,) = s.recorded_history("P")["chains"]
                self.assertEqual(
                    ("ambiguous", None),
                    (answer["status"], story["end"]),
                    f"{label} status={answer['status']}, end={story['end']}, audit={audit}",
                )
