import sys
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))

from backend.models.aid_request import AidRequest
from backend.models.camp import Camp
from backend.services.area_service import AreaService


failures = 0


class FakeAreaRepository:
    def __init__(self):
        self.load_count = 0
        self.rows = [
            (1, "Pakistan", "COUNTRY", None),
            (2, "Sindh", "PROVINCE", 1),
            (3, "Punjab", "PROVINCE", 1),
            (4, "Dadu", "DISTRICT", 2),
            (5, "Mehar", "TEHSIL", 4),
            (6, "Mehar UC-1", "UNION_COUNCIL", 5),
            (7, "Rajanpur", "DISTRICT", 3),
            (8, "Rajanpur", "TEHSIL", 7),
            (9, "Rajanpur UC-1", "UNION_COUNCIL", 8),
        ]

    def load_all_areas(self):
        self.load_count += 1
        return self.rows

    def area_exists_by_name_and_parent(self, name, parent_id):
        return False


class FakeCampRepository:
    def load_all_camps(self):
        return [
            Camp(
                1,
                "Mehar Camp",
                "Dadu",
                10,
                5,
                area_id=5,
                area_name="Mehar",
            ),
            Camp(
                2,
                "Rajanpur Camp",
                "Rajanpur",
                20,
                18,
                area_id=8,
                area_name="Rajanpur",
            ),
        ]


class FakeRequestRepository:
    def load_waiting_requests(self):
        return [
            AidRequest(
                1,
                "Mehar request",
                "water",
                5,
                "now",
                area_id=6,
                linked_area_name="Mehar UC-1",
            ),
            AidRequest(
                2,
                "Rajanpur request",
                "food",
                4,
                "now",
                area_id=9,
                linked_area_name="Rajanpur UC-1",
            ),
        ]


def check(label, condition):
    global failures
    if condition:
        print("PASS:", label)
    else:
        print("FAIL:", label)
        failures += 1


def main():
    area_repository = FakeAreaRepository()
    service = AreaService(
        area_repository,
        FakeCampRepository(),
        FakeRequestRepository(),
    )
    check("area tree is lazy", area_repository.load_count == 0)
    check("tree loads from repository", service.tree_as_dict()["name"] == "Pakistan")
    check("tree loads once", area_repository.load_count == 1)

    flat_tehsils = service.flat_list("TEHSIL")
    mehar = None
    for item in flat_tehsils:
        if item["name"] == "Mehar":
            mehar = item
            break
    check("flat path omits country root", mehar["path"] == "Sindh / Dadu / Mehar")
    check("flat list stays cached", area_repository.load_count == 1)

    root_report = service.report(1)
    totals = root_report["totals"]
    check("report totals include descendants", totals == {
        "camp_count": 2,
        "total_capacity": 30,
        "current_occupancy": 23,
        "free_space": 7,
        "occupancy_percent": 77,
        "waiting_requests": 2,
    })
    check(
        "children rank by occupancy",
        [child["name"] for child in root_report["children"]]
        == ["Punjab", "Sindh"],
    )
    check(
        "report returns only direct child totals",
        all("children" not in child for child in root_report["children"]),
    )

    mehar_id = 5
    mehar_report = service.report(mehar_id)
    check("report lists camps placed directly", len(mehar_report["camps"]) == 1)
    check(
        "report path includes the country root",
        [part["name"] for part in mehar_report["path"]]
        == ["Pakistan", "Sindh", "Dadu", "Mehar"],
    )
    empty_report = service.report(6)
    check(
        "area without camps has zero occupancy",
        empty_report["totals"]["occupancy_percent"] == 0,
    )
    check("unknown report area returns none", service.report(99) is None)

    if failures == 0:
        print("ALL PASS")
    else:
        print(str(failures) + " checks failed")


if __name__ == "__main__":
    main()
