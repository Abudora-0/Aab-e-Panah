import json

from backend.algorithms.graph_search import (
    bfs_route,
    cut_off_nodes,
    dijkstra_route,
    nearest_camp_route,
)
from backend.database import camp_repository
from backend.database import road_repository
from backend.logging_tools.actor import current_actor
from backend.structures.road_graph import RoadGraph


class RoadValidationError(ValueError):
    pass


class RoadConflictError(ValueError):
    pass


class RoadNotFoundError(ValueError):
    pass


class RoadService:
    def __init__(
        self,
        area_service,
        road_store=None,
        camp_store=None,
        audit_logger=None,
        undo_manager=None,
    ):
        self.area_service = area_service
        self.road_store = road_store or road_repository
        self.camp_store = camp_store or camp_repository
        self.audit_logger = audit_logger
        self.undo_manager = undo_manager
        self.graph = RoadGraph()
        self.paths = {}
        self.loaded = False

    # time: O(V + E)
    def ensure_loaded(self):
        if self.loaded:
            return
        self.area_service.ensure_loaded()
        graph = RoadGraph()
        paths = {}
        for area_id, node in self.area_service.tree.nodes.items():
            if node.level == "TEHSIL":
                graph.add_node(area_id)
        for row in self.road_store.load_all_roads():
            graph.add_road(*row[:5])
            if len(row) > 5 and row[5]:
                paths[row[0]] = json.loads(row[5])
        self.graph = graph
        self.paths = paths
        self.loaded = True

    # time: O(V + E)
    def list_roads(self):
        self.ensure_loaded()
        roads = []
        seen = set()
        for area_id, edges in self.graph.adjacency.items():
            for edge in edges.to_list():
                if edge.road_id in seen:
                    continue
                seen.add(edge.road_id)
                roads.append(self._road_to_dict(area_id, edge))
        return roads

    # time: O(V + E)
    def add_road(self, from_id, to_id, distance_km):
        self.ensure_loaded()
        from_node = self.area_service.tree.find(from_id)
        to_node = self.area_service.tree.find(to_id)
        if from_node is None or to_node is None:
            raise RoadNotFoundError("Area not found")
        if from_node.level != "TEHSIL" or to_node.level != "TEHSIL":
            raise RoadValidationError("Both areas must be tehsils")
        if from_id == to_id:
            raise RoadValidationError("A road must connect two different tehsils")
        if (isinstance(distance_km, bool) or not isinstance(distance_km, int)
                or distance_km < 1 or distance_km > 2000):
            raise RoadValidationError(
                "Distance must be a whole number from 1 to 2000"
            )
        area_a_id = min(from_id, to_id)
        area_b_id = max(from_id, to_id)
        if self.road_store.road_exists_between(area_a_id, area_b_id):
            raise RoadConflictError("A road already connects these tehsils")
        road_id = self.road_store.insert_road(
            area_a_id,
            area_b_id,
            distance_km,
        )
        self.graph.add_road(
            road_id,
            area_a_id,
            area_b_id,
            distance_km,
            "OPEN",
        )
        details = from_node.name + " to " + to_node.name
        if self.undo_manager is not None:
            self.undo_manager.record_action(
                "ADD_ROAD",
                str(road_id),
                details,
            )
        if self.audit_logger is not None:
            self.audit_logger.log_action(
                current_actor(),
                "ADD_ROAD",
                str(road_id),
                "Added road " + details,
            )
        return self._road_by_id(road_id)

    # time: O(E)
    def block_road(self, road_id):
        self.ensure_loaded()
        road = self.road_store.find_road(road_id)
        if road is None:
            raise RoadNotFoundError("Road not found")
        if road[4] == "FLOODED":
            raise RoadConflictError("Road is already flooded")
        if not self.road_store.update_road_status(road_id, "FLOODED"):
            raise RoadNotFoundError("Road not found")
        self.graph.set_status(road_id, "FLOODED")
        details = self._road_names(road[1], road[2])
        if self.undo_manager is not None:
            self.undo_manager.record_action(
                "BLOCK_ROAD",
                str(road_id),
                details,
            )
        if self.audit_logger is not None:
            self.audit_logger.log_action(
                current_actor(),
                "BLOCK_ROAD",
                str(road_id),
                "Blocked road " + details,
            )
        return self._road_by_id(road_id)

    # time: O(E)
    def open_road(self, road_id):
        self.ensure_loaded()
        road = self.road_store.find_road(road_id)
        if road is None:
            raise RoadNotFoundError("Road not found")
        if road[4] == "OPEN":
            raise RoadConflictError("Road is already open")
        if not self.road_store.update_road_status(road_id, "OPEN"):
            raise RoadNotFoundError("Road not found")
        self.graph.set_status(road_id, "OPEN")
        details = self._road_names(road[1], road[2])
        if self.undo_manager is not None:
            self.undo_manager.record_action(
                "UNBLOCK_ROAD",
                str(road_id),
                details,
            )
        if self.audit_logger is not None:
            self.audit_logger.log_action(
                current_actor(),
                "UNBLOCK_ROAD",
                str(road_id),
                "Opened road " + details,
            )
        return self._road_by_id(road_id)

    # time: O(V + E)
    def safe_routes(self, from_area_id, to_area_id):
        self.ensure_loaded()
        start_id = self._resolve_tehsil(from_area_id)
        goal_id = self._resolve_tehsil(to_area_id)
        fewest_path = bfs_route(self.graph, start_id, goal_id)
        shortest = dijkstra_route(self.graph, start_id, goal_id)
        if fewest_path is None:
            return {
                "fewest_roads": None,
                "shortest_distance": None,
            }
        fewest_km = self._path_distance(fewest_path)
        return {
            "fewest_roads": (fewest_path, len(fewest_path) - 1, fewest_km),
            "shortest_distance": (
                shortest[0],
                len(shortest[0]) - 1,
                shortest[1],
            ),
        }

    # time: O((V + E) log V)
    def nearest_camp(self, from_area_id, people, flooded_ids=()):
        self.ensure_loaded()
        start_id = self._resolve_tehsil(from_area_id)
        camps_by_node = {}
        camps_without_area = False
        has_room = False
        for camp in self.camp_store.load_all_camps():
            if camp.area_id is None:
                camps_without_area = True
                continue
            node_id = self._resolve_camp_node(camp.area_id)
            if (node_id is None
                    or self.area_service.is_under_water(camp.area_id, flooded_ids)):
                continue
            if camp.free_space() >= people:
                has_room = True
            camps_by_node.setdefault(node_id, []).append(
                {
                    "camp_id": camp.camp_id,
                    "name": camp.name,
                    "free_space": camp.free_space(),
                }
            )
        result = nearest_camp_route(
            self.graph,
            start_id,
            camps_by_node,
            people,
        )
        return result, camps_without_area, has_room

    # time: O(V + E + C)
    def cut_off_areas(self, flooded_ids=()):
        self.ensure_loaded()
        source_ids = []
        for camp in self.camp_store.load_all_camps():
            if camp.area_id is None or camp.free_space() <= 0:
                continue
            node_id = self._resolve_camp_node(camp.area_id)
            if (node_id is not None
                    and not self.area_service.is_under_water(
                        camp.area_id, flooded_ids)):
                source_ids.append(node_id)
        cut_off_ids = set(cut_off_nodes(self.graph, source_ids))
        areas = []
        for area_id, node in self.area_service.tree.nodes.items():
            if area_id not in cut_off_ids:
                continue
            path = self.area_service.tree.path_from_root(area_id)
            areas.append(
                {
                    "area_id": area_id,
                    "name": node.name,
                    "path": " / ".join(
                        item.name for item in path if item.level != "COUNTRY"
                    ),
                }
            )
        return areas

    # time: O(1)
    def add_tehsil_node(self, area_id):
        self.ensure_loaded()
        self.graph.add_node(area_id)

    # time: O(E)
    def remove_tehsil_node(self, area_id):
        self.ensure_loaded()
        self.graph.remove_node(area_id)

    # time: O(V + E)
    def set_road_status(self, road_id, status):
        self.ensure_loaded()
        road = self.road_store.find_road(road_id)
        if road is None:
            raise RoadNotFoundError("Road not found")
        if not self.road_store.update_road_status(road_id, status):
            raise RoadNotFoundError("Road not found")
        self.graph.set_status(road_id, status)
        return road

    # time: O(V + E)
    def delete_road(self, road_id):
        self.ensure_loaded()
        if not self.road_store.delete_road(road_id):
            raise RoadNotFoundError("Road not found")
        self.graph.remove_road(road_id)

    # time: O(V)
    def _resolve_tehsil(self, area_id):
        node = self.area_service.tree.find(area_id)
        if node is None:
            raise RoadNotFoundError("Area not found")
        if node.level == "UNION_COUNCIL":
            node = node.parent
        if node is None or node.level != "TEHSIL":
            raise RoadValidationError(
                "Area must be a tehsil or union council"
            )
        return node.area_id

    # time: O(V)
    def _resolve_camp_node(self, area_id):
        node = self.area_service.tree.find(area_id)
        if node is None:
            return None
        if node.level == "UNION_COUNCIL":
            node = node.parent
        if node is None or node.level != "TEHSIL":
            return None
        return node.area_id

    # time: O(E)
    def _path_distance(self, path):
        distance = 0
        index = 1
        while index < len(path):
            current_id = path[index - 1]
            next_id = path[index]
            for edge in self.graph.neighbors(current_id):
                if edge.neighbor_id == next_id:
                    distance += edge.distance_km
                    break
            index += 1
        return distance

    # time: O(E)
    def _road_by_id(self, road_id):
        for road in self.list_roads():
            if road["road_id"] == road_id:
                return road
        return None

    # time: O(V)
    def _road_names(self, a_id, b_id):
        a_node = self.area_service.tree.find(a_id)
        b_node = self.area_service.tree.find(b_id)
        return a_node.name + " to " + b_node.name

    # time: O(1)
    def _road_to_dict(self, area_id, edge):
        a_id = min(area_id, edge.neighbor_id)
        b_id = max(area_id, edge.neighbor_id)
        return {
            "road_id": edge.road_id,
            "area_a_id": a_id,
            "area_a_name": self.area_service.tree.find(a_id).name,
            "area_b_id": b_id,
            "area_b_name": self.area_service.tree.find(b_id).name,
            "distance_km": edge.distance_km,
            "status": edge.status,
            "path": self.paths.get(edge.road_id),
        }
