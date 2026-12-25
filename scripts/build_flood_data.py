# This script builds the project data from public sources.
# It writes areas, roads and district shapes, so none of them live in the code.
#
# Boundaries: WFP and OCHA, Pakistan Subnational Administrative Boundaries, CC BY-IGO
# Flooding:   FAO DIEM, EVE Flood Exposure, CC BY 4.0
# Roads:      OpenStreetMap contributors through the OSRM server, ODbL

import argparse
import csv
import json
import re
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))

from backend.algorithms.geometry import distance_km, simplify_line
from backend.algorithms.sorting import merge_sort
from backend.structures.min_heap import MinHeap


DATA_FOLDER = PROJECT_FOLDER / "backend" / "database" / "data"
MAP_FILE = PROJECT_FOLDER / "frontend" / "data" / "pakistan_districts.json"
HDX = "https://data.humdata.org/dataset/"
BOUNDARY_URL = (
    HDX + "a64d1ff2-7158-48c7-887d-6af69ce21906/resource/"
    "65ca8eca-f530-41c7-ba74-460881fc66eb/download/"
    "pak_admin_boundaries.geojson.zip"
)
FLOOD_URL = (
    HDX + "0421caec-0237-4a2d-aa23-1f437a37ea97/resource/"
    "549976f5-eedb-48fb-a8e7-5e7e33f86748/download/"
    "pak_fao_eve_flood_exposure_adm2.csv"
)
ROUTE_URL = "https://router.project-osrm.org/route/v1/driving/"

# The two sources spell these districts differently.
DISTRICT_ALIASES = {
    "Leiah": "Layyah",
    "Lower Dir": "Dir Lower",
    "Upper Dir": "Dir Upper",
}
NEAREST_NEIGHBOURS = 2
ROADS_PER_CALL = 15
SHAPE_TOLERANCE = 0.008
ROAD_TOLERANCE = 0.002


def download(url, path):
    if path.exists():
        return
    print("Downloading", path.name)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        path.write_bytes(response.read())


def load_layer(archive, name):
    return json.loads(archive.read(name))["features"]


# Keep the worst ten-day period for every district.
def load_flood_peaks(path):
    peaks = {}
    with path.open(encoding="utf-8") as source:
        for row in csv.DictReader(source):
            people = float(row["flooded_pop_n_exceptional"] or 0)
            name = DISTRICT_ALIASES.get(row["gaul2_name"], row["gaul2_name"])
            key = (row["gaul1_name"], name)
            if key in peaks and people <= peaks[key]["people"]:
                continue
            peaks[key] = {
                "people": round(people),
                "percent": float(row["flooded_pop_perc_exceptional"] or 0),
                "start": row["dekad_start"],
            }
    return peaks


def get_people(item):
    return item["people"]


def pick_districts(districts, provinces, per_province):
    chosen = []
    for province in provinces:
        candidates = [
            district for district in districts
            if district["province"] == province and district["people"] > 0
        ]
        ranked = merge_sort(candidates, get_people, descending=True)
        chosen.extend(ranked[:per_province])
    return chosen


def simplify_shape(geometry):
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]
    result = []
    for polygon in polygons:
        ring = simplify_line(polygon[0], SHAPE_TOLERANCE)
        # Tiny islands add size to the file but cannot be seen on the map.
        if len(ring) >= 6:
            result.append(
                [[[round(x, 3), round(y, 3)] for x, y in ring]]
            )
    return {"type": "MultiPolygon", "coordinates": result}


def road_key(first, second):
    return min(first, second), max(first, second)


# Prim's algorithm keeps every tehsil connected, then near neighbours
# add second ways around a flooded road.
def plan_roads(places):
    def gap(first, second):
        return distance_km(
            places[first]["lat"], places[first]["lng"],
            places[second]["lat"], places[second]["lng"],
        )

    pairs = set()
    joined = {0}
    heap = MinHeap()
    for index in range(1, len(places)):
        heap.push(gap(0, index), (0, index))
    while len(joined) < len(places):
        _, (start, end) = heap.pop_min()
        if end in joined:
            continue
        joined.add(end)
        pairs.add(road_key(start, end))
        for index in range(len(places)):
            if index not in joined:
                heap.push(gap(end, index), (end, index))

    for index in range(len(places)):
        heap = MinHeap()
        for other in range(len(places)):
            if other != index:
                heap.push(gap(index, other), other)
        for _ in range(NEAREST_NEIGHBOURS):
            pairs.add(road_key(index, heap.pop_min()[1]))
    return merge_sort(list(pairs), lambda pair: pair)


# Every even leg is a wanted road. The odd legs only join them up.
def fetch_roads(places, pairs):
    roads = []
    for start in range(0, len(pairs), ROADS_PER_CALL):
        group = pairs[start:start + ROADS_PER_CALL]
        points = []
        for pair in group:
            for index in pair:
                points.append(f"{places[index]['lng']},{places[index]['lat']}")
        url = (
            ROUTE_URL + ";".join(points)
            + "?overview=false&steps=true&geometries=geojson"
        )
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "flood-relief-course-project"},
        )
        with urllib.request.urlopen(request, timeout=90) as response:
            legs = json.load(response)["routes"][0]["legs"]
        for number, pair in enumerate(group):
            leg = legs[number * 2]
            line = []
            for step in leg["steps"]:
                for point in step["geometry"]["coordinates"]:
                    if not line or line[-1] != point:
                        line.append(point)
            line = simplify_line(line, ROAD_TOLERANCE)
            roads.append(
                {
                    "from_pcode": places[pair[0]]["pcode"],
                    "to_pcode": places[pair[1]]["pcode"],
                    "distance_km": max(1, round(leg["distance"] / 1000)),
                    "path": json.dumps(
                        [[round(y, 4), round(x, 4)] for x, y in line],
                        separators=(",", ":"),
                    ),
                }
            )
        print("Roads:", len(roads), "of", len(pairs))
        time.sleep(1)
    return roads


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Wrote", path.name, len(rows), "rows")


# The source writes "Town-Ii" where "Town-II" is meant.
def clean_name(name):
    return re.sub(r"-I[iv]+\b", lambda match: match.group().upper(), name)


def area_row(properties, points, level, parent):
    pcode = properties[f"adm{level}_pcode"]
    lng, lat = points[pcode]
    names = {0: "COUNTRY", 1: "PROVINCE", 3: "DISTRICT", 4: "TEHSIL"}
    return {
        "pcode": pcode,
        "name": clean_name(properties[f"adm{level}_name"]),
        "level": names[level],
        "parent_pcode": parent,
        "lat": round(lat, 5),
        "lng": round(lng, 5),
        "exposed_people": "",
        "exposed_percent": "",
        "exposed_from": "",
    }


def main():
    parser = argparse.ArgumentParser(description="Build the flood data files.")
    parser.add_argument("--source", default=None, help="Folder for downloads")
    parser.add_argument("--per-province", type=int, default=5)
    parser.add_argument(
        "--provinces",
        nargs="+",
        default=["Khyber Pakhtunkhwa", "Punjab", "Sindh", "Balochistan"],
    )
    options = parser.parse_args()
    source = Path(options.source or tempfile.mkdtemp())
    source.mkdir(parents=True, exist_ok=True)
    boundary_file = source / "pak_admin_boundaries.geojson.zip"
    flood_file = source / "pak_fao_eve_flood_exposure_adm2.csv"
    download(BOUNDARY_URL, boundary_file)
    download(FLOOD_URL, flood_file)

    archive = zipfile.ZipFile(boundary_file)
    points = {
        feature["properties"]["pcode"]: feature["geometry"]["coordinates"]
        for feature in load_layer(archive, "pak_adminpoints.geojson")
    }
    peaks = load_flood_peaks(flood_file)

    districts = []
    shapes = []
    for feature in load_layer(archive, "pak_admin3.geojson"):
        properties = feature["properties"]
        peak = peaks.get(
            (properties["adm1_name"], properties["adm3_name"]),
            {"people": 0, "percent": 0, "start": ""},
        )
        district = {
            "properties": properties,
            "province": properties["adm1_name"],
            **peak,
        }
        districts.append(district)
        shapes.append(
            {
                "type": "Feature",
                "properties": {
                    "pcode": properties["adm3_pcode"],
                    "name": properties["adm3_name"],
                    "province": properties["adm1_name"],
                    "people": peak["people"],
                    "percent": peak["percent"],
                    "from": peak["start"],
                },
                "geometry": simplify_shape(feature["geometry"]),
            }
        )

    chosen = pick_districts(districts, options.provinces, options.per_province)
    first = districts[0]["properties"]
    areas = [area_row(first, points, 0, "")]
    for province in options.provinces:
        for district in districts:
            if district["province"] == province:
                areas.append(
                    area_row(district["properties"], points, 1, first["adm0_pcode"])
                )
                break
    chosen_codes = set()
    for district in chosen:
        properties = district["properties"]
        row = area_row(properties, points, 3, properties["adm1_pcode"])
        row["exposed_people"] = district["people"]
        row["exposed_percent"] = district["percent"]
        row["exposed_from"] = district["start"]
        areas.append(row)
        chosen_codes.add(row["pcode"])

    tehsils = []
    for feature in load_layer(archive, "pak_admin4.geojson"):
        properties = feature["properties"]
        if properties["adm3_pcode"] in chosen_codes:
            tehsils.append(
                area_row(properties, points, 4, properties["adm3_pcode"])
            )
    areas.extend(tehsils)

    DATA_FOLDER.mkdir(parents=True, exist_ok=True)
    MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
    write_csv(DATA_FOLDER / "areas.csv", areas)
    MAP_FILE.write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": shapes},
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    print("Wrote", MAP_FILE.name, round(MAP_FILE.stat().st_size / 1024), "KB")
    write_csv(
        DATA_FOLDER / "roads.csv",
        fetch_roads(tehsils, plan_roads(tehsils)),
    )


if __name__ == "__main__":
    main()
