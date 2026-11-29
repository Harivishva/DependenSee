"""Binary Search Tree (unbalanced) with recursive and iterative traversals.

Purpose: ordered index (for example dependency-depth -> package count) with
sorted iteration via in-order traversal.
Time: insert/search/delete average O(log n), worst O(n) (sorted insertion makes a
chain); traversals O(n). Space: O(n) nodes, O(h) recursion/stack.
Duplicates: inserting an existing key overwrites its value.
"""
from __future__ import annotations

from typing import Any, Generic, List, Optional, Tuple, TypeVar

from .stack import Stack

K = TypeVar("K")
V = TypeVar("V")


class BSTNode(Generic[K, V]):
    __slots__ = ("key", "value", "left", "right")

    def __init__(self, key: K, value: V) -> None:
        self.key = key
        self.value = value
        self.left: Optional[BSTNode[K, V]] = None
        self.right: Optional[BSTNode[K, V]] = None


class BinarySearchTree(Generic[K, V]):
    def __init__(self) -> None:
        self.root: Optional[BSTNode[K, V]] = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    # insert / search are iterative so that degenerate (chain) trees do not recurse deeply
    def insert(self, key: K, value: V = None) -> bool:
        if self.root is None:
            self.root = BSTNode(key, value)
            self._size = 1
            return True
        node = self.root
        while True:
            if key == node.key:
                node.value = value
                return False
            if key < node.key:
                if node.left is None:
                    node.left = BSTNode(key, value)
                    break
                node = node.left
            else:
                if node.right is None:
                    node.right = BSTNode(key, value)
                    break
                node = node.right
        self._size += 1
        return True

    def search(self, key: K, default: Any = None) -> Any:
        node = self.root
        while node is not None:
            if key == node.key:
                return node.value
            node = node.left if key < node.key else node.right
        return default

    def contains(self, key: K) -> bool:
        node = self.root
        while node is not None:
            if key == node.key:
                return True
            node = node.left if key < node.key else node.right
        return False

    def delete(self, key: K) -> bool:
        parent: Optional[BSTNode[K, V]] = None
        node = self.root
        while node is not None and node.key != key:
            parent, node = node, (node.left if key < node.key else node.right)
        if node is None:
            return False
        if node.left is not None and node.right is not None:
            # two children: replace with in-order successor (min of right subtree)
            succ_parent, succ = node, node.right
            while succ.left is not None:
                succ_parent, succ = succ, succ.left
            node.key, node.value = succ.key, succ.value
            parent, node = succ_parent, succ
        child = node.left if node.left is not None else node.right
        if parent is None:
            self.root = child
        elif parent.left is node:
            parent.left = child
        else:
            parent.right = child
        self._size -= 1
        return True

    def min_key(self) -> K:
        if self.root is None:
            raise ValueError("empty tree")
        node = self.root
        while node.left is not None:
            node = node.left
        return node.key

    def max_key(self) -> K:
        if self.root is None:
            raise ValueError("empty tree")
        node = self.root
        while node.right is not None:
            node = node.right
        return node.key

    def height(self) -> int:
        """Height in nodes (empty tree = 0). Iterative level count via explicit stack."""
        if self.root is None:
            return 0
        best = 0
        stack: Stack[Tuple[BSTNode, int]] = Stack()
        stack.push((self.root, 1))
        while not stack.is_empty():
            node, depth = stack.pop()
            best = max(best, depth)
            if node.left:
                stack.push((node.left, depth + 1))
            if node.right:
                stack.push((node.right, depth + 1))
        return best

    # -- traversals (recursive, as taught) ----------------------------------
    def inorder(self) -> List[Tuple[K, V]]:
        out: List[Tuple[K, V]] = []

        def walk(n: Optional[BSTNode[K, V]]) -> None:
            if n is None:
                return
            walk(n.left)
            out.append((n.key, n.value))
            walk(n.right)

        walk(self.root)
        return out

    def preorder(self) -> List[Tuple[K, V]]:
        out: List[Tuple[K, V]] = []

        def walk(n: Optional[BSTNode[K, V]]) -> None:
            if n is None:
                return
            out.append((n.key, n.value))
            walk(n.left)
            walk(n.right)

        walk(self.root)
        return out

    def postorder(self) -> List[Tuple[K, V]]:
        out: List[Tuple[K, V]] = []

        def walk(n: Optional[BSTNode[K, V]]) -> None:
            if n is None:
                return
            walk(n.left)
            walk(n.right)
            out.append((n.key, n.value))

        walk(self.root)
        return out

    def inorder_iterative(self) -> List[Tuple[K, V]]:
        """Stack-based in-order traversal, safe for degenerate trees."""
        out: List[Tuple[K, V]] = []
        stack: Stack[BSTNode[K, V]] = Stack()
        node = self.root
        while node is not None or not stack.is_empty():
            while node is not None:
                stack.push(node)
                node = node.left
            node = stack.pop()
            out.append((node.key, node.value))
            node = node.right
        return out
