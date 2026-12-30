from backend.algorithms.sorting import merge_sort
from backend.database import area_repository
from backend.database import camp_repository
from backend.database import request_repository
from backend.structures.area_tree import AreaTree


CLEAR = "CLEAR"
WATCH = "WATCH"
FLOODED = "FLOODED"
STATUS_NAMES = (CLEAR, WATCH, FLOODED)
FLOODED_SEVERITY = 3

class DuplicateAreaError(ValueError):
    pass


class AreaService:
    def __init__(
        self,
        area_store=None,
        camp_store=None,
        request_store=None,
    ):
        self.area_store = area_store or area_repository
        self.camp_store = camp_store or camp_repository
        self.request_store = request_store or request_repository
        self.tree = AreaTree()
        self.loaded = False

    # time: O(n)
    def ensure_loaded(self):
        if not self.loaded:
            tree = AreaTree()
            tree.build_from_rows(self.area_store.load_all_areas())
            self.tree = tree
            self.loaded = True

    # time: O(n)
    def tree_as_dict(self, flooded_areas=()):
        self.ensure_loaded()
        if self.tree.root is None:
            return None
        statuses = self.area_statuses(flooded_areas)

        def make_branch(node):
            children = []
            for child in node.children.to_list():
                children.append(make_branch(child))
            status, flooded_count = statuses[node.area_id]
            return {
                "area_id": node.area_id,
                "name": node.name,
                "level": node.level,
                "pcode": node.pcode,
                "lat": node.lat,
                "lng": node.lng,
                "status": STATUS_NAMES[status],
                "flooded_count": flooded_count,
                "exposed_people": node.exposed_people,
                "exposed_percent": node.exposed_percent,
                "exposed_from": (
                    str(node.exposed_from) if node.exposed_from else None
                ),
                "children": children,
            }

        return make_branch(self.tree.root)

    # A place is under water when it, or an area containing it, is flooded.
    # time: O(h)
    def is_under_water(self, area_id, flooded_ids):
        if not flooded_ids:
            return False
        self.ensure_loaded()
        node = self.tree.find(area_id)
        while node is not None:
            if node.area_id in flooded_ids:
                return True
            node = node.parent
        return False

    # Every parent takes the worst status below it, so red leads down to the
    # flooded area. Backwards preorder finishes all children before a parent.
    # time: O(n)
    def area_statuses(self, flooded_areas):
        statuses = {}
        for area_id in self.tree.nodes:
            statuses[area_id] = [0, 0]
        for area_id, severity in flooded_areas:
            if area_id not in statuses:
                continue
            if severity >= FLOODED_SEVERITY:
                statuses[area_id] = [2, 1]
            elif statuses[area_id][0] == 0:
                statuses[area_id] = [1, 0]

        order = self.tree.preorder_ids(self.tree.root.area_id)
        for area_id in reversed(order):
            parent = self.tree.find(area_id).parent
            if parent is None:
                continue
            level, flooded_count = statuses[area_id]
            totals = statuses[parent.area_id]
            totals[0] = max(totals[0], level)
            totals[1] += flooded_count
        return statuses

    # time: O(n)
    def flat_list(self, level=None):
        self.ensure_loaded()
        if self.tree.root is None:
            return []

        results = []
        for area_id in self.tree.level_order_ids(self.tree.root.area_id):
            node = self.tree.find(area_id)
            if level is not None and node.level != level:
                continue
            path = self.tree.path_from_root(area_id)
            path_start = 0
            if len(path) > 1 and path[0].level == "COUNTRY":
                path_start = 1
            path_text = " / ".join(
                item.name for item in path[path_start:]
            )
            results.append(
                {
                    "area_id": node.area_id,
                    "name": node.name,
                    "level": node.level,
                    "path": path_text,
                }
            )
        return results

    # time: O(n)
    def report(self, area_id):
        self.ensure_loaded()
        node = self.tree.find(area_id)
        if node is None:
            return None

        camps_by_area = {}
        for camp in self.camp_store.load_all_camps():
            if camp.area_id is not None:
                camps_by_area.setdefault(camp.area_id, []).append(camp)

        requests_by_area = {}
        for request_item in self.request_store.load_waiting_requests():
            if request_item.area_id is not None:
                requests_by_area.setdefault(request_item.area_id, []).append(
                    request_item
                )

        report = self._build_report(node, camps_by_area, requests_by_area)
        report["path"] = [
            {"area_id": item.area_id, "name": item.name}
            for item in self.tree.path_from_root(area_id)
        ]
        return report

    # time: O(n)
    def add_area(self, name, level, parent_id, lat=None, lng=None):
        self.ensure_loaded()
        parent = self.tree.find(parent_id)
        if parent is None:
            raise ValueError("Area parent does not exist")
        AreaTree._validate_child_level(parent.level, level)
        if self.area_store.area_exists_by_name_and_parent(name, parent_id):
            raise DuplicateAreaError(
                "Area name already exists under this parent"
            )

        area_id = self.area_store.insert_area(
            name,
            level,
            parent_id,
            lat,
            lng,
        )
        # Another request may have reloaded the tree with this area in it.
        if self.tree.find(area_id) is None:
            self.tree.add_child(parent_id, area_id, name, level)
        node = self.tree.find(area_id)
        node.lat = lat
        node.lng = lng
        return node

    # time: O(n)
    def remove_leaf(self, area_id):
        self.ensure_loaded()
        return self.tree.remove_leaf(area_id)

    # time: O(n)
    def _build_report(self, node, camps_by_area, requests_by_area):
        camps = camps_by_area.get(node.area_id, [])
        children = []
        for child in node.children.to_list():
            children.append(
                self._build_report(child, camps_by_area, requests_by_area)
            )
        children = merge_sort(
            children,
            get_report_occupancy,
            descending=True,
        )

        total_capacity = 0
        current_occupancy = 0
        for camp in camps:
            total_capacity += camp.capacity
            current_occupancy += camp.current_occupancy

        camp_count = len(camps)
        waiting_requests = len(requests_by_area.get(node.area_id, []))
        for child in children:
            totals = child["totals"]
            camp_count += totals["camp_count"]
            total_capacity += totals["total_capacity"]
            current_occupancy += totals["current_occupancy"]
            waiting_requests += totals["waiting_requests"]

        occupancy_percent = 0
        if total_capacity > 0:
            occupancy_percent = round(current_occupancy / total_capacity * 100)

        camp_data = []
        for camp in camps:
            camp_data.append(
                {
                    "camp_id": camp.camp_id,
                    "name": camp.name,
                    "district": camp.district,
                    "capacity": camp.capacity,
                    "current_occupancy": camp.current_occupancy,
                    "free_space": camp.free_space(),
                    "area_id": camp.area_id,
                    "area_name": camp.area_name,
                }
            )

        child_summaries = []
        for child in children:
            child_summaries.append(
                {
                    "area_id": child["area_id"],
                    "name": child["name"],
                    "level": child["level"],
                    "totals": child["totals"],
                }
            )

        return {
            "area_id": node.area_id,
            "name": node.name,
            "level": node.level,
            "totals": {
                "camp_count": camp_count,
                "total_capacity": total_capacity,
                "current_occupancy": current_occupancy,
                "free_space": total_capacity - current_occupancy,
                "occupancy_percent": occupancy_percent,
                "waiting_requests": waiting_requests,
            },
            "camps": camp_data,
            "children": child_summaries,
        }


def get_report_occupancy(report):
    return report["totals"]["occupancy_percent"]
