from backend.structures.min_heap import MinHeap
from backend.structures.simple_queue import Queue


# time: O(V)
def _build_path(previous, start_id, goal_id):
    path = []
    current_id = goal_id
    while current_id is not None:
        path.append(current_id)
        if current_id == start_id:
            path.reverse()
            return path
        current_id = previous.get(current_id)
    return None


# time: O(V + E)
def bfs_route(graph, start_id, goal_id):
    if not graph.has_node(start_id) or not graph.has_node(goal_id):
        return None
    queue = Queue()
    queue.enqueue(start_id)
    previous = {start_id: None}
    while not queue.is_empty():
        current_id = queue.dequeue()
        if current_id == goal_id:
            return _build_path(previous, start_id, goal_id)
        for edge in graph.neighbors(current_id):
            if edge.neighbor_id not in previous:
                previous[edge.neighbor_id] = current_id
                queue.enqueue(edge.neighbor_id)
    return None


# time: O((V + E) log V)
def dijkstra_route(graph, start_id, goal_id):
    if not graph.has_node(start_id) or not graph.has_node(goal_id):
        return None
    distances = {start_id: 0}
    previous = {start_id: None}
    heap = MinHeap()
    heap.push(0, start_id)
    while not heap.is_empty():
        distance, current_id = heap.pop_min()
        if distance != distances.get(current_id):
            continue
        if current_id == goal_id:
            path = _build_path(previous, start_id, goal_id)
            return path, distance
        for edge in graph.neighbors(current_id):
            next_distance = distance + edge.distance_km
            if next_distance < distances.get(edge.neighbor_id, float("inf")):
                distances[edge.neighbor_id] = next_distance
                previous[edge.neighbor_id] = current_id
                heap.push(next_distance, edge.neighbor_id)
    return None


# time: O((V + E) log V)
def nearest_camp_route(graph, start_id, camps_by_node, people):
    if not graph.has_node(start_id):
        return None
    distances = {start_id: 0}
    previous = {start_id: None}
    heap = MinHeap()
    heap.push(0, start_id)
    while not heap.is_empty():
        distance, current_id = heap.pop_min()
        if distance != distances.get(current_id):
            continue
        for camp in camps_by_node.get(current_id, []):
            if camp["free_space"] >= people:
                return (
                    camp,
                    _build_path(previous, start_id, current_id),
                    distance,
                )
        for edge in graph.neighbors(current_id):
            next_distance = distance + edge.distance_km
            if next_distance < distances.get(edge.neighbor_id, float("inf")):
                distances[edge.neighbor_id] = next_distance
                previous[edge.neighbor_id] = current_id
                heap.push(next_distance, edge.neighbor_id)
    return None


# time: O(V + E)
def cut_off_nodes(graph, source_ids):
    queue = Queue()
    reached = set()
    for source_id in source_ids:
        if graph.has_node(source_id) and source_id not in reached:
            reached.add(source_id)
            queue.enqueue(source_id)
    while not queue.is_empty():
        current_id = queue.dequeue()
        for edge in graph.neighbors(current_id):
            if edge.neighbor_id not in reached:
                reached.add(edge.neighbor_id)
                queue.enqueue(edge.neighbor_id)
    cut_off = []
    for area_id in graph.adjacency:
        if area_id not in reached:
            cut_off.append(area_id)
    return cut_off
