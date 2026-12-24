import unittest

from .fakes import REPO, WorldTestCase, plan_text
from sadist_task import plan


class PlanTests(WorldTestCase):
    def test_valid_metadata(self):
        meta, _ = plan.split(plan_text(3, 4))
        self.assertEqual(plan.validate(meta), [])

    def test_unquoted_plan_id_is_rejected(self):
        meta, _ = plan.split("---\nplan: 0001\ntitle: t\nbase: develop\nrepos:\n  r/x: {issue: 1, branch: agents/1-a}\n---\n")
        self.assertTrue(any("'plan'" in e for e in plan.validate(meta)))

    def test_missing_front_matter(self):
        self.assertEqual(plan.validate(plan.split("# no block\n")[0]), ["no front matter block"])

    def test_branch_must_match_issue(self):
        meta, _ = plan.split("---\nplan: '1'\ntitle: t\nbase: d\nrepos:\n  r/x: {issue: 2, branch: agents/1-a}\n---\n")
        self.assertTrue(any("does not match" in e for e in plan.validate(meta)))

    def test_unknown_dependency(self):
        meta, _ = plan.split("---\nplan: '1'\ntitle: t\nbase: d\nrepos:\n  r/x: {issue: 1, branch: agents/1-a, depends_on: [r/y]}\n---\n")
        self.assertTrue(any("unknown repo" in e for e in plan.validate(meta)))

    def test_set_entry_moves_previous_task_to_done(self):
        w = self.world()
        p = plan.find_plans(w.root)[0]
        plan.set_entry(p, REPO, {"issue": 5, "branch": "agents/5-x"})
        again = plan.find_plans(w.root)[0]
        self.assertEqual(again.errors, [])
        self.assertEqual(again.repos[REPO]["issue"], 5)
        self.assertEqual(again.meta["done"], [{"repo": REPO, "issue": 1, "pr": 2}])
        self.assertEqual(again.id, "0001")  # still a string with leading zeros
        self.assertTrue(again.body.startswith("\n# Plan"))

    def test_current_task_matches_branch(self):
        w = self.world(plan=plan_text(3))
        plans = plan.find_plans(w.root)
        self.assertIsNotNone(plan.current_task(plans, REPO, "agents/3-a-task"))
        self.assertIsNone(plan.current_task(plans, REPO, "develop"))

    def test_slugify(self):
        self.assertEqual(plan.slugify("Add the task command layer (Python)!"), "add-the-task-command-layer-python")
        self.assertEqual(plan.slugify("???"), "task")
        self.assertLessEqual(len(plan.slugify("x" * 100)), 40)


if __name__ == "__main__":
    unittest.main()
