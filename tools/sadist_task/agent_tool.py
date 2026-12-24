"""Entry point for the agent's script tools (.agents/sadist.yaml).

Docker Agent passes tool arguments as environment variables. This module
turns them into a `task` command line, so that no option-building or
quoting is done in shell. Text arguments go through temporary files.
"""
from __future__ import annotations

import os
import tempfile
from typing import Mapping

from .report import Stop

TOOLS = ("preflight_reconcile", "pr", "comment", "label")


def _digits(env: Mapping[str, str], key: str) -> str | None:
    value = (env.get(key) or "").strip().lstrip("#")
    if not value:
        return None
    if not value.isdigit():
        raise Stop(f"{key} must be a number, got {value!r}")
    return value


def _text_file(text: str, files: list[str]) -> str:
    fd, path = tempfile.mkstemp(suffix=".md")
    with os.fdopen(fd, "w") as f:
        f.write(text.rstrip("\n") + "\n")
    files.append(path)
    return path


def argv_for(tool: str, env: Mapping[str, str], files: list[str]) -> list[str]:
    """The `task` argv for a tool call. Temp files created are appended to `files`."""
    flag = lambda key: (env.get(key) or "").strip().lower() == "true"  # noqa: E731
    issue = _digits(env, "issue")
    if tool == "preflight_reconcile":
        argv = ["preflight", "--reconcile"]
        for key in ("plan", "title"):
            if (env.get(key) or "").strip():
                argv += [f"--{key}", env[key].strip()]
        return argv + (["--issue", issue] if issue else [])
    if tool == "pr":
        argv = ["pr"]
        if (env.get("summary") or "").strip():
            argv += ["--summary-file", _text_file(env["summary"], files)]
        return argv + (["--ready"] if flag("ready") else [])
    if tool == "comment":
        if not (env.get("body") or "").strip():
            raise Stop("body is required")
        argv = ["comment", "--body-file", _text_file(env["body"], files)]
        argv += ["--needs-human"] if flag("needs_human") else []
        return argv + (["--issue", issue] if issue else [])
    if tool == "label":
        op, name = (env.get("op") or "").strip(), (env.get("name") or "").strip()
        if op not in ("add", "remove") or not name:
            raise Stop("op must be add or remove, and name is required")
        return ["label", op, name] + (["--issue", issue] if issue else [])
    raise Stop(f"unknown tool {tool}")
