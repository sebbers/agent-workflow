"""Diff coverage: of the executable lines an agent added or changed, how many did the tests run?

Total coverage hides untested agent code inside a well-tested codebase. Gating on the changed
lines doesn't. Input is an lcov report, which Jest, Vitest, c8, coverage.py (`coverage lcov`),
Go and most other toolchains can produce.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


def parse_lcov(text: str, strip_prefix: str = "") -> dict[str, dict[int, int]]:
    """file -> {line number: hit count}, only for lines lcov considers executable."""
    files: dict[str, dict[int, int]] = {}
    current: dict[int, int] | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("SF:"):
            path = line[3:]
            if strip_prefix and path.startswith(strip_prefix):
                path = path[len(strip_prefix):].lstrip("/")
            current = files.setdefault(path, {})
        elif line.startswith("DA:") and current is not None:
            num, hits = line[3:].split(",")[:2]
            current[int(num)] = current.get(int(num), 0) + int(hits)
        elif line == "end_of_record":
            current = None
    return files


@dataclass
class FileResult:
    path: str
    covered: list[int] = field(default_factory=list)
    uncovered: list[int] = field(default_factory=list)


@dataclass
class Report:
    files: list[FileResult]
    not_in_report: list[str]  # changed files lcov never saw: either not code, or never loaded by a test

    @property
    def covered(self) -> int:
        return sum(len(f.covered) for f in self.files)

    @property
    def total(self) -> int:
        return sum(len(f.covered) + len(f.uncovered) for f in self.files)

    @property
    def percent(self) -> float:
        return 100.0 if self.total == 0 else 100.0 * self.covered / self.total


def diff_coverage(added: dict[str, set[int]], lcov: dict[str, dict[int, int]], include: list[str] | None = None) -> Report:
    from .ownership import matches

    results, missing = [], []
    for path in sorted(added):
        if include and not matches(path, include):
            continue
        hits = lcov.get(path)
        if hits is None:
            missing.append(path)
            continue
        r = FileResult(path)
        for n in sorted(added[path]):
            if n in hits:  # non-executable lines (comments, blank lines, types) aren't in lcov
                (r.covered if hits[n] > 0 else r.uncovered).append(n)
        if r.covered or r.uncovered:
            results.append(r)
    return Report(results, missing)


def ranges(nums: list[int]) -> str:
    """[3,4,5,9] -> '3-5, 9'"""
    out, start, prev = [], None, None
    for n in nums:
        if start is None:
            start = prev = n
        elif n == prev + 1:
            prev = n
        else:
            out.append(f"{start}-{prev}" if start != prev else f"{start}")
            start = prev = n
    if start is not None:
        out.append(f"{start}-{prev}" if start != prev else f"{start}")
    return ", ".join(out)


def load_lcov(path: str | Path, strip_prefix: str = "") -> dict[str, dict[int, int]]:
    return parse_lcov(Path(path).read_text(), strip_prefix=strip_prefix)
