import os
import sys
from pathlib import Path

import mysql.connector

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))
os.environ["AUDIT_LOG_FILE"] = str(
    PROJECT_FOLDER / "logs" / "test_areas_api_audit.log"
)

from backend.app import app
from tests.admin_client import admin_client
from backend.app import area_service
from backend.app import request_service
from backend.database import camp_repository
from backend.database.db_connection import get_connection
from backend.structures.simple_queue import Queue


failures = 0


def check(label, condition):
    global failures
    if condition:
        print("PASS:", label)
    else:
        print("FAIL:", label)
        failures += 1


def get_area_id(name, level):
    for row in area_service.area_store.load_all_areas():
        if row[1] == name and row[2] == level:
            return row[0]
    return None


def delete_requests(request_ids):
    if not request_ids:
        return
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        for request_id in request_ids:
            cursor.execute(
                "DELETE FROM aid_requests WHERE request_id = %s",
                (request_id,),
            )
        connection.commit()
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def main():
    global failures
    client = admin_client(app)
    camp_ids = []
    request_ids = []

    try:
        tree_response = client.get("/api/areas/tree")
        check(
            "tree route returns Pakistan root",
            tree_response.status_code == 200
            and tree_response.json["name"] == "Pakistan",
        )

        areas_response = client.get("/api/areas")
        all_areas = areas_response.json
        check("flat list returns areas", areas_response.status_code == 200
              and len(all_areas) > 1)
        tehsil_response = client.get("/api/areas?level=TEHSIL")
        check(
            "flat list filters by level",
            tehsil_response.status_code == 200
            and all(item["level"] == "TEHSIL" for item in tehsil_response.json)
            and all(" / " in item["path"] for item in tehsil_response.json),
        )
        check(
            "bad level returns 400",
            client.get("/api/areas?level=VILLAGE").status_code == 400,
        )

        dadu_id = get_area_id("Dadu", "TEHSIL")
        mehar_id = get_area_id("Mehar", "TEHSIL")
        dadu_district_id = get_area_id("Dadu", "DISTRICT")
        camp_response = client.get(
            "/api/areas/" + str(dadu_id) + "/report"
        )
        dadu_camps = [
            camp for camp in camp_repository.load_all_camps()
            if camp.area_id == dadu_id
        ]
        expected_capacity = sum(camp.capacity for camp in dadu_camps)
        expected_occupancy = sum(
            camp.current_occupancy for camp in dadu_camps
        )
        check(
            "sample report matches database camps",
            camp_response.status_code == 200
            and camp_response.json["totals"]["camp_count"] == len(dadu_camps)
            and camp_response.json["totals"]["total_capacity"]
            == expected_capacity
            and camp_response.json["totals"]["current_occupancy"]
            == expected_occupancy,
        )
        root_id = tree_response.json["area_id"]
        root_response = client.get(
            "/api/areas/" + str(root_id) + "/report"
        )
        root_totals = root_response.json["totals"]
        child_totals = root_response.json["children"]
        check(
            "root totals equal province totals",
            all(
                root_totals[key]
                == sum(child["totals"][key] for child in child_totals)
                for key in (
                    "camp_count",
                    "total_capacity",
                    "current_occupancy",
                    "free_space",
                    "waiting_requests",
                )
            ),
        )
        check(
            "unknown area report returns 404",
            client.get("/api/areas/999999999/report").status_code == 404,
        )

        check(
            "wrong level returns 400",
            client.post(
                "/api/areas",
                json={
                    "name": "Wrong Level Test",
                    "level": "PROVINCE",
                    "parent_id": mehar_id,
                },
            ).status_code == 400,
        )
        check(
            "duplicate area returns 409",
            client.post(
                "/api/areas",
                json={
                    "name": "Mehar",
                    "level": "TEHSIL",
                    "parent_id": dadu_district_id,
                },
            ).status_code == 409,
        )
        check(
            "half a map point returns 400",
            client.post(
                "/api/areas",
                json={
                    "name": "Half Point UC",
                    "level": "UNION_COUNCIL",
                    "parent_id": mehar_id,
                    "lat": 27.2,
                },
            ).status_code == 400,
        )
        check(
            "unknown parent returns 404",
            client.post(
                "/api/areas",
                json={
                    "name": "Unknown Parent Test",
                    "level": "PROVINCE",
                    "parent_id": 999999999,
                },
            ).status_code == 404,
        )
        check(
            "area name control character returns 400",
            client.post(
                "/api/areas",
                json={
                    "name": "Bad\nArea",
                    "level": "UNION_COUNCIL",
                    "parent_id": mehar_id,
                },
            ).status_code == 400,
        )
        added_area = client.post(
            "/api/areas",
            json={
                "name": "API Test UC",
                "level": "UNION_COUNCIL",
                "parent_id": mehar_id,
            },
        )
        check("area creation succeeds", added_area.status_code == 201)
        if added_area.status_code == 201:
            undo_response = client.post("/api/undo")
            check(
                "undo removes added area",
                undo_response.status_code == 200
                and area_service.tree.find(
                    added_area.json["area_id"]
                ) is None,
            )

        camp_result = client.post(
            "/api/camps",
            json={
                "name": "Area Link Test Camp",
                "district": "Dadu",
                "capacity": 20,
                "area_id": mehar_id,
            },
        )
        check(
            "camp accepts a valid area",
            camp_result.status_code == 201
            and camp_result.json["area_id"] == mehar_id
            and camp_result.json["area_name"] == "Mehar",
        )
        if camp_result.status_code == 201:
            camp_ids.append(camp_result.json["camp_id"])

        request_result = client.post(
            "/api/requests",
            json={
                "area_name": "API Test Request",
                "needs": "water",
                "severity": 3,
                "area_id": mehar_id,
            },
        )
        check(
            "request accepts a valid area",
            request_result.status_code == 201
            and request_result.json["area_id"] == mehar_id
            and request_result.json["area_name"] == "API Test Request"
            and request_result.json["linked_area_name"] == "Mehar",
        )
        if request_result.status_code == 201:
            request_ids.append(request_result.json["request_id"])

        for endpoint, body in (
            (
                "/api/camps",
                {
                    "name": "Unknown Area Camp",
                    "district": "Dadu",
                    "capacity": 20,
                    "area_id": 999999999,
                },
            ),
            (
                "/api/requests",
                {
                    "area_name": "Unknown Area Request",
                    "needs": "water",
                    "severity": 2,
                    "area_id": 999999999,
                },
            ),
        ):
            check(
                "unknown linked area returns 404",
                client.post(endpoint, json=body).status_code == 404,
            )

        for endpoint, body in (
            (
                "/api/camps",
                {
                    "name": "Wrong Level Camp",
                    "district": "Dadu",
                    "capacity": 20,
                    "area_id": dadu_district_id,
                },
            ),
            (
                "/api/requests",
                {
                    "area_name": "Wrong Level Request",
                    "needs": "water",
                    "severity": 2,
                    "area_id": dadu_district_id,
                },
            ),
        ):
            check(
                "wrong linked area level returns 400",
                client.post(endpoint, json=body).status_code == 400,
            )

        old_request = client.post(
            "/api/requests",
            json={"area_name": "Old Request", "needs": "food", "severity": 1},
        )
        check(
            "old request without area still works",
            old_request.status_code == 201
            and old_request.json["area_name"] == "Old Request"
            and old_request.json["area_id"] is None,
        )
        if old_request.status_code == 201:
            request_ids.append(old_request.json["request_id"])
    except mysql.connector.Error as error:
        print("Database test failed:", error)
        failures += 1
    finally:
        for camp_id in camp_ids:
            camp_repository.delete_camp(camp_id)
        delete_requests(request_ids)
        request_service.requests = Queue()
        request_service.loaded = False
        request_service.load_waiting_from_database()

    if failures == 0:
        print("ALL PASS")
    else:
        print(str(failures) + " checks failed")


if __name__ == "__main__":
    main()
