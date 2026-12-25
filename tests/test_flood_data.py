import csv
import json
import sys
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))

from backend.algorithms.geometry import distance_km, simplify_line


DATA_FOLDER = PROJECT_FOLDER / "backend" / "database" / "data"
MAP_FILE = PROJECT_FOLDER / "frontend" / "data" / "pakistan_districts.json"
failures = 0


def check(label, condition):
    global failures
    if condition:
        print("PASS:", label)
    else:
        print("FAIL:", label)
        failures += 1


def read_rows(name):
    with (DATA_FOLDER / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def main():
    areas = {}
    parents_first = True
    for row in read_rows("areas.csv"):
        if row["parent_pcode"] and row["parent_pcode"] not in areas:
            parents_first = False
        areas[row["pcode"]] = row
    check("every parent area comes before its children", parents_first)
    check("every area is inside Pakistan", all(
        23 < float(row["lat"]) < 38 and 60 < float(row["lng"]) < 78
        for row in areas.values()
    ))

    neighbours = {code: set() for code, row in areas.items()
                  if row["level"] == "TEHSIL"}
    lines_match = True
    for row in read_rows("roads.csv"):
        start, end = row["from_pcode"], row["to_pcode"]
        neighbours[start].add(end)
        neighbours[end].add(start)
        path = json.loads(row["path"])
        for point, code in ((path[0], start), (path[-1], end)):
            gap = distance_km(point[0], point[1],
                              float(areas[code]["lat"]), float(areas[code]["lng"]))
            if gap > 60:
                lines_match = False
                print("  far road end:", areas[code]["name"], round(gap), "km")
    check("road lines start and end near their tehsils", lines_match)
    seen = {next(iter(neighbours))}
    waiting = list(seen)
    while waiting:
        for other in neighbours[waiting.pop()] - seen:
            seen.add(other)
            waiting.append(other)
    check("roads connect every tehsil", len(seen) == len(neighbours))

    for name in ("demo_camps.csv", "demo_requests.csv", "demo_reports.csv"):
        check(name + " uses known areas", all(
            row["area_pcode"] in areas for row in read_rows(name)))
    shapes = json.loads(MAP_FILE.read_text(encoding="utf-8"))["features"]
    codes = {shape["properties"]["pcode"] for shape in shapes}
    check("every district has a shape on the map", all(
        code in codes for code, row in areas.items()
        if row["level"] == "DISTRICT"))

    check("distance from Lahore to Karachi is about 1020 km",
          1000 < distance_km(31.55, 74.34, 24.86, 67.01) < 1050)
    check("same point has no distance", distance_km(30, 70, 30, 70) == 0)
    check("straight line keeps only its ends",
          simplify_line([[0, 0], [1, 0], [2, 0], [3, 0]], 0.1)
          == [[0, 0], [3, 0]])
    check("corner is kept",
          simplify_line([[0, 0], [1, 1], [2, 0]], 0.1)
          == [[0, 0], [1, 1], [2, 0]])

    if failures == 0:
        print("ALL PASS")
    else:
        print(str(failures) + " checks failed")


if __name__ == "__main__":
    main()
