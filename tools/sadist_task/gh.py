"""All GitHub and Git calls go through here (and through Runner)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .runner import Runner

PR_FIELDS = ("number,state,isDraft,title,body,url,headRefName,reviewDecision,"
             "mergeStateStatus,statusCheckRollup,reviews,closingIssuesReferences,labels")


def parse_remote(url: str) -> str | None:
    m = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?\s*$", url.strip())
    return m.group(1) if m else None


@dataclass
class Ctx:
    root: Path
    run: Runner
    repo: str

    # ---- git -------------------------------------------------------
    def git(self, *args: str, check: bool = True):
        return self.run.run(["git", *args], check=check)

    def branch(self) -> str:
        return self.git("branch", "--show-current").out.strip()

    def dirty(self) -> list[str]:
        return [l for l in self.git("status", "--short").out.splitlines() if l.strip()]

    def commits_ahead(self, base: str, branch: str) -> int:
        r = self.git("rev-list", "--count", f"origin/{base}..{branch}", check=False)
        return int(r.out.strip() or 0) if r.code == 0 else 0

    def remote_branch_exists(self, branch: str) -> bool:
        return bool(self.git("ls-remote", "--heads", "origin", branch).out.strip())

    def default_branch(self) -> str:
        r = self.git("symbolic-ref", "--short", "refs/remotes/origin/HEAD", check=False)
        return r.out.strip().removeprefix("origin/") if r.code == 0 and r.out.strip() else "develop"

    def allowlist(self, base: str | None = None) -> tuple[str, set[str]]:
        """Read from the default branch only, so a PR cannot add its author."""
        base = base or self.default_branch()
        self.git("fetch", "-q", "origin", base, check=False)
        r = self.git("show", f"origin/{base}:.github/agent-access.yml", check=False)
        if r.code != 0:
            return "sadist-agent", set()
        data = yaml.safe_load(r.out) or {}
        agent = str(data.get("agent_login", "sadist-agent")).lower()
        allowed = {str(x).lower() for x in data.get("allowed_logins") or []}
        return agent, allowed - {agent}

    # ---- gh --------------------------------------------------------
    def gh(self, *args: str, check: bool = True, input: str | None = None):
        return self.run.run(["gh", *args], check=check, input=input)

    def gh_json(self, *args: str):
        out = self.gh(*args).out
        return json.loads(out) if out.strip() else None

    def auth_ok(self) -> bool:
        return self.gh("auth", "status", check=False).code == 0

    def issue(self, n: int) -> dict | None:
        r = self.gh("issue", "view", str(n), "-R", self.repo, "--json",
                    "number,title,state,labels,url", check=False)
        return json.loads(r.out) if r.code == 0 and r.out.strip() else None

    def create_issue(self, title: str, body: str) -> int:
        out = self.gh("issue", "create", "-R", self.repo, "--title", title,
                      "--body-file", "-", input=body).out
        return int(out.strip().rstrip("/").rsplit("/", 1)[-1])

    def label_names(self) -> set[str]:
        data = self.gh_json("label", "list", "-R", self.repo, "--limit", "200", "--json", "name")
        return {d["name"] for d in data or []}

    def create_label(self, name: str, color: str, description: str) -> None:
        self.gh("label", "create", name, "-R", self.repo, "--color", color,
                "--description", description)

    def develop(self, issue: int, branch: str, base: str) -> None:
        self.gh("issue", "develop", str(issue), "-R", self.repo, "--base", base,
                "--name", branch, "--checkout")

    def prs_for_branch(self, branch: str) -> list[dict]:
        return self.gh_json("pr", "list", "-R", self.repo, "--head", branch, "--state", "all",
                            "--json", PR_FIELDS) or []

    def pr(self, n: int) -> dict:
        return self.gh_json("pr", "view", str(n), "-R", self.repo, "--json", PR_FIELDS)

    def create_pr(self, title: str, body: str, head: str, base: str, draft: bool) -> int:
        args = ["pr", "create", "-R", self.repo, "--title", title, "--body-file", "-",
                "--head", head, "--base", base]
        if draft:
            args.append("--draft")
        out = self.gh(*args, input=body).out
        return int(out.strip().rstrip("/").rsplit("/", 1)[-1])

    def edit_pr(self, n: int, body: str, title: str | None = None) -> None:
        args = ["pr", "edit", str(n), "-R", self.repo, "--body-file", "-"]
        if title:
            args += ["--title", title]
        self.gh(*args, input=body)

    def ready_pr(self, n: int) -> None:
        self.gh("pr", "ready", str(n), "-R", self.repo)

    def merge_pr(self, n: int, method: str) -> None:
        self.gh("pr", "merge", str(n), "-R", self.repo, f"--{method}")

    def comment(self, issue: int, body: str) -> None:
        self.gh("issue", "comment", str(issue), "-R", self.repo, "--body-file", "-", input=body)

    def add_label(self, issue: int, label: str) -> None:
        self.gh("issue", "edit", str(issue), "-R", self.repo, "--add-label", label)

    def remove_label(self, issue: int, label: str) -> None:
        self.gh("issue", "edit", str(issue), "-R", self.repo, "--remove-label", label)

    def open_issues(self) -> list[dict]:
        return self.gh_json("issue", "list", "-R", self.repo, "--state", "open", "--limit", "100",
                            "--json", "number,title,labels") or []

    def open_prs(self) -> list[dict]:
        return self.gh_json("pr", "list", "-R", self.repo, "--state", "open", "--limit", "100",
                            "--json", "number,title,headRefName,isDraft,labels") or []

    def label_events(self, issue: int) -> list[dict]:
        pages = self.gh_json("api", f"repos/{self.repo}/issues/{issue}/timeline",
                             "--paginate", "--slurp") or []
        events = [e for page in pages for e in (page if isinstance(page, list) else [page])]
        return [e for e in events if e.get("event") in ("labeled", "unlabeled")]


def label_applied_by(events: list[dict], label: str) -> str | None:
    """Login that applied `label` most recently, or None if it is not applied now."""
    who = None
    for e in events:
        if (e.get("label") or {}).get("name") != label:
            continue
        who = (e.get("actor") or {}).get("login", "").lower() if e["event"] == "labeled" else None
    return who


def checks_state(pr: dict) -> str:
    """'none', 'pending', 'failing' or 'passing'."""
    rollup = pr.get("statusCheckRollup") or []
    if not rollup:
        return "none"
    state = "passing"
    for c in rollup:
        if c.get("status") and c["status"] != "COMPLETED":
            state = "pending" if state == "passing" else state
            continue
        verdict = c.get("conclusion") or c.get("state") or ""
        if verdict in ("SUCCESS", "SKIPPED", "NEUTRAL"):
            continue
        if verdict in ("PENDING", "EXPECTED", ""):
            state = "pending" if state == "passing" else state
        else:
            return "failing"
    return state


def approved_by(pr: dict, allowed: set[str]) -> list[str]:
    """Allowlisted logins whose latest review is an approval."""
    latest: dict[str, str] = {}
    for r in pr.get("reviews") or []:
        login = ((r.get("author") or {}).get("login") or "").lower()
        if r.get("state") in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
            latest[login] = r["state"]
    return sorted(l for l, s in latest.items() if s == "APPROVED" and l in allowed)
