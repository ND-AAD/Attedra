"""Independent coordination checks against AGENT.md, using synthetic project data."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from attedra_ref.agent import CoordinationAgent
from attedra_ref.agent_drafts import ReviewInbox
from attedra_ref.agent_issuance import ProposalHost
from attedra_ref.design import Design, Selector
from attedra_ref.errors import WriteError

from conformance.test_agent import inspect, proposal, q, report, simulate, task
from examples.coordination import LABELS, STAGES, build, item, populate


class CoordinationReview(unittest.TestCase):
    def test_cutoff_reconstruction_matches_each_original_stage(self):
        final = build("revised")
        for stage, tick in STAGES.items():
            original = task(stage)
            later = CoordinationAgent(final, at=tick, labels=LABELS)
            for question in ("report", "work", "What did the architect know?"):
                with self.subTest(stage=stage, question=question):
                    self.assertEqual(original.ask(question), later.ask(question))

    def test_distribution_changes_visibility_at_transmittal_only(self):
        design = build("revised")
        for party, tick, visible in (
            ("owner", 6, True),
            ("architect", 6, False),
            ("architect", 7, True),
        ):
            with self.subTest(party=party, tick=tick):
                agent = CoordinationAgent(design, at=tick, perspective=party)
                result = report(agent, "property:finish")
                self.assertIn("participant_coverage", result["warnings"])
                self.assertEqual(int(visible), result["data"]["counts"]["findings"])
                self.assertEqual(visible, "finish-issue-1" in str(agent.ask("report")))
                self.assertEqual("unsupported", agent.ask("Which option is best?")["error"]["code"])

    def test_equal_best_options_require_a_human_choice(self):
        design = build("options")
        design.declare(q("other"), 4, "P", "seals")
        design.state(q("door-105", "A-601", "study-c", "other"), 5, {"detail": item("detail-B")})
        result = CoordinationAgent(design, at=5).ask("Which option is best?")
        self.assertTrue(result["complete"])
        self.assertEqual(3, len(result["data"]["alternatives"]))
        self.assertIsNone(result["data"]["selected"])
        self.assertNotIn("review", result["data"])

    # AG12. Two option identifiers share one label.
    def test_duplicate_option_label_requires_clarification(self):
        agent = CoordinationAgent(
            build("options"), at=5, labels={"seal-A": "Scheme", "seal-B": "Scheme"}
        )
        result = agent.ask("Prepare Scheme")
        self.assertEqual("clarify", result["intent"])
        self.assertNotIn("review", result["data"])

    # Comparing by ID sorts by label position, reversing B to A.
    def test_comparison_order_is_identical_for_ids_and_labels(self):
        agent = task("options")
        labels = agent.ask("Compare Option B to Option A")
        ids = agent.ask("Compare seal-B to seal-A")
        self.assertEqual(["door-106"], [x["item"] for x in labels["data"]["introduced"]])
        self.assertEqual(labels["frames"], ids["frames"])
        self.assertEqual(labels["data"], ids["data"])

    # A joined menu key silently selects a different preview.
    def test_combination_cannot_change_the_case_for_an_unrelated_singleton(self):
        design = build("options")
        line = "seal-B+colour"
        design.declare(q("colour"), 4, "P", "colours")
        design.declare(q(line), 4, "P", "hardware")
        design.state(q("door-105", "H-1", "study-c", line), 5, {"hardware_set": item("HW-4")})
        # This singleton changes hardware only. It cannot clear a seal finding.
        labels = {**LABELS, line: "Scheme C"}
        single = CoordinationAgent(design, at=5, labels=labels).ask("Prepare Scheme C")
        self.assertNotIn("review", single["data"])
        combined = CoordinationAgent(design, at=5, labels=labels, previews=[["seal-B", "colour"]])
        result = combined.ask("Prepare Scheme C")
        self.assertNotIn("review", result["data"])
        self.assertEqual(single["frames"], result["frames"])

    # AG10. An entry currently receives project-wide duties.
    def test_entry_work_omits_unrelated_decisions_but_project_work_keeps_them(self):
        agent = task("partial")
        data = report(agent, "property:finish")["data"]
        (entry,) = data["findings"]
        self.assertEqual("door-102", entry["item"])
        global_work = inspect(agent, data["work"], "work")["data"]
        self.assertEqual(
            {"door-105"},
            {
                d["field"]["item"]
                for decision in global_work["decisions"]
                for d in decision["duties"]
            },
        )
        self.assertEqual([], inspect(agent, entry["handle"], "work")["data"]["decisions"])

    def test_assumption_bound_to_original_frame_and_task(self):
        agent = task("options")
        trial = simulate(agent, proposal(agent))["data"]
        menu = agent.menu()["frames"]
        args = dict(
            left=menu["base"],
            right=menu["base"],
            mode="projected",
            assumptions=[trial["assumption"]],
            cursor=None,
        )
        replay = agent.call("compare", args)
        for key in ("submitted", "projected"):
            self.assertEqual(trial[key], replay["data"][key])
        changed = agent.call("compare", dict(args, right=menu["preview:seal-A"]))
        self.assertEqual("stale_assumption", changed["error"]["code"])
        other = task("options")
        frame = other.menu()["frames"]["base"]
        foreign = other.call("compare", dict(args, left=frame, right=frame))
        self.assertEqual("unavailable", foreign["error"]["code"])

    def test_proposal_rejects_unrelated_proof_or_target_without_changing_account(self):
        agent = task("options")
        before = agent.ask("report")
        acoustic = proposal(agent)
        finish = proposal(agent, focus="property:finish", target="door-102", value='"oak"')
        for field in ("basis", "target"):
            with self.subTest(field=field):
                mixed = {**acoustic, field: finish[field]}
                self.assertEqual("unavailable", simulate(agent, mixed)["error"]["code"])
        self.assertEqual(before, agent.ask("report"))

    def test_budget_reset_preserves_snapshot_and_rejects_extra_fields(self):
        agent = task()
        menu = agent.menu()
        args = dict(frame=menu["frames"]["base"], focus=None, cursor=None)
        for i in range(8):
            bad = agent.call("report", dict(args, unexpected=i))
            self.assertEqual("invalid_input", bad["error"]["code"])
        self.assertEqual("budget_exhausted", agent.call("report", args)["error"]["code"])
        agent.begin_turn()
        self.assertEqual(menu["snapshot"], agent.call("report", args)["snapshot"])

    def test_oversized_unicode_proof_round_trips_across_turns(self):
        design = Design(maintain=False)
        design.connection(q("scope", "register"), 1, "P", "opening")
        value = "🪟É" * 11000
        design.state(q("opening", "a"), 1, {"memo": value})
        design.state(q("opening", "b"), 1, {"memo": "other"})
        agent = CoordinationAgent(design)
        summary = report(agent)
        (entry,) = summary["data"]["findings"]
        params = dict(
            snapshot=summary["snapshot"], entry=entry["handle"], part="proof", cursor=None
        )
        chunks = []
        offset = 0
        page = agent.call("inspect", params)
        count = page["pages"]
        self.assertGreater(count, 1)
        for number in range(1, count + 1):
            if number > 1:
                agent.begin_turn()
                self.assertTrue(page["next"])
                page = agent.call("inspect", dict(params, cursor=page["next"]))
            self.assertEqual(
                (number, count, params["snapshot"]), (page["page"], page["pages"], page["snapshot"])
            )
            self.assertFalse(page["complete"])
            self.assertIn("partial_delivery", page["warnings"])
            data = page["data"]
            self.assertEqual((0, offset), (data["start"], data["offset"]))
            chunks.append(data["json_chunk"])
            offset += len(chunks[-1])
        self.assertIsNone(page["next"])
        proof = json.loads("".join(chunks))
        self.assertCountEqual([value, "other"], [s["value"] for s in proof["finding"]["sides"]])

    def test_excerpt_exact_unicode_range_and_hash(self):
        text = "🪟\nDécor\nPrivate notes"
        ref = Selector(q("detail-A", "A-501", "issue-01"), "acoustic_seal")
        locator = dict(
            text=text,
            artifact="A-501",
            edition="01",
            extraction_version="v2",
            start=2,
            end=7,
            quote="Décor",
            sha256=hashlib.sha256(text.encode()).hexdigest(),
        )
        for change in ({}, {"sha256": "0" * 64}, {"start": 3}):
            with self.subTest(change=change):
                agent = task(excerpts={ref: {**locator, **change}})
                args = dict(
                    snapshot=agent.menu()["snapshot"],
                    citations=[proposal(agent)["target"]],
                    part="excerpt",
                    cursor=None,
                )
                result = agent.call("evidence", args)
                if change:
                    self.assertEqual("evidence_changed", result["error"]["code"])
                else:
                    (record,) = result["data"]["records"]
                    self.assertTrue(record["untrusted"])
                    self.assertEqual("Décor", record["locator"]["quote"])
                self.assertNotIn("Private notes", str(result))

    def test_local_handoff_rechecks_basis_before_commit(self):
        design = build("options")
        agent = CoordinationAgent(design, at=5, labels=LABELS)
        review = agent.ask("Prepare Option B")["data"]["review"]

        def reissue(step):
            if step == "before_commit":
                design.state(q("detail-A", "A-501", "reissue"), 6, {"acoustic_seal": False})

        with tempfile.TemporaryDirectory() as directory:
            inbox = ReviewInbox(Path(directory) / "review.db")
            with self.assertRaisesRegex(WriteError, "stale_basis"):
                inbox.handoff(
                    agent, "draft", review["handle"], review["digest"], checkpoint=reissue
                )
            self.assertIsNone(inbox.receipt("draft", review["digest"]))

    # AG14. A denied menu is passed alongside the prior transcript.
    def test_revocation_between_tool_and_model_suppresses_transcript(self):
        granted = True
        agent = task(grant=lambda: granted)
        original = agent.call
        deliveries = []

        def revoke_after_tool(name, arguments):
            nonlocal granted
            result = original(name, arguments)
            granted = False
            return result

        def model(question, menu, tools, calls):
            deliveries.append(len(calls))
            if calls:
                return {"select": "first"}
            return dict(
                call_id="first",
                name="report",
                arguments=dict(frame=menu["frames"]["base"], focus=None, cursor=None),
            )

        with patch.object(agent, "call", side_effect=revoke_after_tool):
            response = agent.run_model("report", model)
        self.assertEqual("unavailable", response["error"]["code"])
        self.assertNotIn("data", response)
        self.assertEqual([0], deliveries)


@unittest.skipUnless(os.environ.get("ATTEDRA_DSN"), "requires a disposable PostgreSQL database")
class ProposalReview(unittest.TestCase):
    def setUp(self):
        import psycopg
        from attedra_ref.native import NativeSession
        from attedra_ref.scratch import scratch_store

        stack = ExitStack()
        self.addCleanup(stack.close)
        dsn = os.environ["ATTEDRA_DSN"]
        store = stack.enter_context(scratch_store(dsn, native=True))
        app = stack.enter_context(scratch_store(dsn, native=True))
        with psycopg.connect(app) as connection:
            schema = connection.execute("SELECT current_schema()").fetchone()[0]
        self.session = NativeSession(stack.enter_context(psycopg.connect(store)))
        with self.session.batch():
            populate(self.session, "issued")
        self.host = ProposalHost(self.session, "reviewer", lambda *args: True, schema=schema)
        self.host.install()
        self.now = 0
        self.original = self.new_review()
        self.host.decide(*self.original, approve=True)

    def new_review(self):
        agent = CoordinationAgent(
            self.session.snapshot(), at=3, labels=LABELS, clock=lambda: self.now, ttl=1
        )
        review = agent.ask("Change Detail A")["data"]["simulation"]["review"]
        return agent, "draft", review["handle"], review["digest"]

    def test_expired_task_cannot_consume_approval(self):
        self.now = 1
        with self.assertRaisesRegex(WriteError, "expired_snapshot"):
            self.host.issue(*self.original)
        self.assertIsNone(self.host.receipt("P", "draft", self.original[-1]))

    # AG14. Recreating the same bytes bypasses the original task expiry.
    def test_new_task_cannot_revive_expired_approval(self):
        self.now = 2
        reopened = self.new_review()
        self.assertNotEqual(self.original[2], reopened[2])
        with self.assertRaises(WriteError):
            self.host.issue(*reopened)
        self.assertIsNone(self.host.receipt("P", "draft", self.original[-1]))
