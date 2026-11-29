"""Doubly linked list.

Purpose: bounded, ordered history of simulations / analysis events (append at
tail in O(1), drop oldest from head in O(1), iterate newest-first via ``prev``).
Time: append/prepend/pop_front/pop_back O(1); remove(node) O(1); find O(n).
Space: O(n).
"""
from __future__ import annotations

from typing import Any, Callable, Generic, Iterator, Optional, TypeVar

T = TypeVar("T")


class ListNode(Generic[T]):
    __slots__ = ("value", "prev", "next")

    def __init__(self, value: T) -> None:
        self.value = value
        self.prev: Optional[ListNode[T]] = None
        self.next: Optional[ListNode[T]] = None


class DoublyLinkedList(Generic[T]):
    def __init__(self, max_length: Optional[int] = None) -> None:
        self.head: Optional[ListNode[T]] = None
        self.tail: Optional[ListNode[T]] = None
        self._size = 0
        self.max_length = max_length

    def append(self, value: T) -> ListNode[T]:
        node = ListNode(value)
        if self.tail is None:
            self.head = self.tail = node
        else:
            node.prev = self.tail
            self.tail.next = node
            self.tail = node
        self._size += 1
        if self.max_length is not None and self._size > self.max_length:
            self.pop_front()
        return node

    def prepend(self, value: T) -> ListNode[T]:
        node = ListNode(value)
        if self.head is None:
            self.head = self.tail = node
        else:
            node.next = self.head
            self.head.prev = node
            self.head = node
        self._size += 1
        return node

    def remove(self, node: ListNode[T]) -> T:
        if node.prev is None:
            self.head = node.next
        else:
            node.prev.next = node.next
        if node.next is None:
            self.tail = node.prev
        else:
            node.next.prev = node.prev
        node.prev = node.next = None
        self._size -= 1
        return node.value

    def pop_front(self) -> T:
        if self.head is None:
            raise IndexError("pop from empty list")
        return self.remove(self.head)

    def pop_back(self) -> T:
        if self.tail is None:
            raise IndexError("pop from empty list")
        return self.remove(self.tail)

    def find(self, predicate: Callable[[T], bool]) -> Optional[ListNode[T]]:
        node = self.head
        while node is not None:
            if predicate(node.value):
                return node
            node = node.next
        return None

    def __len__(self) -> int:
        return self._size

    def __iter__(self) -> Iterator[T]:
        node = self.head
        while node is not None:
            yield node.value
            node = node.next

    def reversed(self) -> Iterator[T]:
        """Newest-first iteration using the ``prev`` links."""
        node = self.tail
        while node is not None:
            yield node.value
            node = node.prev

    def to_list(self) -> list:
        return list(self)

    def clear(self) -> None:
        self.head = self.tail = None
        self._size = 0
