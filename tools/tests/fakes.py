"""A stateful fake of git + gh, enough for the task commands."""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sadist_task.gh import Ctx  # noqa: E402
from sadist_task.runner import CommandError, Result  # noqa: E402

REPO = "my-handicapped-pet/sadist-planner"
MUTATING = (("gh", "issue", "create"), ("gh", "issue", "develop"), ("gh", "label", "create"),
            ("gh", "pr", "create"), ("gh", "pr", "edit"), ("gh", "pr", "ready"), ("gh", "pr", "merge"),
            ("git", "push"), ("git", "commit"), ("git", "add"), ("git", "switch"))
LABELS_YML = """- {name: approved, color: 0e8a16, description: a}
- {name: needs-human, color: d93f0b, description: b}
- {name: agent:working, color: fbca04, description: c}
"""
ALLOWLIST = "version: 1\nagent_login: sadist-agent\nallowed_logins: [ilyaukin, sadist-agent]\n"


def plan_text(issue: int | None = None, pr: int | None = None, title: str = "A task") -> str:
    entry = ""
    if issue:
        entry = f"repos:\n  {REPO}:\n    issue: {issue}\n    branch: agents/{issue}-a-task\n"
        entry += f"    pr: {pr}\n" if pr else ""
    else:
        entry = f"repos:\n  {REPO}:\n    issue: 1\n    branch: agents/1-old\n    pr: 2\n"
    return f"---\nplan: '0001'\ntitle: {title}\nbase: develop\n{entry}---\n\n# Plan\n"


class World:
    def __init__(self, branch: str = "develop", plan: str | None = None):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        (self.root / ".junie/plans").mkdir(parents=True)
        (self.root / ".github").mkdir()
        (self.root / "AGENTS.md").write_text("# a\n")
        (self.root / ".github/labels.yml").write_text(LABELS_YML)
        (self.root / ".junie/plans/0001-Plan.md").write_text(plan or plan_text())
        self.branch = branch
        self.dirty: list[str] = []
        self.ahead = 0
        self.remote = {"develop"}
        self.labels: set[str] = set()
        self.issues: dict[int, dict] = {1: self._issue(1, "Old", "CLOSED")}
        self.prs: list[dict] = []
        self.events: list[dict] = []
        self.calls: list[list[str]] = []
        self.gh_ok = True
        self.ctx = Ctx(self.root, self, REPO)

    @staticmethod
    def _issue(n, title, state="OPEN", labels=()):
        return {"number": n, "title": title, "state": state, "url": f"u/{n}",
                "labels": [{"name": l} for l in labels]}

    def mutations(self) -> list[list[str]]:
        return [c for c in self.calls if any(tuple(c[:len(m)]) == m for m in MUTATING)]

    def plan_file(self) -> str:
        return (self.root / ".junie/plans/0001-Plan.md").read_text()

    # --- Runner interface ---
    def run(self, argv, check=True, input=None):
        self.calls.append(list(argv))
        res = self._dispatch(list(argv), input)
        if isinstance(res, str):
            res = Result(0, res)
        if check and res.code != 0:
            raise CommandError(argv, res)
        return res

    def _dispatch(self, a, inp):
        if a[0] == "git":
            return self._git(a[1:])
        if a[0] == "gh":
            return self._gh(a[1:], inp)
        raise AssertionError(f"unexpected command {a}")

    def _git(self, a):
        if a[:2] == ["rev-parse", "--show-toplevel"]:
            return str(self.root)
        if a[:2] == ["branch", "--show-current"]:
            return self.branch + "\n"
        if a[0] == "config":
            return {"user.name": "sadist-agent", "user.email": "a@b"}[a[1]]
        if a[:2] == ["status", "--short"]:
            return "\n".join(self.dirty)
        if a[0] == "symbolic-ref":
            return "origin/develop"
        if a[0] == "fetch":
            return ""
        if a[0] == "show":
            return ALLOWLIST
        if a[0] == "rev-list":
            return f"{self.ahead}\n"
        if a[0] == "ls-remote":
            pat = a[-1]
            hits = [b for b in self.remote if re.fullmatch(pat.replace("*", ".*"), b)]
            return "".join(f"sha\trefs/heads/{b}\n" for b in hits)
        if a[0] == "push":
            self.remote.add(self.branch if a[-1] == "origin" or a[1] == "-u" else a[-1])
            return ""
        if a[0] in ("add", "commit"):
            return ""
        if a[0] == "rev-parse":
            return Result(1) if a[-1] != "refs/heads/" + self.branch else ""
        if a[0] == "switch":
            self.branch = a[-1] if a[1] != "-c" else a[2]
            return ""
        raise AssertionError(f"unexpected git {a}")

    def _gh(self, a, inp):
        if a[0] == "--version":
            return "gh 2\n"
        if a[:2] == ["auth", "status"]:
            return Result(0 if self.gh_ok else 1)
        if a[:2] == ["label", "list"]:
            return json.dumps([{"name": n} for n in self.labels])
        if a[:2] == ["label", "create"]:
            self.labels.add(a[2])
            return ""
        if a[:2] == ["issue", "view"]:
            n = int(a[2])
            return json.dumps(self.issues[n]) if n in self.issues else Result(1, "", "not found")
        if a[:2] == ["issue", "create"]:
            n = max(self.issues) + 1
            self.issues[n] = self._issue(n, a[a.index("--title") + 1])
            return f"https://github.com/{REPO}/issues/{n}\n"
        if a[:2] == ["issue", "develop"]:
            name = a[a.index("--name") + 1]
            self.remote.add(name)
            self.branch = name
            return ""
        if a[:2] == ["issue", "list"]:
            return json.dumps([i for i in self.issues.values() if i["state"] == "OPEN"])
        if a[:2] == ["pr", "list"] and "--head" in a:
            head = a[a.index("--head") + 1]
            return json.dumps([p for p in self.prs if p["headRefName"] == head])
        if a[:2] == ["pr", "list"]:
            return json.dumps([p for p in self.prs if p["state"] == "OPEN"])
        if a[:2] == ["pr", "view"]:
            return json.dumps(next(p for p in self.prs if p["number"] == int(a[2])))
        if a[:2] == ["pr", "create"]:
            n = 10 + len(self.prs)
            closes = [int(x) for x in re.findall(r"Closes #(\d+)", inp or "")]
            self.prs.append({"number": n, "state": "OPEN", "isDraft": "--draft" in a,
                             "title": a[a.index("--title") + 1], "body": inp,
                             "headRefName": a[a.index("--head") + 1], "reviewDecision": "",
                             "mergeStateStatus": "CLEAN", "statusCheckRollup": [], "reviews": [],
                             "closingIssuesReferences": [{"number": c} for c in closes], "labels": []})
            return f"https://github.com/{REPO}/pull/{n}\n"
        if a[:2] == ["pr", "edit"]:
            p = next(p for p in self.prs if p["number"] == int(a[2]))
            p["body"] = inp
            p["closingIssuesReferences"] = [{"number": int(c)} for c in re.findall(r"Closes #(\d+)", inp or "")]
            return ""
        if a[:2] == ["pr", "ready"]:
            next(p for p in self.prs if p["number"] == int(a[2]))["isDraft"] = False
            return ""
        if a[:2] == ["pr", "merge"]:
            next(p for p in self.prs if p["number"] == int(a[2]))["state"] = "MERGED"
            return ""
        if a[0] == "api" and "timeline" in a[1]:
            return json.dumps([self.events])
        raise AssertionError(f"unexpected gh {a}")


def labeled(name, login, event="labeled"):
    return {"event": event, "label": {"name": name}, "actor": {"login": login}}


import unittest  # noqa: E402


class WorldTestCase(unittest.TestCase):
    def world(self, **kw) -> World:
        w = World(**kw)
        self.addCleanup(w.dir.cleanup)
        return w
