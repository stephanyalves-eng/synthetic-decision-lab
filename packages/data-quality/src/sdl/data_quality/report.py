"""Check results and the machine-readable / human-readable quality report."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

ERROR = "error"
WARNING = "warning"


@dataclass
class CheckResult:
    name: str
    table: str
    passed: bool
    message: str
    severity: str = ERROR
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class QualityReport:
    project: str = ""
    results: list[CheckResult] = field(default_factory=list)

    def add(self, result: CheckResult) -> None:
        self.results.append(result)

    def extend(self, results: list[CheckResult]) -> None:
        self.results.extend(results)

    @property
    def failures(self) -> list[CheckResult]:
        return [r for r in self.results if not r.passed and r.severity == ERROR]

    @property
    def warnings(self) -> list[CheckResult]:
        return [r for r in self.results if not r.passed and r.severity == WARNING]

    @property
    def passed(self) -> bool:
        return not self.failures

    def to_dict(self) -> dict[str, Any]:
        return {
            "project": self.project,
            "passed": self.passed,
            "n_checks": len(self.results),
            "n_failed_errors": len(self.failures),
            "n_warnings": len(self.warnings),
            "results": [asdict(r) for r in self.results],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, default=str)

    def to_markdown(self) -> str:
        d = self.to_dict()
        status = "PASS" if d["passed"] else "FAIL"
        lines = [
            f"# Data quality report: {self.project or 'unnamed'}",
            "",
            f"**Status:** {status}  ",
            f"**Checks:** {d['n_checks']}  **Errors:** {d['n_failed_errors']}  "
            f"**Warnings:** {d['n_warnings']}",
            "",
            "| Result | Table | Check | Message |",
            "|---|---|---|---|",
        ]
        for r in self.results:
            tag = "pass" if r.passed else ("FAIL" if r.severity == ERROR else "warn")
            lines.append(f"| {tag} | {r.table} | {r.name} | {r.message} |")
        return "\n".join(lines) + "\n"
