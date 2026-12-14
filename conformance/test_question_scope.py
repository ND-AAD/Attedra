"""Report scope is explicit even when no comparable pair exists."""

import unittest

from attedra_ref.agent import CoordinationAgent
from attedra_ref.design import Selector
from test_agent import LABELS, build, q, task


class QuestionScope(unittest.TestCase):
    def test_compound_property_report_includes_every_pair_once(self):
        agent = task("issued")
        for phrase in ("finish and acoustic seal", "acoustics and finish", "finish and seal and acoustic seal",
                       "finish, acoustic seal", "seal, finish, and acoustic seal"):
            with self.subTest(phrase=phrase):
                result = agent.ask(f"Which conflicts are there over {phrase}?")
                self.assertTrue(result["complete"])
                self.assertEqual(result["question_scope"]["properties"], ["acoustic_seal", "finish"])
                data = result["data"]
                self.assertEqual({("door-102", "finish"), ("door-105", "acoustic_seal")},
                                 {(f["item"], f["property"]) for f in data["findings"]})
                self.assertEqual(9, len(data["comparisons"]))
                self.assertEqual({"finish": 1, "acoustic_seal": 8},
                                 {p: info["comparisons"] for p, info in data["coverage"]["by_property"].items()})
                self.assertIn("9 comparisons", result["answer"])
                self.assertIn("finish-issue-1", str(result["citations"]))
                self.assertIn("issue-01", str(result["citations"]))

    def test_unknown_member_does_not_narrow_a_question(self):
        agent = task()
        for names in ("Door 101 and Door 999", "Door 999 or Door 102", "Door 102, 999",
                      "Door 101 and 999A", "Room 8 and Room 99", "Detail A and Detail Z"):
            with self.subTest(names=names):
                result = agent.ask(f"Any conflicts at {names}?")
                self.assertEqual("clarify", result["intent"])
                self.assertFalse(result["complete"])
                self.assertIn("unresolved_subject", result["warnings"])
                self.assertEqual([], result["citations"])
                self.assertNotIn("findings", result["data"])
        self.assertEqual("clarify", agent.ask("Does Door 101 or Door 105 have a conflict?")["intent"])

    def test_empty_comparison_is_distinct_from_agreement_or_a_value_lookup(self):
        agent = task()
        empty = agent.ask("Which finish conflicts affect Door 101?")
        self.assertTrue(empty["data"]["complete"])
        self.assertFalse(empty["complete"])
        self.assertEqual(["finish"], empty["question_scope"]["uncompared"])
        self.assertIn("0 comparisons", empty["answer"])
        self.assertNotIn("No disagreement found", empty["answer"])
        self.assertIn("no_comparable_evidence", empty["warnings"])
        clear = agent.ask("Does Door 101 have an acoustic conflict?")
        self.assertTrue(clear["complete"])
        self.assertEqual(1, clear["question_scope"]["comparisons"])
        self.assertIn("No disagreement found", clear["answer"])
        value = agent.ask("What is the finish of Door 101?")
        self.assertEqual("trace", value["intent"])
        self.assertTrue(value["complete"])
        self.assertIn("paint", value["answer"])

    def test_uncompared_property_keeps_the_other_finding(self):
        answer = task().ask("Does Door 105 have conflicts over finish and acoustic seal?")
        self.assertFalse(answer["complete"])
        self.assertTrue(answer["data"]["complete"])
        self.assertEqual(["finish"], answer["question_scope"]["uncompared"])
        self.assertEqual(["acoustic_seal"], [r["property"] for r in answer["data"]["findings"]])
        self.assertEqual(["door-105"], answer["question_scope"]["items"])

    def test_partial_property_lists_and_multiple_frames_need_clarification(self):
        agent = task()
        for question in ("Conflicts over finish and lumens?", "Conflicts over lumens or finish?",
                         "Which conflicts involve lumens, finish and seal?",
                         "Conflicts over finish and lumens at Door 102?",
                         "Any conflicts over lumens at Door 102?",
                         "Which finish conflicts appear in the base and directed frames?"):
            with self.subTest(question=question):
                reply = agent.ask(question)
                self.assertEqual("clarify", reply["intent"])
                self.assertFalse(reply["complete"])
                self.assertNotIn("findings", reply["data"])

    def test_withdrawn_statement_counts_as_absent_in_the_selected_scope(self):
        d = build("issued")
        original = Selector(q("door-102", "A-601", "schedule-issue-1"), "finish")
        d.withdraw(q("door-102", "A-601", "drop"), 4, original)
        agent = CoordinationAgent(d, at=4, labels=LABELS)
        reply = agent.ask("Which conflicts over finish affect Door 102?")
        scope = reply["question_scope"]
        self.assertFalse(reply["complete"])
        self.assertEqual((0, 1, 0, 0), (scope["comparisons"], scope["absent"], scope["gaps"], scope["unresolved"]))
        self.assertIn("1 absent", reply["answer"])
        self.assertEqual("withdrawn", reply["data"]["absent"][0]["reason"])
        self.assertEqual(0, agent.ask("Any finish conflicts at Door 101?")["question_scope"]["absent"])

    def test_exact_term_precedes_alias_and_subject_is_not_a_property(self):
        result = task().ask("What is the acoustic class of Room 9?")
        self.assertEqual(["acoustic_class"], result["question_scope"]["properties"])
        self.assertIn("Transfer air", result["answer"])
        self.assertIn("Room 9", result["answer"])
        agent = CoordinationAgent(build("issued"), at=3, labels={**LABELS, "finish": "Coating",
                                                                "acoustic_seal": "Coating"})
        self.assertEqual("clarify", agent.ask("Any conflicts over coating?")["intent"])

    def test_participant_scope_does_not_reveal_a_hidden_issuance(self):
        agent = task("issued", perspective="architect")
        result = agent.ask("Which conflicts are there over finish and acoustic seal?")
        self.assertIn("participant_coverage", result["warnings"])
        self.assertIn("architect", result["answer"])
        self.assertIn("tick 3", result["answer"])
        self.assertNotIn("finish-issue-1", str(result))
        self.assertFalse(result["complete"])
