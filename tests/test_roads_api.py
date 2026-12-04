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
    client = app.test_client()
    created_road_id = None
    changed_road_ids = []
    undo_manager.clear()
    try:
        charsadda = area_id("Charsadda", "TEHSIL")
        tangi = area_id("Tangi", "TEHSIL")
        shabqadar = area_id("Shabqadar", "TEHSIL")
        pabbi = area_id("Pabbi", "TEHSIL")
        charsadda_nowshera = road_service.road_store.load_all_roads()
        check("sample road network has 22 roads", len(charsadda_nowshera) == 22)

        roads_response = client.get("/api/roads")
        check(
            "road list returns names and status",
            roads_response.status_code == 200
            and len(roads_response.json) == 22
            and "area_a_name" in roads_response.json[0]
            and roads_response.json[0]["status"] == "OPEN",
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
                    "from_area_id": charsadda,
                    "to_area_id": charsadda,
                    "distance_km": 10,
                },
            ).status_code == 400,
        )
        district_id = area_id("Charsadda", "DISTRICT")
        check(
            "non-tehsil returns 400",
            client.post(
                "/api/roads",
                json={
                    "from_area_id": charsadda,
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
                    "from_area_id": tangi,
                    "to_area_id": area_id("Nowshera", "TEHSIL"),
                    "distance_km": 0,
                },
            ).status_code == 400,
        )
        check(
            "distance above limit returns 400",
            client.post(
                "/api/roads",
                json={
                    "from_area_id": tangi,
                    "to_area_id": area_id("Nowshera", "TEHSIL"),
                    "distance_km": 2001,
                },
            ).status_code == 400,
        )
        added = client.post(
            "/api/roads",
            json={
                "from_area_id": tangi,
                "to_area_id": area_id("Nowshera", "TEHSIL"),
                "distance_km": 26,
            },
        )
        check("road creation succeeds", added.status_code == 201)
        if added.status_code == 201:
            created_road_id = added.json["road_id"]
            reverse_duplicate = client.post(
                "/api/roads",
                json={
                    "from_area_id": area_id("Nowshera", "TEHSIL"),
                    "to_area_id": tangi,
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

        charsadda_nowshera_id = None
        for road in road_repository.load_all_roads():
            a_name = area_service.tree.find(road[1]).name
            b_name = area_service.tree.find(road[2]).name
            if {a_name, b_name} == {"Charsadda", "Nowshera"}:
                charsadda_nowshera_id = road[0]
                break
        blocked = client.post(
            "/api/roads/" + str(charsadda_nowshera_id) + "/block"
        )
        check("blocking road succeeds", blocked.status_code == 200)
        changed_road_ids.append(charsadda_nowshera_id)
        check(
            "blocking an already flooded road returns 409",
            client.post(
                "/api/roads/" + str(charsadda_nowshera_id) + "/block"
            ).status_code == 409,
        )
        undo_block = client.post("/api/undo")
        check(
            "undo block restores open road",
            undo_block.status_code == 200
            and road_repository.find_road(charsadda_nowshera_id)[4] == "OPEN",
        )
        check(
            "opening a flooded road succeeds",
            client.post(
                "/api/roads/" + str(charsadda_nowshera_id) + "/block"
            ).status_code == 200
            and client.post(
                "/api/roads/" + str(charsadda_nowshera_id) + "/open"
            ).status_code == 200,
        )
        changed_road_ids.append(charsadda_nowshera_id)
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

        first_routes = client.get(
            "/api/routes/safe?from=" + str(charsadda) + "&to=" + str(pabbi)
        )
        check(
            "route search shows different BFS and Dijkstra choices",
            first_routes.status_code == 200
            and first_routes.json["fewest_roads"]["km"] == 90
            and first_routes.json["shortest_distance"]["km"] == 44
            and first_routes.json["same_route"] is False,
        )
        client.post("/api/roads/" + str(charsadda_nowshera_id) + "/block")
        changed_road_ids.append(charsadda_nowshera_id)
        changed_routes = client.get(
            "/api/routes/safe?from=" + str(charsadda) + "&to=" + str(pabbi)
        )
        check(
            "flooding a connection changes route results",
            changed_routes.status_code == 200
            and changed_routes.json["fewest_roads"]["km"] == 90
            and changed_routes.json["shortest_distance"]["km"] == 90,
        )
        client.post("/api/roads/" + str(charsadda_nowshera_id) + "/open")
        undo_manager.clear()

        shabqadar_road_ids = []
        for road in road_repository.load_all_roads():
            endpoints = {road[1], road[2]}
            if shabqadar in endpoints:
                road_id = road[0]
                if client.post("/api/roads/" + str(road_id) + "/block").status_code == 200:
                    shabqadar_road_ids.append(road_id)
                    changed_road_ids.append(road_id)
        no_route = client.get(
            "/api/routes/safe?from=" + str(charsadda)
            + "&to=" + str(shabqadar)
        )
        cutoff = client.get("/api/roads/cut-off")
        check(
            "flooded tehsil is cut off from the source",
            no_route.status_code == 200
            and not no_route.json["fewest_roads"]["found"]
            and any(
                item["area_id"] == shabqadar
                for item in cutoff.json["areas"]
            ),
        )
        for road_id in shabqadar_road_ids:
            client.post("/api/roads/" + str(road_id) + "/open")
        undo_manager.clear()

        nearest = client.get(
            "/api/routes/nearest-camp?from=" + str(charsadda)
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
                "/api/routes/safe?from=999999999&to=" + str(charsadda)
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
