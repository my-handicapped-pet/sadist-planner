"""Create or update the pull request of the current task."""
from __future__ import annotations

from . import plan as planlib
from .gh import Ctx
from .report import Stop

CHECKLIST = """## Checklist

- [ ] Summary of the change.
- [ ] Link to the source issue or plan.
- [ ] Affected repositories listed.
- [ ] Acceptance criteria captured.
- [ ] Test strategy captured.
- [ ] Handoff notes captured where needed.
- [ ] Human review requested.
"""


def build_body(issue: int, plan_path: str, summary: str | None) -> str:
    text = summary.strip() if summary else f"See the plan: `{plan_path}`."
    return f"Closes #{issue}\n\n## Summary\n\n{text}\n\n{CHECKLIST}"


def record_pr(ctx: Ctx, plan: planlib.Plan, entry: dict, number: int, actions: list[str]) -> None:
    """Write the PR number into the plan, commit and push that change."""
    meta = dict(plan.meta)
    repos = dict(meta["repos"])
    repos[ctx.repo] = {**entry, "pr": number}
    meta["repos"] = repos
    planlib.write_meta(plan, meta)
    rel = str(plan.path.relative_to(ctx.root))
    ctx.git("add", rel)
    ctx.git("commit", "-m", f"Record pull request #{number} in plan {plan.id}", "--", rel)
    ctx.git("push", "origin", entry["branch"])
    actions.append(f"recorded PR #{number} in {rel} (committed and pushed)")


def ensure_pr(ctx: Ctx, plan: planlib.Plan, entry: dict, actions: list[str],
              summary: str | None = None, ready: bool = False) -> int:
    branch, issue, base = entry["branch"], entry["issue"], plan.meta["base"]
    rel = str(plan.path.relative_to(ctx.root))
    prs = ctx.prs_for_branch(branch)
    live = [p for p in prs if p["state"] == "OPEN"]
    if not live and prs:
        raise Stop(f"PR #{prs[0]['number']} for {branch} is {prs[0]['state'].lower()}; nothing to update")
    if not live:
        if ctx.commits_ahead(base, branch) == 0:
            raise Stop(f"{branch} has no commits ahead of {base}; commit the work first")
        issue_data = ctx.issue(issue)
        if not issue_data:
            raise Stop(f"issue #{issue} not found")
        ctx.git("push", "-u", "origin", branch)
        number = ctx.create_pr(issue_data["title"], build_body(issue, rel, summary),
                               branch, base, draft=not ready)
        actions.append(f"opened {'ready' if ready else 'draft'} PR #{number} (closes #{issue})")
        record_pr(ctx, plan, entry, number, actions)
        return number
    pr = live[0]
    number = pr["number"]
    closes = [i["number"] for i in pr.get("closingIssuesReferences") or []]
    if summary or issue not in closes:
        body = build_body(issue, rel, summary) if summary else f"Closes #{issue}\n\n{pr.get('body') or ''}"
        ctx.edit_pr(number, body)
        actions.append(f"updated the body of PR #{number}")
    if ready and pr["isDraft"]:
        ctx.ready_pr(number)
        actions.append(f"marked PR #{number} ready for review")
    if entry.get("pr") != number:
        record_pr(ctx, plan, entry, number, actions)
    return number
