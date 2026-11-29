"""Hash table with separate chaining.

Purpose: package lookup / indexing (id -> node, edge existence checks).
Hash: 32-bit FNV-1a over the UTF-8 bytes of ``str(key)`` - deterministic across
processes (unlike Python's salted ``hash``), which keeps benchmarks repeatable.
Resizing: table doubles when load factor > 0.75 (amortised O(1) insert).

Time (n entries, m buckets, load alpha = n/m):
  insert/search/update/delete  average O(1 + alpha) = O(1), worst O(n) (all keys collide)
Space: O(n + m).
"""
from __future__ import annotations

from typing import Any, Generic, Iterator, List, Optional, Tuple, TypeVar

K = TypeVar("K")
V = TypeVar("V")

_FNV_OFFSET = 0x811C9DC5
_FNV_PRIME = 0x01000193


def fnv1a(key: Any) -> int:
    h = _FNV_OFFSET
    for b in str(key).encode("utf-8"):
        h ^= b
        h = (h * _FNV_PRIME) & 0xFFFFFFFF
    return h


class _Entry(Generic[K, V]):
    __slots__ = ("key", "value", "next")

    def __init__(self, key: K, value: V, nxt: "Optional[_Entry[K, V]]") -> None:
        self.key = key
        self.value = value
        self.next = nxt


class HashTable(Generic[K, V]):
    MAX_LOAD = 0.75

    def __init__(self, capacity: int = 16) -> None:
        self._buckets: List[Optional[_Entry[K, V]]] = [None] * max(4, capacity)
        self._size = 0
        self.collisions = 0  # number of inserts that landed in a non-empty bucket

    def _index(self, key: K) -> int:
        return fnv1a(key) % len(self._buckets)

    def insert(self, key: K, value: V) -> bool:
        """Insert or overwrite. Returns True when a new key was added."""
        idx = self._index(key)
        node = self._buckets[idx]
        while node is not None:
            if node.key == key:
                node.value = value
                return False
            node = node.next
        if self._buckets[idx] is not None:
            self.collisions += 1
        self._buckets[idx] = _Entry(key, value, self._buckets[idx])
        self._size += 1
        if self._size / len(self._buckets) > self.MAX_LOAD:
            self._resize(len(self._buckets) * 2)
        return True

    def search(self, key: K, default: Any = None) -> Any:
        node = self._buckets[self._index(key)]
        while node is not None:
            if node.key == key:
                return node.value
            node = node.next
        return default

    def update(self, key: K, value: V) -> bool:
        """Update an existing key only. Returns False if the key is absent."""
        node = self._buckets[self._index(key)]
        while node is not None:
            if node.key == key:
                node.value = value
                return True
            node = node.next
        return False

    def delete(self, key: K) -> bool:
        idx = self._index(key)
        prev: Optional[_Entry[K, V]] = None
        node = self._buckets[idx]
        while node is not None:
            if node.key == key:
                if prev is None:
                    self._buckets[idx] = node.next
                else:
                    prev.next = node.next
                self._size -= 1
                return True
            prev, node = node, node.next
        return False

    def contains(self, key: K) -> bool:
        node = self._buckets[self._index(key)]
        while node is not None:
            if node.key == key:
                return True
            node = node.next
        return False

    def _resize(self, new_capacity: int) -> None:
        old = self._buckets
        self._buckets = [None] * new_capacity
        for head in old:
            node = head
            while node is not None:
                nxt = node.next
                idx = self._index(node.key)
                node.next = self._buckets[idx]
                self._buckets[idx] = node
                node = nxt

    # -- container protocol -------------------------------------------------
    def __len__(self) -> int:
        return self._size

    def __contains__(self, key: K) -> bool:
        return self.contains(key)

    def __getitem__(self, key: K) -> V:
        sentinel = object()
        v = self.search(key, sentinel)
        if v is sentinel:
            raise KeyError(key)
        return v

    def __setitem__(self, key: K, value: V) -> None:
        self.insert(key, value)

    def items(self) -> Iterator[Tuple[K, V]]:
        for head in self._buckets:
            node = head
            while node is not None:
                yield node.key, node.value
                node = node.next

    def keys(self) -> Iterator[K]:
        for k, _ in self.items():
            yield k

    def values(self) -> Iterator[V]:
        for _, v in self.items():
            yield v

    @property
    def capacity(self) -> int:
        return len(self._buckets)

    @property
    def load_factor(self) -> float:
        return self._size / len(self._buckets)

    def longest_chain(self) -> int:
        best = 0
        for head in self._buckets:
            n, node = 0, head
            while node is not None:
                n += 1
                node = node.next
            best = max(best, n)
        return best
