"""Thin wrapper around subprocess, so that tests can substitute a fake."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass


@dataclass
class Result:
    code: int
    out: str = ""
    err: str = ""


class CommandError(Exception):
    def __init__(self, argv: list[str], result: Result):
        self.argv = argv
        self.result = result
        detail = (result.err or result.out).strip()
        super().__init__(f"{' '.join(argv[:4])} failed ({result.code}): {detail}")


class Runner:
    def __init__(self, cwd: str | None = None):
        self.cwd = cwd

    def run(self, argv: list[str], check: bool = True, input: str | None = None) -> Result:
        try:
            p = subprocess.run(argv, cwd=self.cwd, capture_output=True, text=True, input=input)
        except FileNotFoundError:
            res = Result(127, "", f"{argv[0]}: command not found")
        else:
            res = Result(p.returncode, p.stdout, p.stderr)
        if check and res.code != 0:
            raise CommandError(argv, res)
        return res
