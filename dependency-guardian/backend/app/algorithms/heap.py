"""Binary heap (array representation) with min/max variants.

Purpose: priority queue for Dijkstra, top-k selection for criticality ranking and
the in-place heap sort.
Time: push/pop O(log n), peek O(1), build_heap (heapify) O(n). Space: O(n).
"""
from __future__ import annotations

from typing import Any, Callable, Generic, Iterable, List, Optional, TypeVar

T = TypeVar("T")


class BinaryHeap(Generic[T]):
    """Heap ordered by ``key``. ``MinHeap`` pops the smallest key, ``MaxHeap`` the largest."""

    def __init__(self, key: Optional[Callable[[T], Any]] = None, max_heap: bool = False,
                 items: Optional[Iterable[T]] = None) -> None:
        self._key = key or (lambda x: x)
        self._max = max_heap
        self._a: List[T] = []
        if items is not None:
            self._a = list(items)
            self.heapify()

    # a "comes before" b in the heap ordering
    def _before(self, a: T, b: T) -> bool:
        ka, kb = self._key(a), self._key(b)
        return ka > kb if self._max else ka < kb

    def _sift_up(self, i: int) -> None:
        a = self._a
        while i > 0:
            parent = (i - 1) // 2
            if self._before(a[i], a[parent]):
                a[i], a[parent] = a[parent], a[i]
                i = parent
            else:
                break

    def _sift_down(self, i: int) -> None:
        a, n = self._a, len(self._a)
        while True:
            left, right, best = 2 * i + 1, 2 * i + 2, i
            if left < n and self._before(a[left], a[best]):
                best = left
            if right < n and self._before(a[right], a[best]):
                best = right
            if best == i:
                return
            a[i], a[best] = a[best], a[i]
            i = best

    def heapify(self) -> None:
        for i in range(len(self._a) // 2 - 1, -1, -1):
            self._sift_down(i)

    def push(self, item: T) -> None:
        self._a.append(item)
        self._sift_up(len(self._a) - 1)

    def pop(self) -> T:
        if not self._a:
            raise IndexError("pop from empty heap")
        top = self._a[0]
        last = self._a.pop()
        if self._a:
            self._a[0] = last
            self._sift_down(0)
        return top

    def peek(self) -> T:
        if not self._a:
            raise IndexError("peek at empty heap")
        return self._a[0]

    def is_empty(self) -> bool:
        return not self._a

    def __len__(self) -> int:
        return len(self._a)

    def is_valid(self) -> bool:
        """Verify the heap invariant (used by tests)."""
        for i in range(1, len(self._a)):
            if self._before(self._a[i], self._a[(i - 1) // 2]):
                return False
        return True


def MinHeap(key: Optional[Callable[[T], Any]] = None, items: Optional[Iterable[T]] = None) -> BinaryHeap[T]:
    return BinaryHeap(key=key, max_heap=False, items=items)


def MaxHeap(key: Optional[Callable[[T], Any]] = None, items: Optional[Iterable[T]] = None) -> BinaryHeap[T]:
    return BinaryHeap(key=key, max_heap=True, items=items)


def top_k(items: Iterable[T], k: int, key: Optional[Callable[[T], Any]] = None) -> List[T]:
    """k largest items (descending) using a size-k min-heap: O(n log k) time, O(k) space."""
    keyf = key or (lambda x: x)
    heap: BinaryHeap[T] = BinaryHeap(key=keyf, max_heap=False)
    for item in items:
        if len(heap) < k:
            heap.push(item)
        elif k > 0 and keyf(item) > keyf(heap.peek()):
            heap.pop()
            heap.push(item)
    out = []
    while not heap.is_empty():
        out.append(heap.pop())
    out.reverse()
    return out
