import contextlib
import io
import json
import unittest

from sadist_task import merge, status
from sadist_task.cli import main
from sadist_task.report import Stop

from .fakes import WorldTestCase, labeled, plan_text

OK_CHECK = {"status": "COMPLETED", "conclusion": "SUCCESS"}


class MergeTests(WorldTestCase):
    def ready(self, **pr_over):
        w = self.world(branch="agents/3-a-task", plan=plan_text(3, 10))
        w.issues[3] = w._issue(3, "A task", labels=["approved"])
        w.events = [labeled("approved", "ilyaukin")]
        w.prs = [{"number": 10, "state": "OPEN", "isDraft": False, "title": "t", "body": "Closes #3",
                  "headRefName": "agents/3-a-task", "mergeStateStatus": "CLEAN",
                  "statusCheckRollup": [OK_CHECK], "closingIssuesReferences": [{"number": 3}],
                  "reviews": [{"author": {"login": "ilyaukin"}, "state": "APPROVED"}], **pr_over}]
        return w

    def refused(self, w, yes=True):
        rep = merge.merge(w.ctx, yes=yes)
        self.assertEqual(rep.exit_code, 2, rep.text())
        self.assertNotIn(["gh", "pr", "merge"], [c[:3] for c in w.mutations()])
        return rep.text()

    def test_merges_when_every_condition_holds(self):
        w = self.ready()
        rep = merge.merge(w.ctx, yes=True)
        self.assertEqual(rep.exit_code, 0, rep.text())
        self.assertEqual(w.prs[0]["state"], "MERGED")

    def test_refuses_without_yes(self):
        self.assertIn("--yes", self.refused(self.ready(), yes=False))

    def test_refuses_without_approved_label(self):
        w = self.ready()
        w.events = []
        self.assertIn("no `approved` label", self.refused(w))

    def test_refuses_label_applied_by_agent_or_stranger(self):
        for login in ("sadist-agent", "mallory"):
            w = self.ready()
            w.events = [labeled("approved", login)]
            self.assertIn("not allowlisted", self.refused(w))

    def test_refuses_failing_or_pending_checks(self):
        for roll, word in (([{"status": "COMPLETED", "conclusion": "FAILURE"}], "failing"),
                           ([{"status": "IN_PROGRESS"}], "pending")):
            self.assertIn(word, self.refused(self.ready(statusCheckRollup=roll)))

    def test_refuses_draft_and_blocked(self):
        self.assertIn("draft", self.refused(self.ready(isDraft=True)))
        self.assertIn("BLOCKED", self.refused(self.ready(mergeStateStatus="BLOCKED")))

    def test_refuses_without_human_review(self):
        self.assertIn("approving review", self.refused(self.ready(reviews=[])))
        agent = [{"author": {"login": "sadist-agent"}, "state": "APPROVED"}]
        self.assertIn("approving review", self.refused(self.ready(reviews=agent)))

    def test_outside_task_branch_stops(self):
        w = self.world()
        with self.assertRaises(Stop):
            merge.merge(w.ctx, yes=True)


class StatusTests(WorldTestCase):
    def test_status_of_a_task_with_a_draft_pr(self):
        w = self.world(branch="agents/3-a-task", plan=plan_text(3, 10))
        w.issues[3] = w._issue(3, "A task")
        w.prs = [{"number": 10, "state": "OPEN", "isDraft": True, "headRefName": "agents/3-a-task",
                  "statusCheckRollup": [], "reviews": [], "labels": []}]
        s = status.status(w.ctx)
        self.assertEqual(s["task"]["issue"], 3)
        self.assertEqual(s["next"]["actor"], "human")
        self.assertIn("approved", s["next"]["action"])
        self.assertIn("next    human", status.status_text(s))

    def test_status_off_a_task_branch(self):
        w = self.world()
        self.assertIsNone(status.status(w.ctx)["task"])

    def test_list(self):
        w = self.world()
        w.issues[3] = w._issue(3, "A task")
        w.prs = [{"number": 10, "state": "OPEN", "isDraft": True, "headRefName": "agents/3-a-task", "labels": []}]
        t = status.list_tasks(w.ctx)
        self.assertEqual([(x["issue"], x["pr"]["number"]) for x in t], [(3, 10)])
        self.assertIn("PR #10 draft", status.list_text(t))

    def test_switch_refuses_dirty_tree_and_switches_when_clean(self):
        w = self.world()
        w.issues[3] = w._issue(3, "A task")
        w.prs = [{"number": 10, "state": "OPEN", "isDraft": True, "headRefName": "agents/3-a-task", "labels": []}]
        w.remote.add("agents/3-a-task")
        w.dirty = [" M README.md"]
        with self.assertRaises(Stop):
            status.switch(w.ctx, "3")
        self.assertEqual(w.branch, "develop")
        w.dirty = []
        self.assertEqual(status.switch(w.ctx, "3"), "agents/3-a-task")
        self.assertEqual(w.branch, "agents/3-a-task")

    def test_switch_accepts_a_pull_request_number(self):
        w = self.world()
        w.prs = [{"number": 4, "state": "OPEN", "isDraft": False, "headRefName": "agents/3-a-task", "labels": []}]
        w.remote.add("agents/3-a-task")
        self.assertEqual(status.switch(w.ctx, "4"), "agents/3-a-task")

    def test_cli_merge_json_refusal(self):
        w = self.world(branch="agents/3-a-task", plan=plan_text(3, 10))
        w.issues[3] = w._issue(3, "A task")
        w.prs = [{"number": 10, "state": "OPEN", "isDraft": True, "headRefName": "agents/3-a-task",
                  "statusCheckRollup": [], "reviews": [], "labels": [], "mergeStateStatus": "CLEAN"}]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(["--json", "merge"], ctx=w.ctx)
        self.assertEqual(code, 2)
        self.assertFalse(json.loads(buf.getvalue())["ok"])


if __name__ == "__main__":
    unittest.main()
