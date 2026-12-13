"""Coordination checks for the dev3 delivery and selection boundaries."""
import unittest
from unittest.mock import patch

from test_agent import inspect, report, task


class CoordinationBoundaries(unittest.TestCase):
    def test_labels_and_ids_respect_both_directions(self):
        agent = task("options")
        for left, right in ("AB", "BA"):
            expected = agent.ask(f"Compare Option {left} to Option {right}")
            self.assertEqual("compare", expected["intent"])
            for a in (f"Option {left}", f"seal-{left}"):
                for b in (f"Option {right}", f"seal-{right}"):
                    with self.subTest(left=a, right=b):
                        self.assertEqual(expected, agent.ask(f"Compare {a} to {b}"))

    def test_affected_link_retained_without_other_duties_on_same_item(self):
        agent = task("partial")
        row, = report(agent, "property:acoustic_seal")["data"]["findings"]
        decision, = inspect(agent, row["handle"], "work")["data"]["decisions"]
        link, = decision["duties"]
        self.assertEqual(("door-105", "detail"), (link["field"]["item"], link["field"]["prop"]))

    def test_grant_revoked_after_menu_before_first_delivery(self):
        allowed = True
        agent = task(grant=lambda: allowed)
        original = agent.menu

        def revoke():
            nonlocal allowed
            menu = original()
            allowed = False
            return menu

        delivered = []
        with patch.object(agent, "menu", side_effect=revoke):
            result = agent.run_model("report", lambda *args: delivered.append(args))
        self.assertEqual([], delivered)
        self.assertEqual("unavailable", result["error"]["code"])
        allowed = True
        self.assertEqual("unavailable", agent.menu()["error"]["code"])
