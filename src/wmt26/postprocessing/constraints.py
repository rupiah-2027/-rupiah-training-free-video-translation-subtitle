"""Readability diagnostics. These thresholds are heuristics."""

from __future__ import annotations

from ..subtitle_io import Cue

MAX_CHARS_PER_LINE = 42
MAX_LINES = 2
MAX_CPS = 17.0


def check_constraints(
    cue_text: str,
    duration_s: float,
    max_chars_per_line: int = MAX_CHARS_PER_LINE,
    max_lines: int = MAX_LINES,
    max_cps: float = MAX_CPS,
) -> list[str]:
    """Return a list of violation strings (empty list = compliant)."""
    violations: list[str] = []
    lines = cue_text.split("\n")
    if len(lines) > max_lines:
        violations.append(f"too many lines: {len(lines)}")
    for ln in lines:
        if len(ln) > max_chars_per_line:
            violations.append(f"line too long: {len(ln)} chars")
    cps = len(cue_text.replace("\n", "")) / max(duration_s, 0.01)
    if cps > max_cps:
        violations.append(f"reading speed too high: {cps:.1f} CPS")
    return violations


def violation_rate(cues: list[Cue]) -> float:
    """Fraction of cues with >=1 constraint violation."""
    if not cues:
        return 0.0
    bad = sum(1 for c in cues if check_constraints(c.text, c.duration_s))
    return bad / len(cues)
