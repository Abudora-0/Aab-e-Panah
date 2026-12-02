from backend.structures.linked_list import LinkedList


class Edge:
    # time: O(1)
    def __init__(self, neighbor_id, road_id, distance_km, status):
        self.neighbor_id = neighbor_id
        self.road_id = road_id
        self.distance_km = distance_km
        self.status = status


class RoadGraph:
    # time: O(1)
    def __init__(self):
        self.adjacency = {}

    # time: O(1)
    def add_node(self, area_id):
        if area_id not in self.adjacency:
            self.adjacency[area_id] = LinkedList()

    # time: O(V + E)
    def add_road(self, road_id, a_id, b_id, distance_km, status):
        self.add_node(a_id)
        self.add_node(b_id)
        self._remove_road_edges(road_id)
        self.adjacency[a_id].add_last(
            Edge(b_id, road_id, distance_km, status)
        )
        self.adjacency[b_id].add_last(
            Edge(a_id, road_id, distance_km, status)
        )

    # time: O(E)
    def set_status(self, road_id, status):
        found = False
        for edges in self.adjacency.values():
            for edge in edges.to_list():
                if edge.road_id == road_id:
                    edge.status = status
                    found = True
        return found

    # time: O(E)
    def remove_road(self, road_id):
        return self._remove_road_edges(road_id)

    # time: O(E)
    def _remove_road_edges(self, road_id):
        removed = False
        for edges in self.adjacency.values():
            for edge in edges.to_list():
                if edge.road_id == road_id:
                    edges.remove_item(edge)
                    removed = True
        return removed

    # time: O(E)
    def remove_node(self, area_id):
        if area_id not in self.adjacency:
            return False
        for edge in self.adjacency[area_id].to_list():
            self.remove_road(edge.road_id)
        del self.adjacency[area_id]
        return True

    # time: O(degree)
    def neighbors(self, area_id):
        result = []
        edges = self.adjacency.get(area_id)
        if edges is None:
            return result
        for edge in edges.to_list():
            if edge.status == "OPEN":
                result.append(edge)
        return result

    # time: O(E)
    def road_count(self):
        count = 0
        for edges in self.adjacency.values():
            count += edges.size()
        return count // 2

    # time: O(1)
    def node_count(self):
        return len(self.adjacency)

    # time: O(1)
    def has_node(self, area_id):
        return area_id in self.adjacency

    # time: O(E)
    def all_edges(self):
        result = []
        for edges in self.adjacency.values():
            result.extend(edges.to_list())
        return result
