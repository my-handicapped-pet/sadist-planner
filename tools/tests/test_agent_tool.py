import os
import unittest
from pathlib import Path

from sadist_task import agent_tool
from sadist_task.report import Stop


def argv(tool, **env):
    files: list[str] = []
    try:
        return agent_tool.argv_for(tool, env, files), [Path(f).read_text() for f in files]
    finally:
        for f in files:
            os.unlink(f)


class AgentToolTests(unittest.TestCase):
    def test_reconcile_options_only_when_given(self):
        self.assertEqual(argv("preflight_reconcile")[0], ["preflight", "--reconcile"])
        got, _ = argv("preflight_reconcile", plan="0001", title=" New thing ", issue="#8")
        self.assertEqual(got, ["preflight", "--reconcile", "--plan", "0001", "--title", "New thing", "--issue", "8"])

    def test_text_goes_through_files_not_the_command_line(self):
        nasty = "x'; rm -rf / #\n$(whoami) `id`"
        got, texts = argv("comment", body=nasty, needs_human="true", issue="3")
        self.assertEqual(got[0:2], ["comment", "--body-file"])
        self.assertNotIn(nasty, got)
        self.assertEqual(texts, [nasty + "\n"])
        self.assertEqual(got[3:], ["--needs-human", "--issue", "3"])

    def test_pr_flags(self):
        self.assertEqual(argv("pr")[0], ["pr"])
        got, texts = argv("pr", summary="## S\ntext", ready="TRUE")
        self.assertEqual((got[0], got[1], got[-1]), ("pr", "--summary-file", "--ready"))
        self.assertEqual(texts, ["## S\ntext\n"])
        self.assertNotIn("--ready", argv("pr", ready="yes")[0])

    def test_non_numeric_issue_is_rejected(self):
        for tool, env in (("comment", {"body": "b"}), ("label", {"op": "add", "name": "needs-human"}),
                          ("preflight_reconcile", {})):
            with self.assertRaises(Stop):
                argv(tool, **env, issue="3; echo PWNED")

    def test_missing_required_values(self):
        with self.assertRaises(Stop):
            argv("comment", body="  ")
        with self.assertRaises(Stop):
            argv("label", op="toggle", name="needs-human")
        with self.assertRaises(Stop):
            argv("label", op="add")

    def test_label_argv(self):
        self.assertEqual(argv("label", op="add", name="agent:working")[0], ["label", "add", "agent:working"])


if __name__ == "__main__":
    unittest.main()
