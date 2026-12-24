from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import merge as mergelib
from . import plan as planlib
from . import agent_tool
from . import mention as mentionlib
from . import preflight, status as statuslib, taskpr, validate
from .gh import Ctx, parse_remote
from .report import Report, Stop
from .runner import CommandError, Runner


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="task", description="Task commands for the agent delivery loop")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    p.add_argument("--root", default=None,
                   help="repository root (default: the checkout that contains tools/task)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="current task, its PR, checks, and who acts next")
    sub.add_parser("list", help="open tasks")
    sub.add_parser("validate", help="offline checks of plans and config files (no GitHub access)")
    s = sub.add_parser("switch", help="switch to another task's branch")
    s.add_argument("target", help="issue number, plan id, or branch")
    f = sub.add_parser("preflight", help="check (or with --reconcile, create) what a task needs")
    f.add_argument("--reconcile", action="store_true")
    f.add_argument("--plan", help="plan id, to start a new task")
    f.add_argument("--title", help="task title, to start a new task")
    f.add_argument("--issue", type=int, help="adopt this existing issue instead of creating one")
    f.add_argument("--base", help="branch to start from (default: the default branch)")
    f.add_argument("--body", help="issue body (default: a stub pointing at the plan)")
    r = sub.add_parser("pr", help="create or update the pull request")
    r.add_argument("--summary-file", help="Markdown file for the PR summary")
    r.add_argument("--ready", action="store_true", help="mark the PR ready for review")
    c = sub.add_parser("comment", help="comment on the task's issue (body from --body-file or stdin)")
    c.add_argument("--body-file")
    c.add_argument("--issue", type=int, help="default: the current task's issue")
    c.add_argument("--needs-human", action="store_true", help="also add the needs-human label")
    lb = sub.add_parser("label", help="add or remove a status label (never `approved`)")
    lb.add_argument("op", choices=["add", "remove"])
    lb.add_argument("name")
    lb.add_argument("--issue", type=int, help="default: the current task's issue")
    mn = sub.add_parser("mention", help="decide whether a GitHub event starts an agent (for Actions)")
    mn.add_argument("--event-name", required=True)
    mn.add_argument("--event-file", required=True)
    mn.add_argument("--prompt-file", help="write the agent prompt here when the decision is to run")
    mn.add_argument("--github-output", action="store_true", help="append key=value lines to $GITHUB_OUTPUT")
    at = sub.add_parser("agent-tool", help="internal: run a task command from the agent's script tools")
    at.add_argument("tool", choices=agent_tool.TOOLS)
    m = sub.add_parser("merge", help="guarded merge")
    m.add_argument("--yes", action="store_true", help="the human explicitly asked for this merge")
    m.add_argument("--method", choices=["merge", "squash", "rebase"], default="merge")
    return p


def default_root() -> Path:
    return Path(__file__).resolve().parents[2]


def make_ctx(root: str | None) -> Ctx:
    root_path = Path(root).resolve() if root else default_root()
    run = Runner(str(root_path))
    url = run.run(["git", "remote", "get-url", "origin"]).out
    repo = parse_remote(url)
    if not repo:
        raise Stop(f"origin is not a GitHub remote: {url.strip()}")
    return Ctx(root_path, run, repo)


def emit(args, payload, text: str) -> None:
    print(json.dumps(payload, indent=2) if args.json else text)


def main(argv: list[str] | None = None, ctx: Ctx | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "mention":
            return _mention(args)
        if args.cmd == "agent-tool":
            return _agent_tool(args)
        if args.cmd == "validate":  # needs neither git nor GitHub
            rep = validate.run(Path(args.root).resolve() if args.root else default_root())
            emit(args, rep.to_dict(), rep.text())
            return rep.exit_code
        ctx = ctx or make_ctx(args.root)
        if args.cmd == "status":
            s = statuslib.status(ctx)
            emit(args, s, statuslib.status_text(s))
            return 0
        if args.cmd == "list":
            t = statuslib.list_tasks(ctx)
            emit(args, t, statuslib.list_text(t))
            return 0
        if args.cmd == "switch":
            b = statuslib.switch(ctx, args.target)
            emit(args, {"branch": b}, f"switched to {b}")
            return 0
        if args.cmd == "preflight":
            rep = preflight.run(ctx, args.reconcile, args.plan, args.title, args.base, args.body, args.issue)
        elif args.cmd == "comment":
            rep = _comment(ctx, args)
        elif args.cmd == "label":
            rep = _label(ctx, args)
        elif args.cmd == "pr":
            rep = _pr(ctx, args)
        else:
            rep = mergelib.merge(ctx, args.yes, args.method)
        emit(args, rep.to_dict(), rep.text())
        return rep.exit_code
    except Stop as e:
        rep = Report()
        rep.add("stopped", "stop", str(e))
        emit(args, rep.to_dict(), rep.text())
        return 2
    except CommandError as e:
        rep = Report()
        rep.add("command failed", "stop", str(e))
        emit(args, rep.to_dict(), rep.text())
        return 2


def _pr(ctx: Ctx, args) -> Report:
    rep = Report()
    found = planlib.current_task(planlib.find_plans(ctx.root), ctx.repo, ctx.branch())
    if not found:
        raise Stop("the current branch is not a task branch; run `task preflight --reconcile`")
    plan, entry = found
    summary = Path(args.summary_file).read_text() if args.summary_file else None
    n = taskpr.ensure_pr(ctx, plan, entry, rep.actions, summary, args.ready)
    rep.task = {"plan": plan.id, "repo": ctx.repo, **entry, "pr": n}
    rep.add("pull request", "ok", f"#{n}")
    return rep


def _task_issue(ctx: Ctx, explicit: int | None) -> int:
    if explicit:
        return explicit
    found = planlib.current_task(planlib.find_plans(ctx.root), ctx.repo, ctx.branch())
    if not found:
        raise Stop("the current branch is not a task branch; pass --issue")
    return found[1]["issue"]


def _comment(ctx: Ctx, args) -> Report:
    body = Path(args.body_file).read_text() if args.body_file else sys.stdin.read()
    if not body.strip():
        raise Stop("empty comment")
    issue = _task_issue(ctx, args.issue)
    ctx.comment(issue, body)
    rep = Report()
    rep.actions.append(f"commented on #{issue}")
    if args.needs_human:
        ctx.add_label(issue, "needs-human")
        rep.actions.append(f"added needs-human to #{issue}")
    rep.add("comment", "ok", f"#{issue}")
    return rep


AGENT_LABELS = ("needs-human", "agent:working")


def _label(ctx: Ctx, args) -> Report:
    if args.name not in AGENT_LABELS:
        raise Stop(f"agents may only change {', '.join(AGENT_LABELS)}; `{args.name}` is a human decision")
    issue = _task_issue(ctx, args.issue)
    (ctx.add_label if args.op == "add" else ctx.remove_label)(issue, args.name)
    rep = Report()
    rep.add("label", "ok", f"{args.op} {args.name} on #{issue}")
    return rep


def _mention(args) -> int:
    import os
    event = json.loads(Path(args.event_file).read_text())
    ctx = make_ctx(args.root)
    default = (event.get("repository") or {}).get("default_branch")
    agent, allowed = ctx.allowlist(default)
    d = mentionlib.decide(args.event_name, event, agent, allowed)
    if d.run and args.prompt_file:
        Path(args.prompt_file).write_text(mentionlib.build_prompt(d, ctx.repo))
    if args.github_output and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"run={'true' if d.run else 'false'}\nagent={d.agent or ''}\n"
                    f"issue={d.issue or ''}\nreason={d.reason}\n")
    print(json.dumps(d.public(), indent=2) if args.json else
          f"{'RUN ' if d.run else 'skip'} {d.reason}" + (f" -> {d.agent}" if d.run else ""))
    return 0


def _agent_tool(args) -> int:
    import os
    files: list[str] = []
    try:
        argv = agent_tool.argv_for(args.tool, os.environ, files)
        return main((["--json"] if args.json else []) + (["--root", args.root] if args.root else []) + argv)
    except Stop as e:
        rep = Report()
        rep.add("stopped", "stop", str(e))
        emit(args, rep.to_dict(), rep.text())
        return 2
    finally:
        for f in files:
            Path(f).unlink(missing_ok=True)
