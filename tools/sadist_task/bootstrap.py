"""Environment bootstrap for tools/task. Standard library only: it must run
before the dependencies (PyYAML) exist.

The environment is a per-user virtualenv outside the repository, so that
two OS users (a human and `sadist-agent`) sharing one checkout never write
into each other's environment. It is rebuilt when requirements.txt or the
Python minor version changes.
"""
from __future__ import annotations

import fcntl
import hashlib
import os
import subprocess
import sys
from pathlib import Path
from typing import Callable

MIN_PYTHON = (3, 10)
STAMP = ".sadist-stamp"


class EnvError(Exception):
    """The environment cannot be built; the message says how to fix it."""


def venv_dir(env: dict | None = None) -> Path:
    env = os.environ if env is None else env
    if env.get("SADIST_VENV"):
        return Path(env["SADIST_VENV"]).expanduser()
    cache = env.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(cache) / "sadist-planner" / "venv"


def venv_python(venv: Path) -> Path:
    return venv / "bin" / "python"


def wanted_stamp(requirements: Path, version: tuple[int, int] | None = None) -> str:
    major, minor = version or sys.version_info[:2]
    digest = hashlib.sha256(requirements.read_bytes()).hexdigest()[:16]
    return f"python{major}.{minor} requirements:{digest}"


def _run(argv: list[str]) -> tuple[int, str]:
    p = subprocess.run(argv, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def ensure(requirements: Path, venv: Path, run: Callable[[list[str]], tuple[int, str]] = _run,
           version: tuple[int, int] | None = None, python: str | None = None) -> str:
    """Create or update the environment. Returns 'ok', 'created' or 'updated'."""
    python = python or sys.executable
    want = wanted_stamp(requirements, version)
    py, stamp = venv_python(venv), venv / STAMP
    venv.parent.mkdir(parents=True, exist_ok=True)
    with open(venv.parent / ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)  # a human and an agent may start at once
        if py.exists() and stamp.exists() and stamp.read_text().strip() == want:
            return "ok"
        same_python = stamp.exists() and stamp.read_text().split()[0] == want.split()[0]
        action = "updated" if py.exists() and same_python else "created"
        if not (py.exists() and same_python):
            code, out = run([python, "-m", "venv", "--clear", str(venv)])
            if code != 0:
                if "ensurepip" in out or "python3-venv" in out:
                    raise EnvError("python3-venv is not installed. Fix: sudo apt install python3-venv")
                raise EnvError(f"cannot create the virtualenv at {venv}: {out}")
        code, out = run([str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                         "-r", str(requirements)])
        if code != 0:
            raise EnvError(f"pip install failed: {out}")
        stamp.write_text(want + "\n")
        return action
