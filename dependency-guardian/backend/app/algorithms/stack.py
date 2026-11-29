"""Linked-list backed stack (LIFO).

Purpose: explicit stack used by iterative DFS, cycle detection and Tarjan SCC so
that deep dependency graphs never hit Python's recursion limit.
Time: push/pop/peek/is_empty O(1). Space: O(n).
"""
from __future__ import annotations

from typing import Generic, Iterator, Optional, TypeVar

T = TypeVar("T")


class _Node(Generic[T]):
    __slots__ = ("value", "below")

    def __init__(self, value: T, below: "Optional[_Node[T]]") -> None:
        self.value = value
        self.below = below


class Stack(Generic[T]):
    def __init__(self) -> None:
        self._top: Optional[_Node[T]] = None
        self._size = 0

    def push(self, value: T) -> None:
        self._top = _Node(value, self._top)
        self._size += 1

    def pop(self) -> T:
        if self._top is None:
            raise IndexError("pop from empty stack")
        node = self._top
        self._top = node.below
        self._size -= 1
        return node.value

    def peek(self) -> T:
        if self._top is None:
            raise IndexError("peek at empty stack")
        return self._top.value

    def is_empty(self) -> bool:
        return self._top is None

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[T]:
        """Iterate from the top of the stack to the bottom (non-destructive)."""
        node = self._top
        while node is not None:
            yield node.value
            node = node.below

    def to_list_bottom_up(self) -> list:
        """Return contents bottom -> top (used to reconstruct a DFS path)."""
        items = list(self)
        items.reverse()
        return items
