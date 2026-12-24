import json
import unittest

from sadist_task import plan, preflight
from sadist_task.cli import main

from .fakes import REPO, WorldTestCase, plan_text


def statuses(rep):
    return {c.name: c.status for c in rep.checks}


class PreflightTests(WorldTestCase):
    def test_check_mode_reports_and_changes_nothing(self):
        w = self.world()
        rep = preflight.run(w.ctx)
        self.assertEqual(w.mutations(), [])
        self.assertEqual(statuses(rep)["labels"], "missing")
        self.assertEqual(statuses(rep)["task"], "missing")
        self.assertEqual(rep.exit_code, 1)

    def test_auth_failure_stops_before_anything_else(self):
        w = self.world()
        w.gh_ok = False
        rep = preflight.run(w.ctx, reconcile=True, plan_id="0001", title="x")
        self.assertEqual(rep.exit_code, 2)
        self.assertEqual(w.mutations(), [])

    def test_reconcile_starts_a_task_in_order(self):
        w = self.world()
        rep = preflight.run(w.ctx, reconcile=True, plan_id="0001", title="Add the thing")
        self.assertEqual(rep.exit_code, 0, rep.text())
        kinds = [tuple(c[:3]) for c in w.mutations()]
        self.assertEqual([k for k in kinds if k[1] == "label"], [("gh", "label", "create")] * 3)
        order = [k[:2] for k in kinds]
        self.assertLess(order.index(("gh", "label")), order.index(("gh", "issue")))
        self.assertEqual(kinds[-2:], [("gh", "issue", "create"), ("gh", "issue", "develop")])
        self.assertEqual(w.branch, "agents/2-add-the-thing")
        p = plan.find_plans(w.root)[0]
        self.assertEqual(p.errors, [])
        self.assertEqual(p.repos[REPO], {"issue": 2, "branch": "agents/2-add-the-thing"})
        self.assertEqual(p.meta["done"], [{"repo": REPO, "issue": 1, "pr": 2}])

    def test_second_reconcile_changes_nothing(self):
        w = self.world()
        preflight.run(w.ctx, reconcile=True, plan_id="0001", title="Add the thing")
        before = len(w.mutations())
        rep = preflight.run(w.ctx, reconcile=True)
        self.assertEqual(len(w.mutations()), before)
        self.assertEqual(rep.exit_code, 0, rep.text())

    def test_starting_requires_plan_and_title(self):
        w = self.world()
        rep = preflight.run(w.ctx, reconcile=True)
        self.assertEqual(rep.exit_code, 2)
        self.assertEqual([c for c in w.mutations() if c[:3] != ["gh", "label", "create"]], [])

    def test_unfinished_previous_task_blocks_a_new_one(self):
        w = self.world()
        w.issues[1]["state"] = "OPEN"
        rep = preflight.run(w.ctx, reconcile=True, plan_id="0001", title="x")
        self.assertEqual(rep.exit_code, 2)
        self.assertNotIn(["gh", "issue", "create"], [c[:3] for c in w.mutations()])

    def test_unknown_agents_branch_stops(self):
        w = self.world(branch="agents/9-orphan")
        self.assertEqual(preflight.run(w.ctx).exit_code, 2)

    def test_closed_issue_is_a_contradiction_not_repaired(self):
        w = self.world(branch="agents/3-a-task", plan=plan_text(3))
        w.issues[3] = w._issue(3, "T", "CLOSED")
        w.labels = {"approved", "needs-human", "agent:working"}
        rep = preflight.run(w.ctx, reconcile=True)
        self.assertEqual(rep.exit_code, 2)
        self.assertEqual(w.mutations(), [])

    def _task(self, **kw):
        w = self.world(branch="agents/3-a-task", plan=plan_text(3))
        w.issues[3] = w._issue(3, "A task")
        w.remote.add("agents/3-a-task")
        w.labels = {"approved", "needs-human", "agent:working"}
        w.__dict__.update(kw)
        return w

    def test_no_pr_without_commits(self):
        w = self._task()
        rep = preflight.run(w.ctx, reconcile=True)
        self.assertEqual(rep.exit_code, 0)
        self.assertEqual(w.mutations(), [])

    def test_reconcile_opens_draft_pr_and_records_number(self):
        w = self._task(ahead=2)
        self.assertEqual(preflight.run(w.ctx).exit_code, 1)  # check mode: missing, no changes
        self.assertEqual(w.mutations(), [])
        rep = preflight.run(w.ctx, reconcile=True)
        self.assertEqual(rep.exit_code, 0, rep.text())
        self.assertEqual(len(w.prs), 1)
        self.assertTrue(w.prs[0]["isDraft"])
        self.assertIn("Closes #3", w.prs[0]["body"])
        self.assertEqual(plan.find_plans(w.root)[0].repos[REPO]["pr"], w.prs[0]["number"])
        before = len(w.mutations())
        self.assertEqual(preflight.run(w.ctx, reconcile=True).exit_code, 0)
        self.assertEqual(len(w.mutations()), before)

    def test_merged_pr_is_not_reopened(self):
        w = self._task(ahead=3)
        preflight.run(w.ctx, reconcile=True)
        w.prs[0]["state"] = "MERGED"
        before = len(w.mutations())
        rep = preflight.run(w.ctx, reconcile=True)
        self.assertEqual(rep.exit_code, 0, rep.text())
        self.assertEqual(len(w.prs), 1)
        self.assertEqual(len(w.mutations()), before)

    def test_metadata_pr_mismatch_stops(self):
        w = self._task(ahead=1)
        preflight.run(w.ctx, reconcile=True)
        p = plan.find_plans(w.root)[0]
        meta = dict(p.meta)
        meta["repos"] = {REPO: {**p.repos[REPO], "pr": 99}}
        plan.write_meta(p, meta)
        self.assertEqual(preflight.run(w.ctx, reconcile=True).exit_code, 2)

    def test_pr_without_closing_reference_is_filled_in_on_reconcile(self):
        w = self._task(ahead=1)
        preflight.run(w.ctx, reconcile=True)
        w.prs[0]["closingIssuesReferences"] = []
        self.assertEqual(preflight.run(w.ctx).exit_code, 1)
        self.assertEqual(preflight.run(w.ctx, reconcile=True).exit_code, 0)
        self.assertIn("Closes #3", w.prs[0]["body"])


class CliTests(WorldTestCase):
    def test_json_output_and_exit_code(self):
        import contextlib, io
        w = self.world()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = main(["--json", "preflight"], ctx=w.ctx)
        data = json.loads(buf.getvalue())
        self.assertEqual(code, 1)
        self.assertEqual(data["exit_code"], 1)
        self.assertFalse(data["ok"])

    def test_pr_command_outside_task_branch_stops(self):
        import contextlib, io
        w = self.world()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["pr"], ctx=w.ctx), 2)


if __name__ == "__main__":
    unittest.main()
