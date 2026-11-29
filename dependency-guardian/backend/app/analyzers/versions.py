"""Minimal version comparison / range matching (numeric dotted versions, comma-separated comparators)."""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

_NUM = re.compile(r"\d+")


def parse_version(v: str) -> Tuple[int, ...]:
    """'1.2.3-beta.1' -> (1, 2, 3); pre-release/build tags are ignored (documented simplification)."""
    core = re.split(r"[-+]", v.strip().lstrip("vV="), maxsplit=1)[0]
    nums = [int(x) for x in _NUM.findall(core)]
    return tuple(nums) or (0,)


def compare(a: str, b: str) -> int:
    pa, pb = list(parse_version(a)), list(parse_version(b))
    n = max(len(pa), len(pb))
    pa += [0] * (n - len(pa))
    pb += [0] * (n - len(pb))
    return (pa > pb) - (pa < pb)


def satisfies(version: Optional[str], spec: Optional[str]) -> Optional[bool]:
    """True/False when decidable, None when the version is unknown. Spec: '>=1.0.0,<5' (comma = AND)."""
    if spec is None or not spec.strip():
        return True
    if not version:
        return None
    for part in [p.strip() for p in spec.split(",") if p.strip()]:
        m = re.match(r"^(>=|<=|==|!=|>|<)?\s*(.+)$", part)
        op, target = (m.group(1) or "=="), m.group(2)
        c = compare(version, target)
        ok = {">=": c >= 0, "<=": c <= 0, "==": c == 0, "!=": c != 0, ">": c > 0, "<": c < 0}[op]
        if not ok:
            return False
    return True
