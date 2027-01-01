# This file loads the CSV files in the data folder into the database.
# areas.csv and roads.csv come from scripts/build_flood_data.py. The files that
# start with demo_ are made up, so there is something to try on a fresh install.

import csv
import hashlib
import json
import secrets
from pathlib import Path

from backend.database.db_connection import open_cursor


DATA_FOLDER = Path(__file__).resolve().parent / "data"


def read_rows(file_name):
    path = DATA_FOLDER / file_name
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


# Parents come before children in the file, so their ids are already known.
def load_areas(cursor):
    area_ids = {}
    for row in read_rows("areas.csv"):
        cursor.execute(
            "INSERT INTO areas (name, level, parent_id, pcode, lat, lng, "
            "exposed_people, exposed_percent, exposed_from) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                row["name"],
                row["level"],
                area_ids.get(row["parent_pcode"]),
                row["pcode"],
                row["lat"],
                row["lng"],
                row["exposed_people"] or None,
                row["exposed_percent"] or None,
                row["exposed_from"] or None,
            ),
        )
        area_ids[row["pcode"]] = cursor.lastrowid
    return area_ids


def load_roads(cursor, area_ids):
    flooded = {
        (row["from_pcode"], row["to_pcode"])
        for row in read_rows("demo_flooded_roads.csv")
    }
    rows = []
    for row in read_rows("roads.csv"):
        start = area_ids[row["from_pcode"]]
        end = area_ids[row["to_pcode"]]
        path = json.loads(row["path"])
        # The app keeps the lower id first, so turn the line around as well.
        if start > end:
            start, end = end, start
            path.reverse()
        pair = (row["from_pcode"], row["to_pcode"])
        rows.append(
            (
                start,
                end,
                row["distance_km"],
                "FLOODED" if pair in flooded else "OPEN",
                json.dumps(path, separators=(",", ":")),
            )
        )
    cursor.executemany(
        "INSERT INTO roads (area_a_id, area_b_id, distance_km, status, path) "
        "VALUES (%s, %s, %s, %s, %s)",
        rows,
    )


def load_demo_rows(cursor, area_ids):
    areas = {row["pcode"]: row for row in read_rows("areas.csv")}

    camp_ids = {}
    for row in read_rows("demo_camps.csv"):
        district = areas[areas[row["area_pcode"]]["parent_pcode"]]
        cursor.execute(
            "INSERT INTO camps (name, district, capacity, current_occupancy, "
            "area_id) VALUES (%s, %s, %s, %s, %s)",
            (
                row["name"],
                district["name"],
                row["capacity"],
                row["current_occupancy"],
                area_ids[row["area_pcode"]],
            ),
        )
        camp_ids[row["name"]] = cursor.lastrowid

    cursor.executemany(
        "INSERT INTO supply_batches (camp_id, item_name, quantity, expiry_days) "
        "VALUES (%s, %s, %s, %s)",
        [
            (
                camp_ids[row["camp_name"]],
                row["item_name"],
                row["quantity"],
                row["expiry_days"],
            )
            for row in read_rows("demo_supplies.csv")
        ],
    )

    # One insert each, because the ids must follow the arrival order.
    for row in read_rows("demo_requests.csv"):
        cursor.execute(
            "INSERT INTO aid_requests (area_name, needs, severity, area_id) "
            "VALUES (%s, %s, %s, %s)",
            (
                areas[row["area_pcode"]]["name"],
                row["needs"],
                row["severity"],
                area_ids[row["area_pcode"]],
            ),
        )

    for number, row in enumerate(read_rows("demo_reports.csv")):
        area = areas[row["area_pcode"]]
        near = row["near"] == "yes"
        cursor.execute(
            "INSERT INTO flood_reports (tracking_code, kind, area_id, "
            "place_note, details, severity, people, phone, lat, lng, "
            "source_hash, status) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                secrets.token_hex(4).upper(),
                row["kind"],
                area_ids[row["area_pcode"]],
                row["place_note"],
                row["details"],
                row["severity"],
                row["people"] or None,
                row["phone"] or None,
                round(float(area["lat"]), 2) if near else None,
                round(float(area["lng"]), 2) if near else None,
                hashlib.sha256(f"demo {number}".encode()).hexdigest(),
                row["status"],
            ),
        )


# The items camps usually hand out, and how far one unit of each goes.
def load_supply_items(cursor):
    cursor.executemany(
        "REPLACE INTO supply_items (name, unit, need, covers) "
        "VALUES (%s, %s, %s, %s)",
        [
            (row["name"], row["unit"], row["need"], row["covers"])
            for row in read_rows("supply_items.csv")
        ],
    )


def load_all():
    with open_cursor() as cursor:
        load_supply_items(cursor)
        area_ids = load_areas(cursor)
        load_roads(cursor, area_ids)
        load_demo_rows(cursor, area_ids)
