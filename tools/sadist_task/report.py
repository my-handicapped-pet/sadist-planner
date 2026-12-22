from __future__ import annotations

from dataclasses import dataclass, field

ICON = {"ok": "ok     ", "missing": "MISSING", "stop": "STOP   ", "info": "info   "}


class Stop(Exception):
    """A situation that needs a human; never repaired silently."""


@dataclass
class Check:
    name: str
    status: str  # ok | missing | stop | info
    detail: str = ""


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)
    task: dict | None = None

    def add(self, name: str, status: str, detail: str = "") -> None:
        self.checks.append(Check(name, status, detail))

    @property
    def exit_code(self) -> int:
        if any(c.status == "stop" for c in self.checks):
            return 2
        return 1 if any(c.status == "missing" for c in self.checks) else 0

    def to_dict(self) -> dict:
        return {"ok": self.exit_code == 0, "exit_code": self.exit_code, "task": self.task,
                "checks": [c.__dict__ for c in self.checks], "actions": self.actions}

    def text(self) -> str:
        lines = [f"{ICON[c.status]} {c.name}" + (f": {c.detail}" if c.detail else "")
                 for c in self.checks]
        lines += [f"done    {a}" for a in self.actions]
        return "\n".join(lines)
