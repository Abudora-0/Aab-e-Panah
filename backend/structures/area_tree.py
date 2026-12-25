from backend.models.area_node import AreaNode
from backend.structures.simple_queue import Queue
from backend.structures.stack import Stack


AREA_LEVELS = (
    "COUNTRY",
    "PROVINCE",
    "DISTRICT",
    "TEHSIL",
    "UNION_COUNCIL",
)


class AreaTree:
    # time: O(1)
    def __init__(self):
        self.root = None
        self.nodes = {}

    # time: O(n)
    def build_from_rows(self, rows):
        nodes = {}
        parent_ids = {}

        for row in rows:
            area_id, name, level, parent_id = row[:4]
            if area_id in nodes:
                raise ValueError("Area ids must be unique")
            if level not in AREA_LEVELS:
                raise ValueError("Unknown area level")
            node = AreaNode(area_id, name, level)
            if len(row) > 4:
                node.lat, node.lng = row[4:6]
                node.exposed_people, node.exposed_percent = row[6:8]
                node.exposed_from, node.pcode = row[8:10]
            nodes[area_id] = node
            parent_ids[area_id] = parent_id

        root = None
        for area_id, node in nodes.items():
            parent_id = parent_ids[area_id]
            if parent_id is None:
                if root is not None or node.level != "COUNTRY":
                    raise ValueError("The tree must have one COUNTRY root")
                root = node
                continue

            parent = nodes.get(parent_id)
            if parent is None:
                raise ValueError("Area parent does not exist")
            self._validate_child_level(parent.level, node.level)
            node.parent = parent
            parent.children.add_last(node)

        if nodes and root is None:
            raise ValueError("The tree must have one COUNTRY root")
        self.root = root
        self.nodes = nodes

    # time: O(1)
    def find(self, area_id):
        return self.nodes.get(area_id)

    # time: O(k), where k is the parent's number of children
    def add_child(self, parent_id, area_id, name, level):
        parent = self.find(parent_id)
        if parent is None:
            raise ValueError("Area parent does not exist")
        if area_id in self.nodes:
            raise ValueError("Area id already exists")
        self._validate_child_level(parent.level, level)

        for child in parent.children.to_list():
            if child.name == name:
                raise ValueError("Area name already exists under this parent")

        child = AreaNode(area_id, name, level, parent)
        parent.children.add_last(child)
        self.nodes[area_id] = child
        return child

    # time: O(h)
    def path_from_root(self, area_id):
        node = self.find(area_id)
        path = Stack()
        while node is not None:
            path.push(node)
            node = node.parent

        result = []
        while not path.is_empty():
            result.append(path.pop())
        return result

    # time: O(h)
    def depth_of(self, area_id):
        node = self.find(area_id)
        if node is None:
            return None

        depth = 0
        while node.parent is not None:
            depth += 1
            node = node.parent
        return depth

    # time: O(n)
    def preorder_ids(self, start_id):
        start = self.find(start_id)
        if start is None:
            return []

        result = []
        stack = Stack()
        stack.push(start)
        while not stack.is_empty():
            node = stack.pop()
            result.append(node.area_id)
            children = node.children.to_list()
            index = len(children) - 1
            while index >= 0:
                stack.push(children[index])
                index -= 1
        return result

    # time: O(n)
    def level_order_ids(self, start_id):
        start = self.find(start_id)
        if start is None:
            return []

        result = []
        queue = Queue()
        queue.enqueue(start)
        while not queue.is_empty():
            node = queue.dequeue()
            result.append(node.area_id)
            for child in node.children.to_list():
                queue.enqueue(child)
        return result

    # time: O(n)
    def subtree_ids(self, start_id):
        return self.preorder_ids(start_id)

    # time: O(1)
    def is_leaf(self, area_id):
        node = self.find(area_id)
        return node is not None and node.children.is_empty()

    # time: O(1)
    def count(self):
        return len(self.nodes)

    # time: O(k), where k is the parent's number of children
    def remove_leaf(self, area_id):
        node = self.find(area_id)
        if node is None or node.parent is None or not node.children.is_empty():
            return False

        removed = node.parent.children.remove_item(node)
        if not removed:
            return False
        del self.nodes[area_id]
        return True

    # time: O(1)
    @staticmethod
    def _validate_child_level(parent_level, child_level):
        if parent_level not in AREA_LEVELS or child_level not in AREA_LEVELS:
            raise ValueError("Unknown area level")
        parent_index = AREA_LEVELS.index(parent_level)
        if parent_index == len(AREA_LEVELS) - 1:
            raise ValueError("A UNION_COUNCIL cannot have children")
        if AREA_LEVELS[parent_index + 1] != child_level:
            raise ValueError("Child level must be directly below its parent")
