import sys
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))

from backend.algorithms.graph_search import (
    bfs_route,
    cut_off_nodes,
    dijkstra_route,
    nearest_camp_route,
)
from backend.structures.road_graph import RoadGraph


def check(label, condition):
    if condition:
        print("PASS:", label)
        return 0
    print("FAIL:", label)
    return 1


def build_sample_graph():
    graph = RoadGraph()
    for area_id in (1, 2, 3, 4, 5, 6):
        graph.add_node(area_id)
    graph.add_road(1, 1, 2, 30, "OPEN")
    graph.add_road(2, 2, 3, 14, "OPEN")
    graph.add_road(3, 3, 4, 35, "OPEN")
    graph.add_road(4, 1, 4, 90, "OPEN")
    graph.add_road(5, 1, 5, 18, "OPEN")
    graph.add_road(6, 5, 6, 25, "OPEN")
    return graph


def main():
    failures = 0
    graph = build_sample_graph()
    failures += check("graph node count", graph.node_count() == 6)
    failures += check("graph road count", graph.road_count() == 6)
    failures += check(
        "graph recognizes nodes",
        graph.has_node(1) and not graph.has_node(99),
    )
    failures += check(
        "neighbors omit flooded roads",
        len(graph.neighbors(1)) == 3,
    )
    graph.set_status(5, "FLOODED")
    failures += check(
        "flooded edge is not a neighbor",
        all(edge.road_id != 5 for edge in graph.neighbors(1)),
    )
    graph.set_status(5, "OPEN")

    fewest = bfs_route(graph, 1, 4)
    shortest = dijkstra_route(graph, 1, 4)
    failures += check("BFS finds fewest roads", fewest == [1, 4])
    failures += check(
        "Dijkstra finds shortest distance",
        shortest == ([1, 2, 3, 4], 79),
    )

    charsadda_pabbi = build_sample_graph()
    charsadda_pabbi.remove_road(1)
    charsadda_pabbi.remove_road(2)
    charsadda_pabbi.remove_road(3)
    charsadda_pabbi.remove_road(5)
    charsadda_pabbi.remove_road(6)
    charsadda_pabbi.add_road(20, 1, 2, 30, "OPEN")
    charsadda_pabbi.add_road(21, 2, 3, 14, "OPEN")
    charsadda_pabbi.add_road(22, 1, 3, 90, "OPEN")
    failures += check(
        "fewest roads and shortest distance differ",
        bfs_route(charsadda_pabbi, 1, 3) == [1, 3]
        and dijkstra_route(charsadda_pabbi, 1, 3) == ([1, 2, 3], 44),
    )
    failures += check(
        "start equal goal has zero distance",
        dijkstra_route(graph, 2, 2) == ([2], 0)
        and bfs_route(graph, 2, 2) == [2],
    )
    graph.set_status(1, "FLOODED")
    graph.set_status(2, "FLOODED")
    graph.set_status(3, "FLOODED")
    graph.set_status(4, "FLOODED")
    failures += check(
        "flooded roads can remove every route",
        bfs_route(graph, 1, 4) is None
        and dijkstra_route(graph, 1, 4) is None,
    )

    camp_graph = build_sample_graph()
    camp_result = nearest_camp_route(
        camp_graph,
        1,
        {
            2: [{"camp_id": 1, "free_space": 0}],
            3: [{"camp_id": 2, "free_space": 12}],
            4: [{"camp_id": 3, "free_space": 50}],
        },
        10,
    )
    failures += check(
        "nearest camp skips full camp",
        camp_result == (
            {"camp_id": 2, "free_space": 12},
            [1, 2, 3],
            44,
        ),
    )
    camp_graph.set_status(1, "FLOODED")
    camp_graph.set_status(2, "FLOODED")
    camp_graph.set_status(4, "FLOODED")
    failures += check(
        "cut-off nodes after flooding roads",
        cut_off_nodes(camp_graph, [1]) == [2, 3, 4],
    )
    if failures == 0:
        print("ALL PASS")
    return failures


if __name__ == "__main__":
    raise SystemExit(main())
