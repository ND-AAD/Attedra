"""Connection history, materialized properties and scoped work use the same order."""

import json
import os
import unittest

import psycopg
from attedra_ref.api import Session
from attedra_ref.scratch import scratch_store
from attedra_ref.values import assertion_ref

DSN = os.environ.get("ATTEDRA_DSN")
CONNECTED = "2025-12-31Z"
TIED = "2026-01-02T09:00Z"
EDGE = {"@ref": "connection", "from": "scope", "to": "door"}
PAIR = "scope->door"


@unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
class LifecycleOrder(unittest.TestCase):
    def fixture(self):
        self.dsn = self.enterContext(scratch_store(DSN))
        self.session = Session(self.enterContext(psycopg.connect(self.dsn)))
        for name in ("door", "scope", "log", "sheet", "a", "z"):
            self.session.create_item(name, "item")
        for name, time in (("issue", "2026-01-01Z"), ("stop", TIED), ("start", TIED)):
            self.session.create_item(
                name, "event", definition={"@context": {"role": "event", "at": time}}
            )
        self.session.connect("scope", "door", CONNECTED)
        self.session.create_item(
            "expected",
            "expectation-context",
            definition={"@context": {"role": "expectation", "timing": {"type": "any"}}},
        )
        expected = ("door", "expected", "sheet")
        self.session.assert_(*expected, '{"finish":"oak"}')
        self.session.assert_(
            "log",
            "issue",
            "log",
            json.dumps({"@action": "establish", "@targets": [assertion_ref(expected)]}),
        )

    def read(self, name, cutoff=TIED, **args):
        return self.session.read(
            name, dict(args, frame={"scope": "scope", "cutoff": cutoff})
        )

    def reopen(self):
        self.session.conn.close()
        self.session = Session(self.enterContext(psycopg.connect(self.dsn)))

    def cycle(self, first, second, ordered, through_statement=False):
        disconnect = (first, "stop", "log")
        self.session.assert_(
            *disconnect,
            json.dumps(
                {"@action": "disconnect", "@targets": [EDGE], "reason": "repair"}
            ),
        )
        reconnect = {"@action": "reconnect", "@targets": [EDGE]}
        predecessor = disconnect
        if through_statement:
            predecessor = ("sheet", "stop", "log")
            self.session.assert_(
                *predecessor,
                json.dumps({"status": "checked", "@after": assertion_ref(disconnect)}),
            )
        if ordered:
            reconnect["@after"] = assertion_ref(predecessor)
        self.session.assert_(second, "start", "log", json.dumps(reconnect))

    def test_explicit_sequence_survives_renaming(self):
        for first, second in (("z", "a"), ("a", "z")):
            with self.subTest(first=first):
                self.fixture()
                self.cycle(first, second, ordered=True)
                self.reopen()
                adj = self.read("adjacency", item="scope", history=True)
                self.assertEqual(["door"], adj["outgoing"])
                self.assertEqual(
                    ["scope"], self.read("adjacency", item="door")["incoming"]
                )
                self.assertNotIn("history_ignored_acts", adj)
                self.assertEqual(
                    [
                        {"state": "active", "from": CONNECTED, "to": TIED},
                        {"state": "inactive", "from": TIED, "to": TIED},
                        {"state": "active", "from": TIED, "to": None},
                    ],
                    adj["history"][PAIR],
                )
                properties = self.read("exact", ref=PAIR)
                self.assertEqual(properties["properties"], properties["derived"])
                self.assertEqual(
                    dict(
                        connected_at=CONNECTED,
                        disconnected=False,
                        disconnected_at=TIED,
                        reconnected_at=TIED,
                        disconnect_reason="repair",
                    ),
                    properties["properties"],
                )
                self.assertEqual(1, self.read("what_remains")["counts"]["expectation"])

    def test_transitive_sequence_through_statement_after_reopen(self):
        self.fixture()
        self.cycle("z", "a", ordered=True, through_statement=True)
        self.reopen()
        self.assertEqual(["door"], self.read("adjacency", item="scope")["outgoing"])
        exact = self.read("exact", ref=PAIR)
        self.assertEqual(exact["properties"], exact["derived"])
        self.assertFalse(exact["properties"]["disconnected"])
        self.assertEqual(1, self.read("what_remains")["counts"]["expectation"])

    def test_unspecified_order_preserves_possible_work_and_names_both_acts(self):
        for first, second in (("z", "a"), ("a", "z")):
            with self.subTest(first=first):
                self.fixture()
                self.cycle(first, second, ordered=False)
                self.reopen()
                evidence = sorted([f"{first}|stop|log", f"{second}|start|log"])
                adj = self.read("adjacency", item="scope", history=True)
                self.assertEqual({PAIR: evidence}, adj["ambiguous"])
                self.assertNotIn(PAIR, adj["history"])
                self.assertNotIn("history_ignored_acts", adj)
                exact = self.read("exact", ref=PAIR)
                self.assertEqual(exact["properties"], exact["derived"])
                self.assertIsNone(exact["properties"]["disconnected"])
                self.assertEqual(evidence, exact["properties"]["ambiguous"])
                work = self.read("what_remains")
                self.assertEqual(["door"], work["ambiguous_scope"]["items"])
                self.assertEqual(
                    {PAIR: evidence}, work["ambiguous_scope"]["connections"]
                )
                self.assertEqual(
                    ["door|expected|sheet#finish"],
                    [e["unit"] for e in work["ambiguous"]],
                )
                self.assertEqual(1, len(self.read("open_work")["ambiguous"]))
                self.assertEqual(
                    1, self.read("what_remains", "2026-01-01Z")["counts"]["expectation"]
                )

    def test_uncertain_scope_leaves_normalization_unsettled(self):
        self.fixture()
        self.session.assert_(
            "scope",
            "issue",
            "log",
            json.dumps(
                {
                    "@action": "reinterpret",
                    "@targets": [{"@ref": "item", "id": "scope"}],
                    "@interpretation": {"name": "fixture-fire-rating", "version": "1"},
                    "@party": {"@ref": "item", "id": "log"},
                    "@basis": [{"@ref": "artifact", "id": "minutes", "edition": "1"}],
                }
            ),
        )
        self.cycle("z", "a", ordered=False)
        self.reopen()
        result = self.session.read(
            "what_remains", {"frame": {"scope": "door", "cutoff": TIED}}
        )
        self.assertEqual(
            {"ambiguous": ["scope|issue|log"]}, result["frame"]["normalization"]
        )

    def test_alternative_active_path_settles_scope(self):
        self.fixture()
        self.cycle("z", "a", ordered=False)
        self.session.connect("door", "sheet", CONNECTED)
        self.assertEqual(
            ["door", "sheet"], self.read("what_remains")["ambiguous_scope"]["items"]
        )
        self.session.connect("scope", "sheet", CONNECTED)
        self.session.connect("sheet", "door", CONNECTED)
        work = self.read("what_remains")
        self.assertNotIn("ambiguous_scope", work)
        self.assertEqual(1, work["counts"]["expectation"])
        self.assertEqual([], work["ambiguous"])
