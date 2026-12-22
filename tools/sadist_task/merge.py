"""Guarded merge. A prompt is not a guard, so every condition is checked here."""
from __future__ import annotations

from . import plan as planlib
from .gh import Ctx, approved_by, checks_state, label_applied_by
from .report import Report, Stop


def merge(ctx: Ctx, yes: bool, method: str = "merge") -> Report:
    rep = Report()
    found = planlib.current_task(planlib.find_plans(ctx.root), ctx.repo, ctx.branch())
    if not found:
        raise Stop("the current branch is not a task branch")
    plan, entry = found
    rep.task = {"plan": plan.id, "repo": ctx.repo, **entry}
    _, allowed = ctx.allowlist()
    issue = ctx.issue(entry["issue"])
    prs = [p for p in ctx.prs_for_branch(entry["branch"]) if p["state"] == "OPEN"]
    reasons: list[str] = []
    if not issue or issue["state"] != "OPEN":
        reasons.append("the issue is not open")
    if not prs:
        raise Stop("no open pull request for this task")
    pr = prs[0]
    who = label_applied_by(ctx.label_events(entry["issue"]), "approved")
    if not who:
        reasons.append("the issue has no `approved` label")
    elif who not in allowed:
        reasons.append(f"`approved` was applied by {who}, who is not allowlisted")
    if pr["isDraft"]:
        reasons.append("the PR is still a draft")
    state = checks_state(pr)
    if state in ("failing", "pending"):
        reasons.append(f"checks are {state}")
    if pr.get("mergeStateStatus") not in ("CLEAN", "HAS_HOOKS"):
        reasons.append(f"merge state is {pr.get('mergeStateStatus')}")
    if not approved_by(pr, allowed):
        reasons.append("no approving review from an allowlisted login")
    if not yes:
        reasons.append("pass --yes: merging needs the human's explicit command")
    if reasons:
        for r in reasons:
            rep.add("merge refused", "stop", r)
        return rep
    ctx.merge_pr(pr["number"], method)
    rep.add("merge", "ok", f"PR #{pr['number']} merged ({method})")
    return rep
