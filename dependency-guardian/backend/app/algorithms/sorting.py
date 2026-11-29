"""Comparison sorts implemented from scratch.

All functions return a NEW sorted list (input is not mutated), accept an optional
``key`` and ``reverse`` flag, and optionally record operation counts in a
``SortStats`` so the Algorithm Laboratory can show comparisons next to wall time.

                 best        average     worst       space   stable
insertion sort   O(n)        O(n^2)      O(n^2)      O(1)    yes
merge sort       O(n log n)  O(n log n)  O(n log n)  O(n)    yes
quick sort       O(n log n)  O(n log n)  O(n^2)      O(log n) no   (median-of-three pivot, Hoare-style partition,
                                                                   recurse on smaller side: depth <= log2 n)
heap sort        O(n log n)  O(n log n)  O(n log n)  O(1)*   no    (*in-place on the working copy)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Sequence, TypeVar

T = TypeVar("T")


@dataclass
class SortStats:
    comparisons: int = 0
    swaps: int = 0


def _prep(items: Sequence[T], key: Optional[Callable[[T], Any]], reverse: bool):
    """Decorate with keys once (O(n)); ``reverse`` is handled by inverting comparison."""
    keyf = key or (lambda x: x)
    return [(keyf(x), x) for x in items]


def _finish(pairs: list, reverse: bool) -> list:
    out = [p[1] for p in pairs]
    if reverse:
        out.reverse()
    return out


def insertion_sort(items: Sequence[T], key: Optional[Callable[[T], Any]] = None,
                   reverse: bool = False, stats: Optional[SortStats] = None) -> List[T]:
    a = _prep(items, key, reverse)
    st = stats or SortStats()
    for i in range(1, len(a)):
        cur = a[i]
        j = i - 1
        while j >= 0:
            st.comparisons += 1
            if a[j][0] > cur[0]:
                a[j + 1] = a[j]
                st.swaps += 1
                j -= 1
            else:
                break
        a[j + 1] = cur
    return _finish(a, reverse)


def merge_sort(items: Sequence[T], key: Optional[Callable[[T], Any]] = None,
               reverse: bool = False, stats: Optional[SortStats] = None) -> List[T]:
    a = _prep(items, key, reverse)
    st = stats or SortStats()

    def sort(lo: int, hi: int) -> list:  # recursive top-down; depth is log2 n
        if hi - lo <= 1:
            return a[lo:hi]
        mid = (lo + hi) // 2
        left, right = sort(lo, mid), sort(mid, hi)
        merged, i, j = [], 0, 0
        while i < len(left) and j < len(right):
            st.comparisons += 1
            if left[i][0] <= right[j][0]:  # <= keeps equal keys in original order (stable)
                merged.append(left[i])
                i += 1
            else:
                merged.append(right[j])
                j += 1
        merged.extend(left[i:])
        merged.extend(right[j:])
        return merged

    return _finish(sort(0, len(a)), reverse)


def quick_sort(items: Sequence[T], key: Optional[Callable[[T], Any]] = None,
               reverse: bool = False, stats: Optional[SortStats] = None) -> List[T]:
    a = _prep(items, key, reverse)
    st = stats or SortStats()

    def swap(i: int, j: int) -> None:
        if i != j:
            a[i], a[j] = a[j], a[i]
            st.swaps += 1

    def insertion(lo: int, hi: int) -> None:
        for i in range(lo + 1, hi + 1):
            cur, j = a[i], i - 1
            while j >= lo:
                st.comparisons += 1
                if a[j][0] > cur[0]:
                    a[j + 1] = a[j]
                    j -= 1
                else:
                    break
            a[j + 1] = cur

    def partition(lo: int, hi: int) -> int:
        mid = (lo + hi) // 2
        # median-of-three keeps already-sorted input from degrading to O(n^2)
        st.comparisons += 3
        if a[mid][0] < a[lo][0]:
            swap(mid, lo)
        if a[hi][0] < a[lo][0]:
            swap(hi, lo)
        if a[hi][0] < a[mid][0]:
            swap(hi, mid)
        pivot = a[mid][0]
        i, j = lo, hi
        while True:
            while True:
                st.comparisons += 1
                if a[i][0] < pivot:
                    i += 1
                else:
                    break
            while True:
                st.comparisons += 1
                if a[j][0] > pivot:
                    j -= 1
                else:
                    break
            if i >= j:
                return j
            swap(i, j)
            i += 1
            j -= 1

    # iterative driver over explicit ranges, always processing the smaller part
    # first so the pending-range list never exceeds O(log n)
    pending = [(0, len(a) - 1)]
    while pending:
        lo, hi = pending.pop()
        while lo < hi:
            if hi - lo < 12:
                insertion(lo, hi)
                break
            p = partition(lo, hi)
            if p - lo < hi - p:
                pending.append((p + 1, hi))
                hi = p
            else:
                pending.append((lo, p))
                lo = p + 1
    return _finish(a, reverse)


def heap_sort(items: Sequence[T], key: Optional[Callable[[T], Any]] = None,
              reverse: bool = False, stats: Optional[SortStats] = None) -> List[T]:
    a = _prep(items, key, reverse)
    st = stats or SortStats()
    n = len(a)

    def sift_down(i: int, size: int) -> None:
        while True:
            left, right, big = 2 * i + 1, 2 * i + 2, i
            if left < size:
                st.comparisons += 1
                if a[left][0] > a[big][0]:
                    big = left
            if right < size:
                st.comparisons += 1
                if a[right][0] > a[big][0]:
                    big = right
            if big == i:
                return
            a[i], a[big] = a[big], a[i]
            st.swaps += 1
            i = big

    for i in range(n // 2 - 1, -1, -1):  # build max-heap in O(n)
        sift_down(i, n)
    for end in range(n - 1, 0, -1):
        a[0], a[end] = a[end], a[0]
        st.swaps += 1
        sift_down(0, end)
    return _finish(a, reverse)


SORTERS = {
    "insertion": insertion_sort,
    "merge": merge_sort,
    "quick": quick_sort,
    "heap": heap_sort,
}
