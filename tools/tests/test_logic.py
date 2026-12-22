import unittest

from sadist_task.gh import approved_by, checks_state, label_applied_by, parse_remote
from sadist_task.status import next_actor

from .fakes import labeled

OPEN = {"state": "OPEN"}
PR = {"state": "OPEN", "isDraft": False}


class LogicTests(unittest.TestCase):
    def test_parse_remote(self):
        for url in ("https://github.com/o/r.git", "git@github.com:o/r.git", "https://github.com/o/r\n"):
            self.assertEqual(parse_remote(url), "o/r")
        self.assertIsNone(parse_remote("https://example.com/o/r"))

    def test_checks_state(self):
        ok = {"status": "COMPLETED", "conclusion": "SUCCESS"}
        self.assertEqual(checks_state({}), "none")
        self.assertEqual(checks_state({"statusCheckRollup": [ok]}), "passing")
        self.assertEqual(checks_state({"statusCheckRollup": [ok, {"status": "IN_PROGRESS"}]}), "pending")
        self.assertEqual(checks_state({"statusCheckRollup": [ok, {"status": "COMPLETED", "conclusion": "FAILURE"}]}), "failing")
        self.assertEqual(checks_state({"statusCheckRollup": [{"state": "SUCCESS"}]}), "passing")

    def test_label_applied_by_uses_latest_event(self):
        ev = [labeled("approved", "mallory"), labeled("approved", "mallory", "unlabeled"), labeled("approved", "ilyaukin")]
        self.assertEqual(label_applied_by(ev, "approved"), "ilyaukin")
        self.assertIsNone(label_applied_by(ev[:2], "approved"))
        self.assertIsNone(label_applied_by([], "approved"))

    def test_approved_by_needs_latest_review_approved_and_allowlisted(self):
        pr = {"reviews": [{"author": {"login": "A"}, "state": "APPROVED"},
                          {"author": {"login": "b"}, "state": "APPROVED"},
                          {"author": {"login": "b"}, "state": "CHANGES_REQUESTED"},
                          {"author": {"login": "c"}, "state": "APPROVED"},
                          {"author": {"login": "a"}, "state": "COMMENTED"}]}
        self.assertEqual(approved_by(pr, {"a", "b"}), ["a"])

    def test_next_actor(self):
        n = next_actor
        self.assertEqual(n(None, None, set(), False, "none", [])[0], "agent")
        self.assertEqual(n({"state": "CLOSED"}, {"state": "MERGED"}, set(), True, "none", []), ("none", "done"))
        self.assertEqual(n(OPEN, PR, {"needs-human"}, True, "passing", [])[0], "human")
        self.assertEqual(n(OPEN, None, set(), False, "none", [])[0], "agent")
        self.assertIn("approved", n(OPEN, {**PR, "isDraft": True}, set(), False, "none", [])[1])
        self.assertIn("implement", n(OPEN, {**PR, "isDraft": True}, {"approved"}, True, "none", [])[1])
        self.assertEqual(n(OPEN, PR, {"approved"}, True, "failing", [])[0], "agent")
        self.assertEqual(n(OPEN, PR, {"approved"}, True, "pending", [])[0], "none")
        self.assertIn("approve", n(OPEN, PR, {"approved"}, True, "passing", [])[1])
        self.assertIn("merge", n(OPEN, PR, {"approved"}, True, "passing", ["ilyaukin"])[1])
        # the label does not count when a non-allowlisted login applied it
        self.assertIn("approved", n(OPEN, PR, {"approved"}, False, "passing", ["ilyaukin"])[1])


if __name__ == "__main__":
    unittest.main()
