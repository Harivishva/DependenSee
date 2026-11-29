import random

import pytest

from app.algorithms import (BinarySearchTree, DoublyLinkedList, HashTable, MaxHeap, MinHeap, Queue,
                            Stack, binary_search, linear_search, lower_bound, top_k)
from app.algorithms.hash_table import fnv1a
from app.algorithms.sorting import SORTERS, SortStats


# ---------------------------------------------------------------- stack / queue
def test_stack_lifo_and_errors():
    s = Stack()
    assert s.is_empty()
    for i in range(5):
        s.push(i)
    assert len(s) == 5 and s.peek() == 4
    assert [s.pop() for _ in range(5)] == [4, 3, 2, 1, 0]
    with pytest.raises(IndexError):
        s.pop()
    with pytest.raises(IndexError):
        s.peek()


def test_stack_bottom_up_view():
    s = Stack()
    for c in "abc":
        s.push(c)
    assert s.to_list_bottom_up() == ["a", "b", "c"]


def test_queue_fifo_and_reuse_after_empty():
    q = Queue()
    for i in range(4):
        q.enqueue(i)
    assert q.front() == 0
    assert [q.dequeue() for _ in range(4)] == [0, 1, 2, 3]
    assert q.is_empty()
    q.enqueue("x")                       # tail pointer must have been reset
    assert q.dequeue() == "x"
    with pytest.raises(IndexError):
        q.dequeue()
    with pytest.raises(IndexError):
        q.front()


# ---------------------------------------------------------------- hash table
def test_hash_table_crud_and_resize():
    h = HashTable(capacity=4)
    for i in range(500):
        assert h.insert(f"k{i}", i) is True
    assert len(h) == 500 and h.capacity > 4 and h.load_factor <= 0.75
    assert all(h.search(f"k{i}") == i for i in range(500))
    assert h.insert("k7", 99) is False and h.search("k7") == 99     # overwrite
    assert h.update("k8", -1) and h.search("k8") == -1
    assert not h.update("missing", 1)
    assert h.delete("k9") and not h.delete("k9") and h.search("k9") is None
    assert len(h) == 499
    assert sorted(k for k, _ in h.items()) == sorted(set(f"k{i}" for i in range(500)) - {"k9"})


def test_hash_table_collisions_still_correct():
    h = HashTable(capacity=4)
    h.MAX_LOAD = 1000          # force long chains
    for i in range(50):
        h.insert(i, i * 2)
    assert h.longest_chain() > 1
    assert all(h.search(i) == i * 2 for i in range(50))
    assert h.delete(25) and h.search(25) is None


def test_hash_is_deterministic():
    assert fnv1a("express") == fnv1a("express")
    assert fnv1a("a") != fnv1a("b")


# ---------------------------------------------------------------- linked list
def test_doubly_linked_list_operations():
    d = DoublyLinkedList()
    n2 = d.append(2)
    d.append(3)
    d.prepend(1)
    assert d.to_list() == [1, 2, 3] and list(d.reversed()) == [3, 2, 1]
    assert d.remove(n2) == 2 and d.to_list() == [1, 3]
    assert d.pop_back() == 3 and d.pop_front() == 1 and len(d) == 0
    with pytest.raises(IndexError):
        d.pop_front()


def test_linked_list_bounded_history():
    d = DoublyLinkedList(max_length=3)
    for i in range(10):
        d.append(i)
    assert d.to_list() == [7, 8, 9]


# ---------------------------------------------------------------- heap
def test_heaps_order_and_invariant():
    rnd = random.Random(1)
    data = [rnd.randint(0, 1000) for _ in range(300)]
    mn, mx = MinHeap(), MaxHeap()
    for x in data:
        mn.push(x)
        mx.push(x)
        assert mn.is_valid() and mx.is_valid()
    assert [mn.pop() for _ in data] == sorted(data)
    assert [mx.pop() for _ in data] == sorted(data, reverse=True)
    with pytest.raises(IndexError):
        mn.pop()


def test_heapify_and_top_k():
    h = MinHeap(items=[5, 3, 9, 1, 7])
    assert h.is_valid() and h.peek() == 1
    assert top_k([4, 1, 9, 7, 3, 8], 3) == [9, 8, 7]
    assert top_k([1, 2], 5) == [2, 1]
    assert top_k([1, 2], 0) == []


# ---------------------------------------------------------------- BST
def test_bst_insert_search_traversals():
    t = BinarySearchTree()
    for k in [50, 30, 70, 20, 40, 60, 80]:
        t.insert(k, str(k))
    assert [k for k, _ in t.inorder()] == [20, 30, 40, 50, 60, 70, 80]
    assert [k for k, _ in t.preorder()] == [50, 30, 20, 40, 70, 60, 80]
    assert [k for k, _ in t.postorder()] == [20, 40, 30, 60, 80, 70, 50]
    assert t.search(60) == "60" and t.search(65) is None
    assert t.min_key() == 20 and t.max_key() == 80 and t.height() == 3
    assert t.insert(60, "x") is False and t.search(60) == "x" and len(t) == 7


def test_bst_delete_all_cases():
    t = BinarySearchTree()
    for k in [50, 30, 70, 20, 40, 60, 80, 65]:
        t.insert(k, k)
    assert t.delete(20)                       # leaf
    assert t.delete(70)                       # two children
    assert t.delete(50)                       # root with two children
    assert not t.delete(999)
    keys = [k for k, _ in t.inorder()]
    assert keys == sorted(keys) == [30, 40, 60, 65, 80]
    assert len(t) == 5


def test_bst_degenerate_chain_iterative_safe():
    t = BinarySearchTree()
    for k in range(3000):
        t.insert(k, k)
    assert t.height() == 3000
    assert len(t.inorder_iterative()) == 3000


# ---------------------------------------------------------------- sorting / searching
@pytest.mark.parametrize("name", list(SORTERS))
def test_sorters_match_python_sorted(name):
    sorter = SORTERS[name]
    rnd = random.Random(7)
    cases = [[], [1], [2, 1], list(range(50)), list(range(50, 0, -1)), [3] * 30,
             [rnd.randint(-50, 50) for _ in range(400)]]
    for data in cases:
        assert sorter(data) == sorted(data)
        assert sorter(data, reverse=True) == sorted(data, reverse=True)


@pytest.mark.parametrize("name", list(SORTERS))
def test_sorters_key_stability_and_no_mutation(name):
    data = [("b", 2), ("a", 1), ("c", 2), ("d", 1), ("e", 2)]
    snapshot = list(data)
    out = SORTERS[name](data, key=lambda t: t[1])
    assert data == snapshot
    assert [t[1] for t in out] == [1, 1, 2, 2, 2]
    if name in ("insertion", "merge"):          # stable sorts
        assert out == sorted(data, key=lambda t: t[1])


def test_sort_stats_are_recorded():
    st = SortStats()
    SORTERS["merge"](list(range(100, 0, -1)), stats=st)
    assert st.comparisons > 0
    ins = SortStats()
    SORTERS["insertion"](list(range(50)), stats=ins)
    assert ins.comparisons == 49                 # best case is linear


def test_quick_sort_large_sorted_input_no_blowup():
    data = list(range(5000))
    assert SORTERS["quick"](data) == data


def test_searches():
    arr = [1, 3, 5, 7, 9, 11]
    assert [binary_search(arr, x) for x in arr] == [0, 1, 2, 3, 4, 5]
    assert binary_search(arr, 4) == -1 and binary_search([], 1) == -1
    assert linear_search([4, 2, 9], 9) == 2 and linear_search([4, 2], 5) == -1
    assert lower_bound(arr, 6) == 3 and lower_bound(arr, 100) == 6 and lower_bound(arr, 0) == 0
    words = ["ax", "axios", "babel", "react"]
    assert lower_bound(words, "ax") == 0
    assert binary_search([(1, "a"), (2, "b")], 2, key=lambda t: t[0]) == 1
