"""Corrections without a known order must agree across reads and recorded transitions."""

from contextlib import contextmanager
import itertools
import json
import os
import unittest


DSN = os.getenv("ATTEDRA_DSN")
EVIDENCE = ("door", "e2", "sheet")
EXPECTATION = ("door", "required", "sheet")


def ref(triple):
    return {"@ref": "assertion", "item": triple[0], "context": triple[1], "source": triple[2]}


def correction(target, replacement=None):
    values = {"@action": "correct", "@targets": [ref(target)], "@outcome": "erroneous"}
    if replacement is not None:
        values.update({"@outcome": "replace", "@corrected": replacement})
    return values


@contextmanager
def project(*extras, eligibility=False):
    import psycopg
    from attedra_ref.api import Session
    from attedra_ref.scratch import scratch_store

    with scratch_store(DSN) as dsn, psycopg.connect(dsn) as conn:
        session = Session(conn)
        for name in ("door", "project", "sheet", "log", "a", "z", "next", *extras):
            session.create_item(name, "item")
        for day in range(1, 6):
            session.create_item(f"e{day}", "event", definition={
                "@context": {"role": "event", "at": f"2026-01-0{day}T09:00Z"}})
        session.connect("project", "door", "2025-12-31Z")
        session.create_item("required", "expectation-context", definition={
            "@context": {"role": "expectation", "timing": {"type": "any"}}})

        def put(triple, values):
            session.assert_(*triple, json.dumps(values))

        def read(name, **args):
            args.setdefault("frame", {"scope": "project", "cutoff": "2026-01-07Z"})
            # Every read must agree on reopening, including recorded listing reads.
            with psycopg.connect(dsn) as reopened:
                return Session(reopened).read(name, args)

        expectation = EXPECTATION
        if eligibility:
            session.create_item("eligible", "eligibility", definition={"@eligibility": True})
            party = {"@ref": "item", "id": "log"}
            put(("eligible", "e1", "log"), {"@eligible": {"party": party}})
            put(("sheet", "e2", "sheet"), {"@producer": party})
            expectation = ("door", "required", "eligible")
        put(expectation, {"finish": "oak"})
        put(("log", "e1", "log"), {"@action": "establish", "@targets": [ref(expectation)]})
        put(EVIDENCE, {"finish": "oak" if eligibility else "pine"})
        yield put, read


def standing(read):
    return read("expectation", ref="|".join(EXPECTATION))["properties"]["finish"]


@unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
class CorrectionTies(unittest.TestCase):
    def test_replacement_and_absence_under_renaming_and_import_order(self):
        for replacement, first in itertools.product(("a", "z"), repeat=2):
            with self.subTest(replacement=replacement, first=first), project() as (put, read):
                for name in sorted(("a", "z"), key=lambda n: n != first):
                    put((name, "e3", "log"), correction(EVIDENCE, {"finish": "oak"} if name == replacement else None))
                exact = read("exact", ref="|".join(EVIDENCE))
                self.assertEqual(exact["values"], {"finish": "pine"})
                self.assertEqual(exact["corrections_ambiguous"], ["a|e3|log", "z|e3|log"])
                self.assertNotIn("applicable_correction", exact)
                self.assertNotIn("corrected_values", exact)
                pos = read("source_position", subject="door", source="sheet")["properties"]["finish"]
                self.assertEqual(pos["classification"], "ambiguous")
                self.assertCountEqual(pos["candidates"], [
                    {"classification": "never_asserted"},
                    {"classification": "asserted", "value": "oak", "origin": "door|e2|sheet"}])
                result = standing(read)
                self.assertEqual(result["standing"], "ambiguous")
                self.assertCountEqual([c["standing"] for c in result["candidates"]], ["outstanding", "fulfilled"])
                end = result["periods"][0]["end"]
                self.assertEqual(end["records"], exact["corrections_ambiguous"])
                self.assertCountEqual([c and c["cause"] for c in end["ambiguous"]], [None, "fulfillment"])
                self.assertEqual(read("open_work")["ambiguous"][0]["ambiguous"], ["finish"])
                work = read("what_remains")
                self.assertEqual(work["counts"]["expectation"], 0)
                self.assertEqual([w["unit"] for w in work["ambiguous"]], ["door|required|sheet#finish"])
                self.assertEqual(read("transition_check")["differences"], [])
                put(("next", "e4", "log"), correction(EVIDENCE, {"finish": "oak"}))
                self.assertEqual(standing(read)["standing"], "fulfilled")
                self.assertFalse(read("what_remains")["ambiguous"])
                self.assertEqual(read("transition_check")["differences"], [])

    def test_different_properties_carry_forward_and_keep_withdrawals(self):
        with project() as (put, read):
            put(("door", "e1", "sheet"), {"finish": "paint"})
            put(("a", "e3", "log"), correction(EVIDENCE, {"finish": "oak"}))
            put(("z", "e3", "log"), correction(EVIDENCE, {"width": 36}))
            pos = read("source_position", subject="door", source="sheet")["properties"]
            self.assertCountEqual([c["value"] for c in pos["finish"]["candidates"]], ["oak", "paint"])
            self.assertEqual(pos["width"]["classification"], "ambiguous")
            self.assertEqual(standing(read)["standing"], "ambiguous")
            put(("next", "e4", "log"), {"@action": "withdraw", "@targets": [ref(EVIDENCE)]})
            pos = read("source_position", subject="door", source="sheet")["properties"]
            self.assertCountEqual([c["classification"] for c in pos["finish"]["candidates"]], ["asserted", "withdrawn"])
            self.assertEqual(read("transition_check")["differences"], [])

    def test_common_fulfillment_survives_a_tie_in_another_property(self):
        with project() as (put, read):
            for name, width in (("a", 36), ("z", 38)):
                put((name, "e3", "log"), correction(EVIDENCE, {"finish": "oak", "width": width}))
            self.assertEqual(standing(read)["standing"], "fulfilled")
            self.assertEqual(standing(read)["periods"][0]["end"]["cause"], "fulfillment")
            pos = read("resolved_view", subject="door")["properties"]
            self.assertEqual(pos["width"]["sheet"]["classification"], "ambiguous")
            self.assertEqual(pos["finish"]["sheet"]["value"], "oak")
            self.assertFalse(read("what_remains")["ambiguous"])
            self.assertEqual(read("transition_check")["differences"], [])

    def test_qualification_depends_on_tied_criteria_or_issuer(self):
        party = {"@ref": "item", "id": "log"}
        for target, values in [(("eligible", "e1", "log"), {"@eligible": {"party": party}}),
                               (("sheet", "e2", "sheet"), {"@producer": party})]:
            with self.subTest(target=target), project(eligibility=True) as (put, read):
                put(("a", "e3", "log"), correction(target, values))
                put(("z", "e3", "log"), correction(target))
                result = read("expectation", ref="door|required|eligible")["properties"]["finish"]
                self.assertEqual(result["standing"], "ambiguous")
                self.assertEqual(result["periods"][0]["end"]["records"], ["a|e3|log", "z|e3|log"])
                self.assertEqual(read("what_remains")["ambiguous"][0]["unit"], "door|required|eligible#finish")
                self.assertEqual(read("transition_check")["differences"], [])

    def test_agreed_absence_is_not_ambiguous_work(self):
        with project() as (put, read):
            for name in ("a", "z"):
                put((name, "e3", "log"), correction(EVIDENCE))
            self.assertFalse(read("exact", ref="|".join(EVIDENCE))["in_corrected_account"])
            self.assertEqual(standing(read)["standing"], "outstanding")
            self.assertEqual(read("what_remains")["counts"]["expectation"], 1)
            self.assertEqual(read("transition_check")["differences"], [])

    def test_correction_payloads_converge_before_comparing_evidence(self):
        names = [f"change-{n}" for n in range(14)]
        with project(*names) as (put, read):
            targets = [EVIDENCE]
            for name in names:
                values = {"finish": "oak" if name == names[-1] else name}
                for target in targets:
                    values = correction(target, values)
                targets.append((name, "e3", "log"))
                put(targets[-1], values)
            for target in reversed(targets[:-1]):
                values = values["@corrected"]
                self.assertEqual(read("exact", ref="|".join(target))["corrected_values"], values)
            self.assertEqual(standing(read)["standing"], "fulfilled")
            self.assertEqual(read("transition_check")["differences"], [])
