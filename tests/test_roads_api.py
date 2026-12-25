import os
import sys
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))
AUDIT_FILE = PROJECT_FOLDER / "logs" / "test_roads_api_audit.log"
os.environ["AUDIT_LOG_FILE"] = str(AUDIT_FILE)
AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
AUDIT_FILE.write_text("", encoding="utf-8")

import mysql.connector

from backend.app import app
from tests.admin_client import admin_client
from backend.app import area_service
from backend.app import audit_logger
from backend.app import road_service
from backend.app import undo_manager
from backend.database import road_repository
from backend.structures.road_graph import RoadGraph


failures = 0


def check(label, condition):
    global failures
    if condition:
        print("PASS:", label)
    else:
        print("FAIL:", label)
        failures += 1


def area_id(name, level):
    for row in area_service.area_store.load_all_areas():
        if row[1] == name and row[2] == level:
            return row[0]
    return None


def reset_graph():
    road_service.graph = RoadGraph()
    road_service.loaded = False


def main():
    global failures
    client = admin_client(app)
    created_road_id = None
    changed_road_ids = []
    undo_manager.clear()
    try:
        jhang = area_id("Jhang", "TEHSIL")
        gujrat = area_id("Gujrat", "TEHSIL")
        shorkot = area_id("Shorkot", "TEHSIL")
        pasrur = area_id("Pasrur", "TEHSIL")
        all_roads = road_service.road_store.load_all_roads()
        check("road network has 129 roads", len(all_roads) == 129)

        roads_response = client.get("/api/roads")
        check(
            "road list returns names and status",
            roads_response.status_code == 200
            and len(roads_response.json) == 129
            and "area_a_name" in roads_response.json[0]
            and len(roads_response.json[0]["path"]) > 1,
        )
        check(
            "invalid road JSON returns 400",
            client.post(
                "/api/roads",
                data="{",
                content_type="application/json",
            ).status_code == 400,
        )
        check(
            "same tehsil returns 400",
            client.post(
                "/api/roads",
                json={
                    "from_area_id": jhang,
                    "to_area_id": jhang,
                    "distance_km": 10,
                },
            ).status_code == 400,
        )
        district_id = area_id("Jhang", "DISTRICT")
        check(
            "non-tehsil returns 400",
            client.post(
                "/api/roads",
                json={
                    "from_area_id": jhang,
                    "to_area_id": district_id,
                    "distance_km": 10,
                },
            ).status_code == 400,
        )
        check(
            "distance zero returns 400",
            client.post(
                "/api/roads",
                json={
                    "from_area_id": gujrat,
                    "to_area_id": pasrur,
                    "distance_km": 0,
                },
            ).status_code == 400,
        )
        check(
            "distance above limit returns 400",
            client.post(
                "/api/roads",
                json={
                    "from_area_id": gujrat,
                    "to_area_id": pasrur,
                    "distance_km": 2001,
                },
            ).status_code == 400,
        )
        added = client.post(
            "/api/roads",
            json={
                "from_area_id": gujrat,
                "to_area_id": pasrur,
                "distance_km": 26,
            },
        )
        check("road creation succeeds", added.status_code == 201)
        if added.status_code == 201:
            created_road_id = added.json["road_id"]
            reverse_duplicate = client.post(
                "/api/roads",
                json={
                    "from_area_id": pasrur,
                    "to_area_id": gujrat,
                    "distance_km": 26,
                },
            )
            check(
                "reverse duplicate returns 409",
                reverse_duplicate.status_code == 409,
            )
            undo_response = client.post("/api/undo")
            check(
                "undo removes added road",
                undo_response.status_code == 200
                and road_repository.find_road(created_road_id) is None,
            )
            created_road_id = None

        jhang_shorkot_id = None
        for road in road_repository.load_all_roads():
            a_name = area_service.tree.find(road[1]).name
            b_name = area_service.tree.find(road[2]).name
            if {a_name, b_name} == {"Jhang", "Shorkot"}:
                jhang_shorkot_id = road[0]
                break
        blocked = client.post(
            "/api/roads/" + str(jhang_shorkot_id) + "/block"
        )
        check("blocking road succeeds", blocked.status_code == 200)
        changed_road_ids.append(jhang_shorkot_id)
        check(
            "blocking an already flooded road returns 409",
            client.post(
                "/api/roads/" + str(jhang_shorkot_id) + "/block"
            ).status_code == 409,
        )
        undo_block = client.post("/api/undo")
        check(
            "undo block restores open road",
            undo_block.status_code == 200
            and road_repository.find_road(jhang_shorkot_id)[4] == "OPEN",
        )
        check(
            "opening a flooded road succeeds",
            client.post(
                "/api/roads/" + str(jhang_shorkot_id) + "/block"
            ).status_code == 200
            and client.post(
                "/api/roads/" + str(jhang_shorkot_id) + "/open"
            ).status_code == 200,
        )
        changed_road_ids.append(jhang_shorkot_id)
        undo_manager.clear()
        for action_name in ("ADD_ROAD", "BLOCK_ROAD"):
            undo_manager.record_action(action_name, "999999", "Gone road")
            gone_undo = client.post("/api/undo")
            check(
                "undo of a missing road is skipped for " + action_name,
                gone_undo.status_code == 200
                and gone_undo.json["message"] == "Road was already gone"
                and undo_manager.count() == 0,
            )

        bahrain = area_id("Bahrain", "TEHSIL")
        barikot = area_id("Barikot", "TEHSIL")
        khawaza_khela = area_id("Khawaza Khela", "TEHSIL")
        route_url = (
            "/api/routes/safe?from=" + str(bahrain) + "&to=" + str(barikot)
        )
        first_routes = client.get(route_url).json
        check(
            "route search shows different BFS and Dijkstra choices",
            first_routes["shortest_distance"]["km"]
            < first_routes["fewest_roads"]["km"]
            and first_routes["same_route"] is False,
        )
        shortcut_id = None
        for road in road_repository.load_all_roads():
            if {road[1], road[2]} == {bahrain, khawaza_khela}:
                shortcut_id = road[0]
        client.post("/api/roads/" + str(shortcut_id) + "/block")
        changed_road_ids.append(shortcut_id)
        changed_routes = client.get(route_url).json
        check(
            "flooding a road makes the shortest route longer",
            changed_routes["shortest_distance"]["km"]
            > first_routes["shortest_distance"]["km"],
        )
        client.post("/api/roads/" + str(shortcut_id) + "/open")
        undo_manager.clear()

        shorkot_road_ids = []
        for road in road_repository.load_all_roads():
            endpoints = {road[1], road[2]}
            if shorkot in endpoints:
                road_id = road[0]
                if client.post("/api/roads/" + str(road_id) + "/block").status_code == 200:
                    shorkot_road_ids.append(road_id)
                    changed_road_ids.append(road_id)
        no_route = client.get(
            "/api/routes/safe?from=" + str(jhang)
            + "&to=" + str(shorkot)
        )
        cutoff = client.get("/api/roads/cut-off")
        check(
            "flooded tehsil is cut off from the source",
            no_route.status_code == 200
            and not no_route.json["fewest_roads"]["found"]
            and any(
                item["area_id"] == shorkot
                for item in cutoff.json["areas"]
            ),
        )
        for road_id in shorkot_road_ids:
            client.post("/api/roads/" + str(road_id) + "/open")
        undo_manager.clear()

        nearest = client.get(
            "/api/routes/nearest-camp?from=" + str(jhang)
            + "&people=100000"
        )
        check(
            "nearest camp reports no capacity",
            nearest.status_code == 200 and not nearest.json["found"],
        )
        check(
            "bad route numbers return 400",
            client.get("/api/routes/safe?from=no&to=2").status_code == 400
            and client.get("/api/routes/safe?from=1").status_code == 400,
        )
        check(
            "unknown area returns 404",
            client.get(
                "/api/routes/safe?from=999999999&to=" + str(jhang)
            ).status_code == 404,
        )
        check(
            "unknown road returns 404",
            client.post("/api/roads/999999999/block").status_code == 404,
        )
        check(
            "audit log records route searches",
            "| RUN_ROUTE |" in AUDIT_FILE.read_text(encoding="utf-8"),
        )
    except mysql.connector.Error as error:
        print("Database test failed:", error)
        failures += 1
    finally:
        if created_road_id is not None:
            road_repository.delete_road(created_road_id)
        for road_id in set(changed_road_ids):
            road = road_repository.find_road(road_id)
            if road is not None and road[4] != "OPEN":
                road_repository.update_road_status(road_id, "OPEN")
        undo_manager.clear()
        reset_graph()

    if failures == 0:
        print("ALL PASS")
    else:
        print(str(failures) + " checks failed")


if __name__ == "__main__":
    main()
