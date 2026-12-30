import os
import secrets
import sys
from pathlib import Path

import mysql.connector

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))
os.environ["AUDIT_LOG_FILE"] = str(
    PROJECT_FOLDER / "logs" / "test_reports_audit.log"
)

from backend.app import app, area_service, undo_manager
from backend.database import report_repository, road_repository
from backend.database.db_connection import open_cursor
from tests.admin_client import admin_client


failures = 0


def check(label, condition):
    global failures
    if condition:
        print("PASS:", label)
    else:
        print("FAIL:", label)
        failures += 1


# Every client gets its own address, so the server sees different people.
def public_client():
    client = app.test_client()
    client.environ_base["REMOTE_ADDR"] = "test-" + secrets.token_hex(8)
    return client


def area_id(name, level):
    for row in area_service.area_store.load_all_areas():
        if row[1] == name and row[2] == level:
            return row[0]
    return None


def find_node(node, wanted_id):
    if node["area_id"] == wanted_id:
        return node
    for child in node["children"]:
        found = find_node(child, wanted_id)
        if found is not None:
            return found
    return None


def report_id_for(code):
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT report_id FROM flood_reports WHERE tracking_code = %s",
            (code,),
        )
        return cursor.fetchone()[0]


def main():
    global failures
    admin = admin_client(app)
    codes = []
    blocked_road_id = None
    undo_manager.clear()

    def send(client, **changes):
        body = {
            "kind": "AREA_FLOOD",
            "area_id": topi_id,
            "details": "Water is in the street",
            "severity": 4,
        }
        body.update(changes)
        response = client.post("/api/reports", json=body)
        if response.status_code == 201:
            code = response.json["tracking_code"]
            if code not in codes:
                codes.append(code)
        return response

    def listed(code):
        wanted = report_id_for(code)
        for item in admin.get("/api/reports").json["pending"]:
            if item["report_id"] == wanted:
                return item
        return None

    try:
        topi_id = area_id("Topi", "TEHSIL")
        topi = None
        for row in area_service.area_store.load_all_areas():
            if row[0] == topi_id:
                topi = row
        first_person = public_client()

        for label, changes in (
            ("unknown kind", {"kind": "PARTY"}),
            ("empty details", {"details": "  "}),
            ("long details", {"details": "x" * 201}),
            ("line break", {"details": "one\ntwo"}),
            ("severity six", {"severity": 6}),
            ("severity as text", {"severity": "5"}),
            ("true as severity", {"severity": True}),
            ("no place", {"area_id": None}),
            ("district as area", {"area_id": area_id("Swabi", "DISTRICT")}),
            ("unknown area", {"area_id": 999999999}),
            ("bad phone", {"phone": "call me"}),
            ("bad location", {"lat": 200, "lng": 70}),
            ("half a location", {"lat": 30}),
            ("zero people", {"people": 0}),
            ("blocked road without a road", {"kind": "ROAD_BLOCKED"}),
        ):
            check(label + " is refused",
                  send(first_person, **changes).status_code == 400)
        check("report without JSON is refused",
              first_person.post("/api/reports", data="{").status_code == 400)

        weak = send(first_person)
        check("report needs no sign in", weak.status_code == 201)
        weak_code = weak.json["tracking_code"]
        check("sending it twice returns the same code",
              send(first_person).json["tracking_code"] == weak_code)
        check("report starts as pending",
              first_person.get("/api/reports/track/" + weak_code.lower())
              .json["status"] == "PENDING")
        check("unknown code returns 404",
              first_person.get("/api/reports/track/NOPE").status_code == 404)

        weak_score = listed(weak_code)["score"]
        strong_code = send(
            public_client(),
            phone="0300 1234567",
            lat=topi[4],
            lng=topi[5],
        ).json["tracking_code"]
        strong = listed(strong_code)
        check("matching location and phone raise the score",
              strong["score"] > listed(weak_code)["score"])
        check("a second person raises the first score",
              listed(weak_code)["score"] > weak_score)
        far = listed(
            send(public_client(), lat=24.86, lng=67.01).json["tracking_code"]
        )
        check("a phone far away is flagged",
              any(not reason["good"] for reason in far["reasons"]))

        urgent_code = send(
            public_client(), severity=5, details="People on the roof"
        ).json["tracking_code"]
        pending = admin.get("/api/reports").json["pending"]
        keys = [(-item["severity"], -item["score"], item["report_id"])
                for item in pending]
        check("review list is in priority order", keys == sorted(keys))
        order = [item["report_id"] for item in pending]
        check("severe report comes before an earlier mild one",
              order.index(report_id_for(urgent_code))
              < order.index(report_id_for(weak_code)))

        weak_url = "/api/reports/" + str(report_id_for(weak_code))
        check("approving works", admin.post(weak_url + "/approve").status_code == 200)
        check("approving twice returns 409",
              admin.post(weak_url + "/approve").status_code == 409)
        check("rejecting an approved report returns 409",
              admin.post(weak_url + "/reject").status_code == 409)
        tree = first_person.get("/api/areas/tree").json
        check("approved flood marks the area",
              find_node(tree, topi_id)["status"] == "FLOODED")
        check("parents take the worst status below",
              find_node(tree, area_id("Swabi", "DISTRICT"))["status"] == "FLOODED"
              and tree["status"] == "FLOODED")
        admin.post(weak_url + "/resolve")
        tree = first_person.get("/api/areas/tree").json
        check("closing the flood clears the area",
              find_node(tree, topi_id)["status"] == "CLEAR")

        liar = public_client()
        fake_code = send(liar, details="Fake one").json["tracking_code"]
        admin.post("/api/reports/" + str(report_id_for(fake_code)) + "/reject")
        second_fake = listed(
            send(liar, details="Another one").json["tracking_code"]
        )
        check("an earlier false report lowers trust",
              any("false report" in reason["text"]
                  for reason in second_fake["reasons"]))

        for road in road_repository.load_all_roads():
            if road[4] == "OPEN":
                road_id = road[0]
                break
        road_code = send(
            public_client(), kind="ROAD_BLOCKED", road_id=road_id
        ).json["tracking_code"]
        admin.post("/api/reports/" + str(report_id_for(road_code)) + "/approve")
        blocked_road_id = road_id
        check("approved road report blocks the road",
              road_repository.find_road(road_id)[4] == "FLOODED")
        admin.post("/api/undo")
        check("undo opens that road again",
              road_repository.find_road(road_id)[4] == "OPEN")

        second_code = send(
            public_client(), kind="ROAD_BLOCKED", road_id=road_id,
            details="Bridge is under water",
        ).json["tracking_code"]
        admin.post("/api/reports/" + str(report_id_for(second_code)) + "/approve")
        first_url = "/api/reports/" + str(report_id_for(road_code))
        admin.post(first_url + "/resolve")
        check("road stays blocked while another report names it",
              road_repository.find_road(road_id)[4] == "FLOODED")
        admin.post("/api/reports/" + str(report_id_for(second_code)) + "/resolve")
        check("closing the last road report opens the road",
              road_repository.find_road(road_id)[4] == "OPEN")

        camp = None
        for item in first_person.get("/api/camps").json:
            if item["area_id"] is not None and item["free_space"] > 0:
                camp = item
                break
        nearest_url = ("/api/routes/nearest-camp?people=1&from="
                       + str(camp["area_id"]))
        check("a camp in your own area is offered",
              first_person.get(nearest_url).json["camp"]["id"] == camp["camp_id"])
        flood_code = send(
            public_client(), area_id=camp["area_id"], severity=5,
            details="Camp ground is under water",
        ).json["tracking_code"]
        admin.post("/api/reports/" + str(report_id_for(flood_code)) + "/approve")
        offered = first_person.get(nearest_url).json
        check("a flooded camp is never offered",
              not offered["found"] or offered["camp"]["id"] != camp["camp_id"])
        check("a flooded camp is marked",
              any(item["camp_id"] == camp["camp_id"] and item["flooded"]
                  for item in first_person.get("/api/camps").json))
        admin.post("/api/reports/" + str(report_id_for(flood_code)) + "/resolve")
        check("the camp is offered again once the water is gone",
              first_person.get(nearest_url).json["camp"]["id"] == camp["camp_id"])

        help_code = send(
            public_client(),
            kind="NEED_HELP",
            place_note="Test school",
            details="Food for families",
            people=12,
        ).json["tracking_code"]
        before = admin.get("/api/requests").json["waiting_count"]
        admin.post("/api/reports/" + str(report_id_for(help_code)) + "/approve")
        waiting = admin.get("/api/requests").json
        check("approved help request joins the back of the queue",
              waiting["waiting_count"] == before + 1
              and waiting["requests"][-1]["area_name"] == "Test school"
              and "12 people" in waiting["requests"][-1]["needs"])

        spammer = public_client()
        statuses = [
            send(spammer, details="Spam " + str(number)).status_code
            for number in range(11)
        ]
        check("one source is limited to ten reports",
              statuses[:10] == [201] * 10 and statuses[10] == 429)
    except mysql.connector.Error as error:
        print("Database test failed:", error)
        failures += 1
    finally:
        for code in codes:
            report = report_repository.find_report(report_id_for(code))
            report_repository.delete_report(report.report_id)
            if report.request_id is not None:
                with open_cursor() as cursor:
                    cursor.execute(
                        "DELETE FROM aid_requests WHERE request_id = %s",
                        (report.request_id,),
                    )
        if blocked_road_id is not None:
            road_repository.update_road_status(blocked_road_id, "OPEN")
        undo_manager.clear()

    if failures == 0:
        print("ALL PASS")
    else:
        print(str(failures) + " checks failed")


if __name__ == "__main__":
    main()
