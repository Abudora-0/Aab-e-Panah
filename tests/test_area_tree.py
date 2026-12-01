import sys
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))

from backend.structures.area_tree import AreaTree


failures = 0


def check(label, condition):
    global failures
    if condition:
        print("PASS:", label)
    else:
        print("FAIL:", label)
        failures += 1


def main():
    rows = [
        (1, "Pakistan", "COUNTRY", None),
        (2, "Sindh", "PROVINCE", 1),
        (3, "Punjab", "PROVINCE", 1),
        (4, "Dadu", "DISTRICT", 2),
        (5, "Mehar", "TEHSIL", 4),
        (6, "Mehar UC-1", "UNION_COUNCIL", 5),
        (7, "Mehar UC-2", "UNION_COUNCIL", 5),
    ]
    tree = AreaTree()
    tree.build_from_rows(rows)

    check("tree count", tree.count() == 7)
    check("find existing area", tree.find(4).name == "Dadu")
    check("find unknown area", tree.find(99) is None)
    check(
        "root first path order",
        [node.area_id for node in tree.path_from_root(6)] == [1, 2, 4, 5, 6],
    )
    check("root depth is zero", tree.depth_of(1) == 0)
    check("leaf depth", tree.depth_of(6) == 4)
    check(
        "preorder order",
        tree.preorder_ids(1) == [1, 2, 4, 5, 6, 7, 3],
    )
    check(
        "level order",
        tree.level_order_ids(1) == [1, 2, 3, 4, 5, 6, 7],
    )
    check("subtree order", tree.subtree_ids(4) == [4, 5, 6, 7])
    check("leaf detected", tree.is_leaf(6))
    check("non-leaf detected", not tree.is_leaf(5))

    added = tree.add_child(5, 8, "Mehar UC-3", "UNION_COUNCIL")
    check("child added", added.parent.area_id == 5 and tree.count() == 8)
    check("leaf removed", tree.remove_leaf(8) and tree.find(8) is None)
    check("parent cannot be removed", not tree.remove_leaf(5))
    check("unknown leaf cannot be removed", not tree.remove_leaf(99))

    for label, parent_id, area_id, level in (
        ("wrong level refused", 2, 9, "TEHSIL"),
        ("union council child refused", 6, 10, "COUNTRY"),
        ("unknown parent refused", 99, 11, "PROVINCE"),
    ):
        try:
            tree.add_child(parent_id, area_id, "Invalid", level)
            check(label, False)
        except ValueError:
            check(label, True)

    if failures == 0:
        print("ALL PASS")
    else:
        print(str(failures) + " checks failed")


if __name__ == "__main__":
    main()
