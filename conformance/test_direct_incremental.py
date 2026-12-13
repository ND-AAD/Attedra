"""Direct history checkpoints must reconstruct the same periods as a full sweep."""

from copy import copy, deepcopy
import unittest
from unittest.mock import patch

from attedra_ref import design_history as history
from attedra_ref.design import Design, Quad, Selector
from attedra_ref.native_codec import pack, unpack


FAMILY = ("door", "finish", "sheet", "spec")
CLEAN = dict(differences=[], unverified=[])


def q(item, tick, source="sheet", line=None):
    return Quad(item, str(tick), source, line)


def finish(d, tick, value, source="sheet", line=None):
    return d.state(q("door", tick, source, line), tick, {"finish": value})


def declare(d, name):
    d.declare(q(name, 0, "minutes"), 0, "P", name)


class DirectCheckpoints(unittest.TestCase):
    def verify_cuts(self, d):
        """Each saved prefix is complete, can survive serialization and can be resumed."""
        snapshots, expected = history.rebuild(d, "P")
        saved = {}
        actual = history.incremental(d, "P", save=saved.__setitem__)
        self.assertEqual(list(snapshots), list(saved))
        self.assertEqual(expected, actual)
        ticks = list(saved)
        for index, tick in enumerate(ticks):
            with self.subTest(tick=tick):
                # Use the complete current correction account, clipped at the tick.
                earlier = copy(d)
                earlier._account = {k: e for k, e in d._account.items() if e.at <= tick}
                self.assertEqual(history.rebuild(earlier, "P")[1], saved[tick])
                seed = unpack(pack(saved[tick]))
                before = deepcopy(seed)
                with patch.object(history, "_frames", wraps=history._frames) as frames:
                    result = history.incremental(d, "P", start=tick + 1, seed=seed)
                self.assertEqual(ticks[index + 1:], [call.args[2] for call in frames.call_args_list])
                self.assertEqual(expected, result)
                self.assertEqual(before, seed)
        return saved

    def test_empty_account_metadata_and_append_skip_old_frames(self):
        d = Design(maintain=False)
        seen = []
        self.assertEqual((), history.incremental(d, "P", save=lambda t, rows: seen.append(t)))
        declare(d, "X")
        issue = d.issue(q("sheet", 1), 1, ("architect",))
        d.distribute(q("letter", 2), 2, issue, ("contractor",))
        d.register(q("selection", 3), 3, "P", ["X"])
        finish(d, 4, "pine")
        finish(d, 4, "oak", "spec")
        seed = history.incremental(d, "P", save=lambda t, rows: seen.append(t))
        self.assertEqual([0, 4], seen)
        self.assertIsNone(seed[0]["end"])
        finish(d, 9, "oak")
        with patch.object(history, "_frames", wraps=history._frames) as frames:
            actual = history.incremental(d, "P", start=5, seed=seed)
        frames.assert_called_once_with(d, "P", 9)
        self.assertEqual(history.rebuild(d, "P")[1], actual)
        self.assertEqual(9, actual[0]["end"]["at"])
        self.assertIsNone(seed[0]["end"])

    def test_handover_review_and_restart_from_latest_closed_episode(self):
        d = Design(maintain=False)
        declare(d, "X")
        finish(d, 1, "oak")
        finish(d, 1, "oak", "spec")
        finish(d, 2, "pine", line="X")
        ref = q("review", 3, "chair", d.work_address("P", "option", "X"))
        d.review(ref, 3, "P", FAMILY, mode="option", option="X")
        directive = d.direct(q("P", 4, "minutes"), 4, "X")
        d.cancel(q("cancel", 5), 5, directive)
        d.direct(q("P", 6, "minutes"), 6, "X")
        finish(d, 7, "pine")
        finish(d, 8, "oak")
        finish(d, 9, "steel")
        finish(d, 10, "oak")
        finish(d, 11, "pine")
        saved = self.verify_cuts(d)
        snapshots, periods = history.rebuild(d, "P")
        x = "option", "X"
        self.assertEqual((ref,), snapshots[3][x]["reviews"][FAMILY])
        self.assertFalse(snapshots[5][x]["reviews"])
        self.assertEqual(saved[2], saved[3])
        self.assertEqual("handed_over", saved[4][0]["end"]["cause"])
        self.assertIn((x, 2), next(p for p in saved[5] if p["address"] == x and p["end"] is None)["related"])
        self.assertEqual(((("base", None), 9),), periods[-1]["related"])
        self.assertEqual(CLEAN, d.transition_check("P"))

    def test_earlier_backfill_then_correction_moves_or_erases_a_boundary(self):
        d = Design(maintain=False)
        declare(d, "X")
        finish(d, 1, "oak")
        finish(d, 1, "oak", "spec")
        finish(d, 2, "pine", line="X")
        decision = d.direct(q("P", 7, "minutes"), 7, "X")
        finish(d, 10, "pine")
        old = {}
        history.incremental(d, "P", save=old.__setitem__)
        backfill = finish(d, 4, "oak", line="X")
        after_backfill = {}
        changed = history.incremental(d, "P", start=4, seed=old[2], save=after_backfill.__setitem__)
        self.assertEqual(history.rebuild(d, "P")[1], changed)
        self.assertEqual(4, changed[0]["end"]["at"])
        self.assertEqual(7, old[10][0]["end"]["at"])
        d.correct(q("change", 12), 12, decision, effective=6)
        later = {}
        moved = history.incremental(d, "P", start=6, seed=after_backfill[4], save=later.__setitem__)
        self.assertEqual([6, 10], list(later))
        self.assertEqual(history.rebuild(d, "P")[1], moved)
        d.correct(q("erase", 13), 13, backfill, erroneous=True)
        erased = history.incremental(d, "P", start=4, seed=old[2])
        self.assertEqual(history.rebuild(d, "P")[1], erased)
        self.assertEqual(6, erased[0]["end"]["at"])
        self.verify_cuts(d)
        self.assertEqual(CLEAN, d.transition_check("P"))

    def test_tied_issues_are_one_step_and_retain_uncertain_ending(self):
        d = Design(maintain=False)
        finish(d, 10, "oak")
        finish(d, 10, "steel", "spec")
        before = history.incremental(d, "P")
        a = d.state(q("door", "25-a"), 25, {"finish": "steel"})
        d.state(q("door", "25-b"), 25, {"finish": "oak"})
        finish(d, 30, "steel")
        saved = self.verify_cuts(d)
        self.assertEqual([10, 25, 30], list(saved))
        self.assertEqual((25,), saved[25][0]["uncertain"])
        self.assertEqual((25, 30), saved[30][0]["end"]["candidates"])
        self.assertIn(Selector(a, "finish"), saved[25][0]["evidence"])
        d.state(q("door", "25-c"), 25, {"finish": "pine"}, after=a)
        current = history.incremental(d, "P", start=25, seed=before)
        self.assertNotIn("uncertain", current[0])
        self.assertEqual(history.rebuild(d, "P")[1], current)

    def test_save_precedes_stop_even_at_unordered_control(self):
        d = Design(maintain=False)
        declare(d, "X")
        finish(d, 1, "pine", line="X")
        decision = d.direct(q("P", 2, "minutes"), 2, "X")
        expectation, = d.outstanding(2, "P")
        d.release(q("release", 3), 3, expectation)
        finish(d, 3, "pine")
        d.cancel(q("cancel", 4), 4, decision)
        saved = self.verify_cuts(d)
        self.assertEqual(saved[2], saved[3])
        self.assertEqual("unordered_control", history.rebuild(d, "P")[0][3]["limitation"])
        self.assertEqual([{"at": 3, "reason": "unordered_control"}], d.transition_check("P")["unverified"])
        calls = []

        def save(tick, periods):
            calls.append(("save", tick))
            self.assertEqual(saved[tick], periods)

        def stop(tick, periods):
            calls.append(("stop", tick))
            self.assertEqual(saved[tick], periods)
            return tick == 3

        with patch.object(history, "_frames", wraps=history._frames) as frames:
            prefix = history.incremental(d, "P", start=2, seed=saved[1], save=save, stop=stop)
        self.assertEqual([2, 3], [call.args[2] for call in frames.call_args_list])
        self.assertEqual([("save", 2), ("stop", 2), ("save", 3), ("stop", 3)], calls)
        self.assertEqual(saved[3], prefix)
        self.assertEqual(saved[4], history.incremental(d, "P", start=4, seed=prefix))

    def test_local_requests_and_transferred_clearing_survive_multiple_cuts(self):
        d = Design(maintain=False)
        declare(d, "X")
        finish(d, 1, "oak")
        finish(d, 1, "steel", "spec")
        request = d.request(q("door", 2), 2, "seal", fresh=True)
        issued = d.state(q("door", 3, line="X"), 3, {"finish": "steel", "seal": True})
        d.direct(q("P", 4, "minutes"), 4, "X")
        finish(d, 5, "steel")
        d.state(q("door", 6), 6, {"seal": True})
        saved = self.verify_cuts(d)
        answer, = [p for p in saved[3] if p["kind"] == "request_fulfilled"]
        self.assertEqual(request, answer["unit"])
        self.assertIn(Selector(issued, "seal"), answer["evidence"])
        clearing, directed = [p for p in saved[6] if p["kind"] == "clearing"]
        self.assertEqual("handed_over", clearing["end"]["cause"])
        self.assertEqual(5, directed["end"]["at"])
        self.assertEqual(CLEAN, d.transition_check("P"))


if __name__ == "__main__":
    unittest.main()
