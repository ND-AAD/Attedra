"""Differential checks at committed boundaries, independent of maintenance internals.

Each prefix is reopened through a new connection. The comparison account is
rebuilt from the original test commands, never from persisted dependency data.
"""

from __future__ import annotations

from contextlib import ExitStack, nullcontext
from copy import deepcopy
import os
import unittest

from attedra_ref.chain_history import periods
from attedra_ref.design import Design, Quad, Selector
from attedra_ref.errors import WriteError
from attedra_ref.native import NativeSession
from attedra_ref.native_archive import export_archive, restore_archive
from attedra_ref.native_codec import digest

DSN = os.environ.get("ATTEDRA_DSN")


def item(name):
    return {"@ref": "item", "id": name}


def carry(scope, link):
    return {
        "carry": {
            "@carry": {
                "scope": item(scope),
                "along": link,
                "toward": "referrer",
                "pairs": [["seal", "seal", "equal"]],
            }
        }
    }


def q(name, source, tick, option=None):
    return Quad(name, f"{source}-{tick}", source, option)


def command(name, *args, **kwargs):
    return name, args, kwargs


def state(name, source, tick, values, option=None, **kwargs):
    return command("state", q(name, source, tick, option), tick, values, **kwargs)


def scope(project, name, tick=1, active=True):
    return command(
        "connection", q(name, f"register-{project}", tick), tick, project, name, active
    )


def initial():
    """Two hops to the door. Only the two receiving items are in scope."""
    return (
        scope("P", "door"),
        scope("P", "type"),
        state("mapping-1", "notes", 1, carry("P", "detail")),
        state("mapping-2", "notes", 1, carry("P", "type")),
        state("door", "schedule", 1, {"type": item("type")}),
        state("type", "catalog", 1, {"detail": item("A")}),
        state("A", "details", 1, {"seal": False}),
        state("B", "details", 1, {"seal": True}),
        state("door", "spec", 2, {"seal": True}),
    )


def intervals(history, address=("base", None), kind="chain"):
    return [
        (p["begin"]["at"], p["end"]["at"] if p["end"] else None)
        for p in history["chains"]
        if p["address"] == address and p["kind"] == kind
    ]


@unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
class MaintenanceInvariants(unittest.TestCase):
    def setUp(self):
        import psycopg
        from attedra_ref.scratch import scratch_store

        self.connect = psycopg.connect
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.fresh = lambda: self.stack.enter_context(scratch_store(DSN, native=True))
        self.dsn = self.fresh()
        self.log = []
        self.projects = ("P",)

    def verify(self, dsn=None):
        # No replay of a persisted receipt, materialized period or cache in this oracle.
        model = Design(maintain=False)
        for operation, args, kwargs in self.log:
            getattr(model, operation)(*deepcopy(args), **deepcopy(kwargs))
        result = {}
        with self.connect(dsn or self.dsn) as connection:
            session = NativeSession(connection)
            for project in self.projects:
                recorded = session.recorded_history(project)
                rebuilt = {
                    "direct": session.history(project),
                    "chains": session.chain_history(project),
                }
                expected = {
                    "direct": model.history(project),
                    "chains": periods(model, project, method="sql"),
                }
                with self.subTest(project=project, admitted=len(self.log)):
                    self.assertEqual(expected, rebuilt)
                    self.assertEqual(expected, recorded)
                    # Python considers False == 0. Also compare the typed encoding.
                    self.assertEqual(digest(expected), digest(recorded))
                result[project] = recorded
            self.assertEqual({"differences": [], "unverified": []}, session.audit())
        return result

    def commit(self, *commands):
        with self.connect(self.dsn) as connection:
            session = NativeSession(connection)
            # Exercise one-at-a-time admission as well as explicit batch writes.
            with session.batch() if len(commands) > 1 else nullcontext():
                for operation, args, kwargs in commands:
                    getattr(session, operation)(*deepcopy(args), **deepcopy(kwargs))
        self.log.extend(commands)
        return self.verify()

    def test_dormant_hops_backfill_support_replacement_and_correction(self):
        self.assertEqual([(2, None)], intervals(self.commit(*initial())["P"]))
        newer = state("type", "catalog", 10, {"detail": item("B")})
        self.assertEqual([(2, 10)], intervals(self.commit(newer)["P"]))
        # Simultaneous backfills can add both a historical end and a reopening.
        history = self.commit(
            state("type", "catalog", 4, {"detail": item("B")}),
            state("type", "catalog", 6, {"detail": item("A")}),
        )["P"]
        self.assertEqual([(2, 4), (6, 10)], intervals(history))
        # A second rule supplies the same value. Losing one rule must leave
        # the disagreement alive and replace only its supporting evidence.
        alt = q("alternate", "notes", 7)
        history = self.commit(
            state("alternate", "notes", 7, carry("P", "detail")),
            command("withdraw", q("end-rule", "notes", 8), 8, Selector(alt, "carry")),
        )["P"]
        self.assertEqual([(2, 4), (6, 10)], intervals(history))
        latest = history["chains"][-1]
        self.assertEqual([6, 7, 8], [c["at"] for c in latest["changes"]])
        # Correct a shared ground that is dormant over only part of the history.
        history = self.commit(
            command(
                "correct",
                q("correction", "clerk", 11),
                11,
                q("B", "details", 1),
                values={"seal": False},
            )
        )["P"]
        self.assertEqual([(2, None)], intervals(history))
        history = self.commit(
            command(
                "withdraw",
                q("drop", "catalog", 12),
                12,
                Selector(newer[1][0], "detail"),
            )
        )["P"]
        self.assertEqual([(2, 12)], intervals(history))
        history = self.commit(state("type", "catalog", 14, {"detail": item("A")}))["P"]
        self.assertEqual([(2, 12), (14, None)], intervals(history))

    def test_directive_drift_partial_capture_and_issued_revision(self):
        self.commit(
            *initial(),
            command("declare", q("solution", "chair", 2), 2, "P", "options"),
            state("door", "register", 2, {"finish": "oak"}),
            state("door", "schedule", 2, {"finish": "paint"}),
        )
        history = self.commit(
            state("type", "catalog", 4, {"detail": item("B")}, "solution"),
            state("door", "schedule", 4, {"finish": "oak"}, "solution"),
        )["P"]
        self.assertEqual(
            [(4, None)], intervals(history, ("option", "solution"), "chain_clearing")
        )
        directive = q("P", "minutes", 6)
        history = self.commit(command("direct", directive, 6, "solution"))["P"]
        self.assertEqual(
            [(6, None)], intervals(history, ("directed", "P"), "chain_clearing")
        )
        # This arrived after the decision, so only the apparent historical
        # completeness changes. Reconstructing by tick would alter the duty.
        self.commit(state("type", "catalog", 5, {"detail": item("A")}, "solution"))
        self.commit(state("door", "schedule", 7, {"finish": "oak"}))
        with self.connect(self.dsn) as connection:
            s = NativeSession(connection)
            self.assertTrue(s.drift(directive))
            self.assertEqual(1, len(s.outstanding(7, "P")))
            self.assertTrue(s.chain_report("P", 7)["findings"])
            self.assertFalse(s.chain_report("P", 7, "directed")["findings"])
        history = self.commit(state("type", "catalog", 9, {"detail": item("B")}))["P"]
        self.assertEqual([(2, 9)], intervals(history))
        self.assertEqual(
            [(6, 9)], intervals(history, ("directed", "P"), "chain_clearing")
        )
        self.assertFalse(
            any(p["kind"] == "duty" and p["end"] is None for p in history["direct"])
        )
        history = self.commit(state("B", "details", 12, {"seal": False}))["P"]
        self.assertEqual([(2, 9), (12, None)], intervals(history))
        with self.connect(self.dsn) as connection:
            self.assertEqual(
                "captured",
                NativeSession(connection).adoption(directive, 12)["standing"],
            )

    def test_two_project_scopes_share_library_ground(self):
        self.projects = ("P", "Q")
        rows = [state("shared", "library", 1, {"seal": False})]
        for project in self.projects:
            door = "door-" + project
            rows.extend(
                (
                    scope(project, door),
                    state("map-" + project, "notes", 1, carry(project, "detail")),
                    state(door, "schedule", 1, {"detail": item("shared")}),
                    state(door, "spec", 2, {"seal": project == "P"}),
                )
            )
        first = self.commit(*rows)
        self.assertEqual([(2, None)], intervals(first["P"]))
        self.assertEqual([], intervals(first["Q"]))
        flipped = self.commit(state("shared", "library", 8, {"seal": True}))
        self.assertEqual([(2, 8)], intervals(flipped["P"]))
        self.assertEqual([(8, None)], intervals(flipped["Q"]))
        scoped = self.commit(scope("P", "door-P", 3, False), scope("P", "door-P", 6))
        self.assertEqual([(2, 3), (6, 8)], intervals(scoped["P"]))
        self.assertEqual(flipped["Q"], scoped["Q"])
        moved = self.commit(
            command(
                "correct",
                q("fix", "clerk", 10),
                10,
                q("shared", "library", 8),
                effective=5,
            )
        )
        self.assertEqual([(2, 3)], intervals(moved["P"]))
        self.assertEqual([(5, None)], intervals(moved["Q"]))
        final = self.commit(state("shared", "library", 12, {"seal": False}))
        self.assertEqual([(2, 3), (12, None)], intervals(final["P"]))
        self.assertEqual([(5, 12)], intervals(final["Q"]))

    def test_rollback_outer_transaction_and_restore_then_continue(self):
        baseline = self.commit(*initial())
        late = q("A", "details", 9)
        with self.connect(self.dsn) as connection:
            s = NativeSession(connection)
            with self.assertRaisesRegex(WriteError, "batch_aborted"):
                with s.batch():
                    s.state(late, 9, {"seal": True})
                    with self.assertRaisesRegex(WriteError, "occupied"):
                        s.state(late, 9, {"seal": False})
            self.assertEqual(baseline, self.verify())
            with connection.transaction(force_rollback=True):
                s.state(late, 9, {"seal": True})
                self.assertEqual([(2, 9)], intervals(s.recorded_history("P")))
                # A separate connection still reads the old committed revision.
                # A full audit acquires a lock incompatible with the open writer.
                with self.connect(self.dsn) as reader:
                    visible = NativeSession(reader).recorded_history("P")
                    self.assertEqual(baseline["P"], visible)
            self.assertEqual(baseline, self.verify())
        committed = self.commit(state("A", "details", 9, {"seal": True}))
        with self.connect(self.dsn) as connection:
            archive, checksum = export_archive(connection)
        for table in archive["tables"].values():
            table.reverse()
        original, self.dsn = self.dsn, self.fresh()
        with self.connect(self.dsn) as destination:
            with self.assertRaisesRegex(WriteError, "admission_unverified"):
                restore_archive(destination, archive, trusted_sha256="0" * 64)
            restore_archive(destination, archive, trusted_sha256=checksum)
        self.assertEqual(committed, self.verify())
        # The first write after restoration must find an already displaced
        # dependency and rebuild the historical interval it previously served.
        restored = self.commit(state("type", "catalog", 6, {"detail": item("B")}))
        self.assertEqual([(2, 6)], intervals(restored["P"]))
        with self.connect(original) as connection:
            self.assertEqual(
                committed["P"], NativeSession(connection).recorded_history("P")
            )

    def test_detached_fact_later_becomes_shared_evidence(self):
        self.commit(*initial())
        quiet = self.commit(state("unused", "details", 3, {"seal": True}))
        linked = self.commit(state("type", "catalog", 4, {"detail": item("unused")}))
        self.assertEqual([(2, None)], intervals(quiet["P"]))
        self.assertEqual([(2, 4)], intervals(linked["P"]))
        changed = self.commit(state("unused", "details", 5, {"seal": False}))
        self.assertEqual([(2, 4), (5, None)], intervals(changed["P"]))
        # A different disconnected item acquires a competing direct position.
        # Direct work on this account does not require a scope connection.
        self.commit(state("standalone", "schedule", 6, {"finish": "stain"}))
        history = self.commit(state("standalone", "spec", 7, {"finish": "paint"}))["P"]
        self.assertEqual(
            [("standalone", "finish", "schedule", "spec")],
            [p["unit"] for p in history["direct"] if p["kind"] == "conflict"],
        )

    def test_future_comparison_and_repeated_retime_of_same_event(self):
        # The first comparison is in the future. No findings at the first
        # intervening boundary is insufficient reason to reuse the old tail.
        before = self.commit(
            *initial()[:-1],
            state("x", "notes", 5, {"note": "first"}),
            state("y", "notes", 8, {"note": "second"}),
            state("door", "spec", 10, {"seal": True}),
        )
        self.assertEqual([(10, None)], intervals(before["P"]))
        target = q("A", "details", 9)
        hidden = self.commit(state("A", "details", 9, {"seal": True}))
        self.assertFalse(intervals(hidden["P"]))
        self.commit(command("correct", q("c1", "editor", 11), 11, target, effective=3))
        earlier = self.commit(state("door", "spec", 4, {"seal": True}))
        self.assertFalse(intervals(earlier["P"]))
        # The old corrected date, 3, predates both the original and new dates.
        later = self.commit(
            command("correct", q("c2", "editor", 12), 12, target, effective=12)
        )
        self.assertEqual([(4, 12)], intervals(later["P"]))
        erased = self.commit(
            command("correct", q("c3", "editor", 14), 14, target, erroneous=True)
        )
        self.assertEqual([(4, None)], intervals(erased["P"]))

    def test_disconnect_by_another_issuer_has_an_exact_ending_record(self):
        self.commit(*initial())
        instruction = q("instruction", "site", 4)
        history = self.commit(
            command("connection", instruction, 4, "P", "door", False),
            state("unrelated", "clerk", 4, {"memo": "same tick"}),
        )["P"]
        self.assertEqual([(2, 4)], intervals(history))
        self.assertEqual((instruction,), history["chains"][0]["end"]["records"])
        rejoin = q("restoration", "owner", 6)
        reopened = self.commit(command("connection", rejoin, 6, "P", "door", True))["P"]
        self.assertEqual([(2, 4), (6, None)], intervals(reopened))
        self.assertEqual((rejoin,), reopened["chains"][1]["begin"]["records"])
