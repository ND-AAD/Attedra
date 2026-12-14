"""Qualification changes in public Session writes and removal plans (§§3.3.2, 7.6.9, 8.5.2)."""

import json
import os
import unittest

import psycopg

from attedra_ref.api import Session
from attedra_ref.errors import WriteError
from attedra_ref.scratch import scratch_store

DSN = os.environ.get("ATTEDRA_DSN")
CRITERIA = ("eligible", "day1", "rulebook")
ISSUER = ("sheet", "day4", "sheet")
EVIDENCE = ("door", "day4", "sheet")
EXPECTATION = ("door", "required", "eligible")


def item(name):
    return {"@ref": "item", "id": name}


def ref(triple):
    subject, context, source = triple
    return {"@ref": "assertion", "item": subject, "context": context, "source": source}


def replace(target, values):
    return {"@action": "correct", "@targets": [ref(target)], "@outcome": "replace", "@corrected": values}


@unittest.skipUnless(DSN, "requires a disposable PostgreSQL database")
class QualificationChanges(unittest.TestCase):
    def setUp(self):
        self.dsn = self.enterContext(scratch_store(DSN))
        self.s = Session(self.enterContext(psycopg.connect(self.dsn)))
        for name in ("door", "scope", "sheet", "log", "rulebook", "architect", "consultant", "change", "revision"):
            self.s.create_item(name, "item")
        for day in range(1, 7):
            context = {"role": "event", "at": f"2026-01-0{day}T09:00Z"}
            self.s.create_item(f"day{day}", "event", definition={"@context": context})
        self.s.connect("scope", "door", "2025-12-31Z")
        self.s.create_item("eligible", "eligibility", definition={"@eligibility": True})
        self.s.create_item("required", "expectation-context", definition={
            "@context": {"role": "expectation", "timing": {"type": "any"}},
        })
        self.put(CRITERIA, {"@eligible": {"party": item("architect")}})
        self.put(EXPECTATION, {"finish": "oak"})
        self.put(("log", "day2", "log"), {"@action": "establish", "@targets": [ref(EXPECTATION)]})
        self.put(ISSUER, {"@producer": item("architect")})

    def put(self, triple, values):
        return self.s.assert_(*triple, json.dumps(values))

    def check_work(self, standing):
        frame = {"scope": "scope", "cutoff": "2026-01-07Z"}
        with psycopg.connect(self.dsn) as fresh:
            s = Session(fresh)
            result = s.read("expectation", {"frame": frame, "ref": "|".join(EXPECTATION)})
            prop = result["properties"]["finish"]
            self.assertEqual(standing, prop["standing"])
            counts = s.read("what_remains", {"frame": frame})["counts"]
            self.assertEqual(int(standing == "outstanding"), counts["expectation"])
            self.assertEqual([], s.read("transition_check", {"frame": frame})["differences"])
            return prop

    def test_backfilled_withdrawal_reopens_work(self):
        self.put(EVIDENCE, {"finish": "oak"})
        self.check_work("fulfilled")
        self.put(("change", "day3", "log"), {"@action": "withdraw", "@targets": [ref(CRITERIA)]})
        self.check_work("outstanding")

    def test_criteria_correction_reopens_work(self):
        self.put(EVIDENCE, {"finish": "oak"})
        self.check_work("fulfilled")
        self.put(("change", "day5", "log"), replace(CRITERIA, {"@eligible": {"party": item("consultant")}}))
        self.check_work("outstanding")

    def test_retargeting_withdrawal_updates_both_the_old_and_new_criteria(self):
        self.s.create_item("other", "eligibility", definition={"@eligibility": True})
        other = ("other", "day1", "log")
        self.put(other, {"@eligible": {"party": item("consultant")}})
        self.put(EVIDENCE, {"finish": "oak"})
        withdrawal = ("change", "day3", "log")
        self.put(withdrawal, {"@action": "withdraw", "@targets": [ref(CRITERIA)]})
        self.check_work("outstanding")
        self.put(("revision", "day5", "log"), replace(withdrawal, {"@action": "withdraw", "@targets": [ref(other)]}))
        self.check_work("fulfilled")
        self.put(("revision", "day6", "log"), replace(withdrawal, {"@action": "withdraw", "@targets": [ref(CRITERIA)]}))
        self.check_work("outstanding")

    def test_issuer_correction_reopens_work_and_its_reversal_closes_it(self):
        self.put(EVIDENCE, {"finish": "oak"})
        self.check_work("fulfilled")
        change = ("change", "day5", "log")
        self.put(change, replace(ISSUER, {"@producer": item("consultant")}))
        self.check_work("outstanding")
        self.put(("revision", "day6", "log"), {"@action": "correct", "@targets": [ref(change)], "@outcome": "erroneous"})
        self.check_work("fulfilled")

    def assert_protected(self, target):
        with psycopg.connect(self.dsn) as fresh:
            plan = Session(fresh).plan_removal("|".join(target))
        self.assertEqual("refused", plan["status"])
        self.assertIn("|".join(EXPECTATION), plan["dependents"])

    def test_wrong_value_protects_qualification_and_invalidates_earlier_plan(self):
        initial = self.s.plan_removal("|".join(CRITERIA))
        self.assertEqual("planned", initial["status"])
        self.put(EVIDENCE, {"finish": "pine"})
        self.check_work("outstanding")
        self.assert_protected(CRITERIA)
        self.assert_protected(ISSUER)
        with self.assertRaises(WriteError) as error:
            self.s.confirm_removal(initial["plan"])
        self.assertEqual("plan_stale", error.exception.code)
        self.assertEqual("planned", self.s.plan_removal("|".join(EVIDENCE))["status"])

    def test_changed_exclusion_reason_protects_correction_and_criteria(self):
        self.put(EVIDENCE, {"finish": "pine"})
        change = ("change", "day5", "log")
        self.put(change, replace(ISSUER, {"@producer": item("consultant")}))
        prop = self.check_work("outstanding")
        self.assertEqual("producer", prop["unqualified"][0]["unmet"])
        self.assert_protected(CRITERIA)
        self.assert_protected(change)

    def test_protects_applicable_rule_even_when_prior_wording_matches(self):
        latest = ("eligible", "day3", "rulebook")
        self.put(latest, {"@eligible": {"party": item("architect")}})
        self.put(EVIDENCE, {"finish": "pine"})
        self.assert_protected(latest)
        self.assertEqual("planned", self.s.plan_removal("|".join(CRITERIA))["status"])

    def test_qualification_changed_only_in_one_past_participant_view(self):
        self.put(("eligible", "day3", "rulebook"), {"@eligible": {"party": item("consultant")}})
        self.put(EVIDENCE, {"finish": "pine"})
        # The first criteria were superseded before the only evidence occurred.
        self.assertEqual("planned", self.s.plan_removal("|".join(CRITERIA))["status"])
        # The architect saw only the first criteria on day 4 and received the amendment on day 5.
        distribution = ("rulebook", "day1", "rulebook")
        self.put(distribution, {"@distribution": [item("architect")]})
        self.put(("rulebook", "day5", "rulebook"), {"@distribution": [item("architect")], "@issuance": item("day3")})
        self.assert_protected(CRITERIA)
        self.assert_protected(distribution)
