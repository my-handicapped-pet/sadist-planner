from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import merge as mergelib
from . import plan as planlib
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
    f.add_argument("--base", help="branch to start from (default: the default branch)")
    f.add_argument("--body", help="issue body (default: a stub pointing at the plan)")
    r = sub.add_parser("pr", help="create or update the pull request")
    r.add_argument("--summary-file", help="Markdown file for the PR summary")
    r.add_argument("--ready", action="store_true", help="mark the PR ready for review")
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
            rep = preflight.run(ctx, args.reconcile, args.plan, args.title, args.base, args.body)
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
