import tempfile
import unittest
from pathlib import Path

from sadist_task import validate

from .fakes import ALLOWLIST, LABELS_YML, plan_text

_TOOLS = "\n".join(f"          {t}: {{description: d, cmd: x}}" for t in validate.TASK_TOOLS)
_TS = f"    toolsets:\n      - type: script\n        shell:\n{_TOOLS}\n"
AGENTS = f"""version: 16
agents:
  planner:
    model: m
    description: d
    instruction_file: planner-agent.md
{_TS}  coder:
    model: m
    description: d
    instruction_file: coder-agent.md
{_TS}"""
WORKFLOW = "name: x\non: [pull_request]\npermissions:\n  contents: read\njobs:\n  t:\n    runs-on: ubuntu-latest\n    steps: []\n"


class ValidateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write(".junie/plans/0001-Plan.md", plan_text(3))
        self.write(".github/labels.yml", LABELS_YML)
        self.write(".github/agent-access.yml", ALLOWLIST.replace(", sadist-agent", ""))
        self.write(".agents/sadist.yaml", AGENTS)
        self.write(".agents/planner-agent.md", "x")
        self.write(".agents/coder-agent.md", "x")
        self.write(".github/workflows/validate.yml", WORKFLOW)

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def problems(self):
        rep = validate.run(self.root)
        return {c.name: c.detail for c in rep.checks if c.status == "stop"}

    def test_a_good_tree_is_clean(self):
        self.assertEqual(self.problems(), {})

    def test_plan_without_metadata(self):
        self.write(".junie/plans/0002-New.md", "# no front matter\n")
        self.assertIn("plan 0002-New.md", self.problems())

    def test_plan_id_must_match_file_name(self):
        self.write(".junie/plans/0007-X.md", plan_text(3))
        self.assertIn("file name prefix", self.problems()["plan 0007-X.md"])

    def test_bad_labels(self):
        self.write(".github/labels.yml", "- {name: approved, color: green}\n")
        self.assertIn(".github/labels.yml", self.problems())

    def test_agent_must_not_be_allowlisted(self):
        self.write(".github/agent-access.yml", ALLOWLIST)  # lists sadist-agent too
        self.assertIn("must not be allowlisted", self.problems()[".github/agent-access.yml"])

    def test_empty_allowlist(self):
        self.write(".github/agent-access.yml", "version: 1\nagent_login: a\nallowed_logins: []\n")
        self.assertIn(".github/agent-access.yml", self.problems())

    def test_agent_config_needs_both_agents_and_instruction_files(self):
        (self.root / ".agents/coder-agent.md").unlink()
        self.assertIn("coder-agent.md not found", self.problems()[".agents/sadist.yaml"])
        self.write(".agents/sadist.yaml", "version: 16\nagents:\n  planner: {model: m}\n")
        self.assertIn("coder is missing", self.problems()[".agents/sadist.yaml"])

    def test_missing_task_tool_is_reported(self):
        self.write(".agents/sadist.yaml", AGENTS.replace("task_merge:", "other:"))
        self.assertIn("tool task_merge is missing", self.problems()[".agents/sadist.yaml"])

    def test_undeclared_tool_argument_is_reported(self):
        bad = AGENTS.replace("task_label: {description: d, cmd: x}", 'task_label: {description: d, cmd: "echo $name"}')
        self.write(".agents/sadist.yaml", bad)
        self.assertIn("uses $name but does not declare", self.problems()[".agents/sadist.yaml"])

    def test_invalid_yaml_is_reported_not_raised(self):
        self.write(".github/labels.yml", "- name: [unclosed\n")
        self.assertIn("not valid YAML", self.problems()[".github/labels.yml"])

    def test_workflow_checks(self):
        self.write(".github/workflows/bad.yml", "name: x\njobs: {}\n")
        detail = self.problems()[".github/workflows/bad.yml"]
        self.assertIn("no `on` triggers", detail)
        self.assertIn("no jobs", detail)
        self.assertIn("permissions", detail)

    def test_untrusted_text_in_a_run_script_is_rejected(self):
        bad = WORKFLOW.replace("steps: []", 'steps:\n      - run: echo "${{ github.event.comment.body }}"')
        self.write(".github/workflows/bad.yml", bad)
        self.assertIn("interpolated into a run script", self.problems()[".github/workflows/bad.yml"])
        ok = WORKFLOW.replace("steps: []", 'steps:\n      - run: echo "$B"\n        env:\n          B: ${{ github.event.comment.body }}')
        self.write(".github/workflows/bad.yml", ok)
        self.assertNotIn(".github/workflows/bad.yml", self.problems())

    def test_other_yaml_files_must_parse(self):
        self.write(".github/ISSUE_TEMPLATE/x.yml", "a: [\n")
        self.assertIn(".github/ISSUE_TEMPLATE/x.yml", self.problems())


if __name__ == "__main__":
    unittest.main()
