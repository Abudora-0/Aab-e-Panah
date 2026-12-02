import sys
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))

from backend.structures.min_heap import MinHeap


def check(label, condition):
    if condition:
        print("PASS:", label)
        return 0
    print("FAIL:", label)
    return 1


def main():
    failures = 0
    heap = MinHeap()
    failures += check("empty heap has no minimum", heap.pop_min() is None)
    failures += check("empty heap peek returns none", heap.peek_min() is None)

    heap.push(4, 40)
    heap.push(1, 10)
    heap.push(3, 30)
    failures += check("peek reads minimum", heap.peek_min() == (1, 10))
    failures += check(
        "pop order follows key",
        [heap.pop_min(), heap.pop_min(), heap.pop_min()]
        == [(1, 10), (3, 30), (4, 40)],
    )

    heap.push(5, 9)
    heap.push(5, 2)
    heap.push(5, 7)
    failures += check(
        "ties use smaller value",
        [heap.pop_min(), heap.pop_min(), heap.pop_min()]
        == [(5, 2), (5, 7), (5, 9)],
    )
    values = [31, 4, 18, 2, 27, 11, 6, 40, 1, 23]
    for value in values:
        heap.push(value, value)
    failures += check(
        "many values pop in ascending order",
        [heap.pop_min()[0] for _ in values]
        == [1, 2, 4, 6, 11, 18, 23, 27, 31, 40],
    )
    failures += check("heap is empty after final pop", heap.is_empty())
    failures += check("empty heap size is zero", heap.size() == 0)
    if failures == 0:
        print("ALL PASS")
    return failures


if __name__ == "__main__":
    raise SystemExit(main())
