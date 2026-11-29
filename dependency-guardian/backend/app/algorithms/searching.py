"""Searching.

linear_search : O(n) time, O(1) space; works on unsorted data.
binary_search : O(log n) time, O(1) space; REQUIRES data sorted ascending by ``key``.
lower_bound   : first index whose key >= target (prefix / range queries on sorted data).
"""
from __future__ import annotations

from typing import Any, Callable, Optional, Sequence, TypeVar

T = TypeVar("T")


def linear_search(items: Sequence[T], target: Any, key: Optional[Callable[[T], Any]] = None) -> int:
    keyf = key or (lambda x: x)
    for i, item in enumerate(items):
        if keyf(item) == target:
            return i
    return -1


def binary_search(items: Sequence[T], target: Any, key: Optional[Callable[[T], Any]] = None) -> int:
    keyf = key or (lambda x: x)
    lo, hi = 0, len(items) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        k = keyf(items[mid])
        if k == target:
            return mid
        if k < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1


def lower_bound(items: Sequence[T], target: Any, key: Optional[Callable[[T], Any]] = None) -> int:
    keyf = key or (lambda x: x)
    lo, hi = 0, len(items)
    while lo < hi:
        mid = (lo + hi) // 2
        if keyf(items[mid]) < target:
            lo = mid + 1
        else:
            hi = mid
    return lo
