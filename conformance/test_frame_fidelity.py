"""Base Session regressions for frame resolution, scoped listings and exact reads."""

import os
import unittest

from attedra_ref.account import Account
from attedra_ref.api import Session
from attedra_ref.model import Item
from attedra_ref.store import RecordSet
from attedra_ref.values import assertion_ref, item_ref, to_json_text
from attedra_ref.view import resolve_frame


BEFORE = "2026-05-13Z"
DAY = "2026-05-14Z"
NOON = "2026-05-14T12:00Z"
AFTER = "2026-05-15Z"
DOOR = "door|day|sheet"
EDGE = {"@ref": "connection", "from": "scope", "to": "door"}
DSN = os.environ.get("ATTEDRA_DSN")


def milestone():
    return {"@context": {"role": "milestone", "stage": "A", "ordinal": 1,
                         "schedule": item_ref("schedule")}}


class FrameResolution(unittest.TestCase):
    def test_only_bare_record_selects_full_record(self):
        acc = Account(RecordSet())
        for value in (None, "record"):
            self.assertIsNone(resolve_frame(acc, {"perspective": value}).perspective)
        frame = resolve_frame(acc, {"perspective": item_ref("record")})
        self.assertEqual("record", frame.perspective)
        self.assertEqual("record", resolve_frame(acc, frame.echo()).perspective)

    def test_reference_selects_a_milestone_even_when_its_id_is_a_literal(self):
        for name in (DAY, "now"):
            with self.subTest(name=name):
                acc = Account(RecordSet(items={
                    "schedule": Item("schedule", "schedule", None, {}),
                    name: Item(name, "milestone", None, milestone()),
                }))
                self.assertIsNotNone(resolve_frame(acc, {"cutoff": name}).cutoff)
                frame = resolve_frame(acc, {"cutoff": item_ref(name)})
                self.assertEqual("planned_milestone", frame.limitation["limitation"])
                self.assertIsNone(frame.cutoff)


@unittest.skipUnless(DSN, "requires disposable PostgreSQL")
class FrameFidelity(unittest.TestCase):
    def setUp(self):
        import psycopg
        from attedra_ref.scratch import scratch_store

        self.dsn = self.enterContext(scratch_store(DSN))
        self.s = Session(self.enterContext(psycopg.connect(self.dsn)))
        for name in ("door", "other", "sheet", "recipient", "record", "scope", "log",
                     "producer", "a", "z", "schedule"):
            self.s.create_item(name, "item")
        for name, at in (("early", BEFORE), ("day", DAY), ("late", AFTER)):
            self.s.create_item(name, "event", definition={"@context": {"role": "event", "at": at}})
        self.put("door", "day", "sheet", {"finish": "paint"})

    def put(self, item, context, source, values):
        return self.s.assert_(item, context, source, to_json_text(values))["ref"]

    def read(self, name, cutoff=DAY, *, scope=("door",), perspective="record", **args):
        frame = dict(cutoff=cutoff, scope=list(scope) if isinstance(scope, tuple) else scope,
                     perspective=perspective)
        return self.s.read(name, dict(args, frame=frame))

    def test_participant_named_record_only_receives_distributed_evidence(self):
        def position(p):
            return self.read("source_position", source="sheet", subject="door", perspective=p)

        self.assertEqual("paint", position("record")["properties"]["finish"]["value"])
        p = item_ref("record")
        result = position(p)
        self.assertEqual(p, result["frame"]["perspective"])
        self.assertEqual([DOOR], result["excluded"])
        self.assertEqual("never_asserted", result["properties"]["finish"]["classification"])
        self.put("sheet", "day", "sheet", {"@distribution": [p]})
        self.assertEqual("paint", position(p)["properties"]["finish"]["value"])
        self.assertEqual([DOOR], position("recipient")["excluded"])

    def test_typed_date_milestone_resolves_publication_and_preserves_literal(self):
        self.s.create_item(DAY, "milestone", definition=milestone())
        args = dict(subject="door", source="sheet")
        result = self.read("source_position", item_ref(DAY), **args)
        self.assertEqual("planned_milestone", result["limitation"])
        self.assertEqual(DAY, result["milestone"])
        self.put(DAY, DAY, "log", {"@published": BEFORE, "@distribution": []})
        published = self.read("source_position", item_ref(DAY), **args)
        self.assertEqual(BEFORE, published["frame"]["cutoff"])
        self.assertEqual(item_ref(DAY), published["frame"]["cutoff_input"])
        self.assertEqual("never_asserted", published["properties"]["finish"]["classification"])
        self.assertEqual("paint", self.read("source_position", DAY, **args)["properties"]["finish"]["value"])
        exact = self.read("exact", item_ref(DAY), ref=DOOR)
        self.assertEqual(BEFORE, exact["frame"]["cutoff"])
        self.assertEqual("paint", exact["values"]["finish"])

    def test_day_only_evidence_before_during_and_after(self):
        self.put("sheet", "day", "sheet", {"@distribution": [item_ref("recipient")],
                                            "@producer": item_ref("producer")})
        for cutoff, definite, uncertain in ((BEFORE, [], []), (NOON, [], [DOOR]),
                                             (DAY, [DOOR], []), (AFTER, [DOOR], [])):
            with self.subTest(cutoff=cutoff):
                for match in ({"source": "sheet"}, {"party": "producer"}):
                    result = self.read("by_party", cutoff, **match)
                    self.assertEqual(definite, result["statements"])
                    self.assertEqual(definite, [r["record"] for r in result["details"]])
                    self.assertEqual(uncertain, result.get("ambiguous", []))
                delivery = self.read("distributed_to", cutoff, participant="recipient")
                self.assertEqual(definite, delivery["records"])
                self.assertEqual(uncertain, delivery.get("ambiguous", []))

    def test_later_delivery_must_reach_recipient_and_frame_participant(self):
        self.put("other", "early", "sheet", {"finish": "oak"})
        self.put("sheet", "day", "log", {"@distribution": [item_ref("recipient")],
                                           "@issuance": item_ref("early")})
        args = dict(scope=["other"], participant="recipient")
        ref = "other|early|sheet"
        self.assertEqual([ref], self.read("distributed_to", NOON, **args)["ambiguous"])
        self.assertEqual([ref], self.read("distributed_to", DAY, **args)["records"])
        hidden = self.read("distributed_to", DAY, perspective=item_ref("record"), **args)
        self.assertEqual([], hidden["records"])
        self.assertIn(ref, hidden["excluded"])

    def test_scoped_party_follows_targets_and_their_corrections(self):
        self.put("other", "day", "sheet", {"finish": "oak"})
        for target, act in (("door", "a"), ("other", "z")):
            self.put(act, "day", "log", {"@action": "withdraw",
                                         "@targets": [assertion_ref((target, "day", "sheet"))]})
        self.put("log", "late", "log", {
            "@action": "correct", "@outcome": "replace",
            "@targets": [assertion_ref(("a", "day", "log"))],
            "@corrected": {"@action": "withdraw", "@targets": [assertion_ref(("door", "day", "sheet"))]},
        })
        self.assertEqual([DOOR], self.read("by_party", source="sheet")["statements"])
        unclear = self.read("by_party", NOON, source="log")
        self.assertEqual(["a|day|log"], unclear["ambiguous"])
        self.assertEqual(["a|day|log", "log|late|log"], self.read("by_party", AFTER, source="log")["acts"])
        self.assertEqual([], self.read("by_party", AFTER, scope=[], source="log")["acts"])

    def test_scope_is_evaluated_at_cutoff_even_for_a_shared_issuer(self):
        self.s.connect("scope", "door", BEFORE)
        self.put("other", "day", "sheet", {"finish": "oak"})
        self.put("sheet", "day", "sheet", {"@producer": item_ref("producer")})
        self.put("a", "late", "log", {"@action": "disconnect", "@targets": [EDGE]})
        for match in ({"source": "sheet"}, {"party": "producer"}):
            with self.subTest(match=match):
                self.assertEqual([DOOR], self.read("by_party", DAY, scope="scope", **match)["statements"])
                self.assertEqual([], self.read("by_party", AFTER, scope="scope", **match)["statements"])
        self.put("z", "late", "log", {"@action": "reconnect", "@targets": [EDGE]})
        uncertain = self.read("by_party", AFTER, scope="scope", party="producer")
        self.assertEqual([], uncertain["statements"])
        self.assertEqual([DOOR], uncertain["ambiguous"])
        self.assertEqual(["door"], uncertain["ambiguous_scope"]["items"])

    def test_exact_item_dependents_corrections_and_ties_survive_reopening(self):
        import psycopg

        self.s.connect("scope", "door", BEFORE)
        self.s.create_item("index", "item", definition={"children": [[item_ref("door")]]})
        for name in ("z", "a"):
            self.put(name, "day", "log", {"@action": "correct", "@outcome": "replace",
                                            "@targets": [item_ref("door")],
                                            "@corrected": {"kind": "item", "label": name, "definition": {}}})
            with psycopg.connect(self.dsn) as conn:
                s = Session(conn)
                result = s.read("exact", {"ref": "door"})
                self.assertEqual(s.plan_removal("door")["dependents"], result["dependents"])
                self.assertTrue({DOOR, "scope->door", "index", "z|day|log"} <= set(result["dependents"]))
                self.assertIsNone(result["label"])
                if name == "z":
                    self.assertEqual("z|day|log", result["applicable_correction"])
                    self.assertEqual(name, result["corrected"]["label"])
                else:
                    self.assertEqual(["a|day|log", "z|day|log"], result["corrections_ambiguous"])
                    self.assertNotIn("corrected", result)
                    self.assertNotIn("applicable_correction", result)

    def test_exact_connection_distinguishes_direction(self):
        self.s.connect("scope", "door", BEFORE)
        self.s.connect("door", "scope", BEFORE)
        self.s.create_item("index", "item", definition={"edge": EDGE})
        self.put("z", "day", "log", {"@action": "correct", "@outcome": "replace",
                                       "@targets": [EDGE], "@corrected": {"connected_at": DAY}})
        result = self.read("exact", ref="scope->door")
        self.assertEqual(["index", "z|day|log"], result["dependents"])
        self.assertEqual("z|day|log", result["applicable_correction"])
        self.assertEqual([], self.read("exact", ref="door->scope")["dependents"])
