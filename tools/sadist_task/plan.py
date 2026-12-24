"""Plan files: YAML front matter with the identity of the current task.

The block holds identity, never state. Status is read from GitHub.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

PLANS_DIR = ".junie/plans"
FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
BRANCH = re.compile(r"\Aagents/(\d+)-[a-z0-9][a-z0-9-]*\Z")


@dataclass
class Plan:
    path: Path
    meta: dict | None
    body: str
    errors: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        return str((self.meta or {}).get("plan", self.path.stem.split("-")[0]))

    @property
    def repos(self) -> dict:
        return (self.meta or {}).get("repos") or {}


def split(text: str) -> tuple[dict | None, str]:
    m = FRONT_MATTER.match(text)
    if not m:
        return None, text
    meta = yaml.safe_load(m.group(1))
    return (meta if isinstance(meta, dict) else None), text[m.end():]


def validate(meta: dict | None) -> list[str]:
    if meta is None:
        return ["no front matter block"]
    errs: list[str] = []
    for key in ("plan", "title", "base"):
        if not isinstance(meta.get(key), str) or not meta[key].strip():
            errs.append(f"'{key}' must be a non-empty string (quote plan ids, e.g. \"0001\")")
    repos = meta.get("repos")
    if not isinstance(repos, dict) or not repos:
        errs.append("'repos' must list at least one repository")
        return errs
    for name, entry in repos.items():
        if not isinstance(entry, dict):
            errs.append(f"repos.{name}: must be a mapping")
            continue
        issue, branch = entry.get("issue"), entry.get("branch")
        if not isinstance(issue, int) or isinstance(issue, bool):
            errs.append(f"repos.{name}.issue must be an integer")
        m = BRANCH.match(branch) if isinstance(branch, str) else None
        if not m:
            errs.append(f"repos.{name}.branch must look like agents/<issue>-<slug>")
        elif isinstance(issue, int) and int(m.group(1)) != issue:
            errs.append(f"repos.{name}.branch number does not match its issue")
        pr = entry.get("pr")
        if pr is not None and (not isinstance(pr, int) or isinstance(pr, bool)):
            errs.append(f"repos.{name}.pr must be an integer")
        for dep in entry.get("depends_on") or []:
            if dep not in repos:
                errs.append(f"repos.{name}.depends_on names unknown repo {dep}")
    return errs


def load(path: Path) -> Plan:
    text = path.read_text()
    try:
        meta, body = split(text)
    except yaml.YAMLError as e:
        return Plan(path, None, text, [f"front matter is not valid YAML: {e}"])
    return Plan(path, meta, body, validate(meta))


def find_plans(root: Path) -> list[Plan]:
    return [load(p) for p in sorted((root / PLANS_DIR).glob("*.md"))]


def current_task(plans: list[Plan], repo: str, branch: str) -> tuple[Plan, dict] | None:
    for plan in plans:
        entry = plan.repos.get(repo)
        if plan.meta and isinstance(entry, dict) and entry.get("branch") == branch:
            return plan, entry
    return None


def slugify(title: str, limit: int = 40) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:limit].strip("-")
    return slug or "task"


def write_meta(plan: Plan, meta: dict) -> None:
    block = yaml.safe_dump(meta, sort_keys=False, default_flow_style=False).rstrip("\n")
    plan.path.write_text(f"---\n{block}\n---\n{plan.body}")
    plan.meta, plan.errors = meta, validate(meta)


def set_entry(plan: Plan, repo: str, entry: dict) -> None:
    """Make `entry` the current task of `repo`; the previous one moves to `done`."""
    meta = dict(plan.meta or {})
    repos = dict(meta.get("repos") or {})
    old = repos.get(repo)
    if old and old.get("issue") != entry.get("issue"):
        done = list(meta.get("done") or [])
        item = {"repo": repo, "issue": old["issue"]}
        if old.get("pr"):
            item["pr"] = old["pr"]
        done.append(item)
        meta["done"] = done
    repos[repo] = entry
    meta["repos"] = repos
    write_meta(plan, meta)
