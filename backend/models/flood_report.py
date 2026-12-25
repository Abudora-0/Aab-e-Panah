# This file holds the public flood report model.


class FloodReport:
    def __init__(
        self,
        kind,
        details,
        severity,
        source_hash,
        area_id=None,
        road_id=None,
        place_note="",
        people=None,
        phone=None,
        lat=None,
        lng=None,
    ):
        self.report_id = None
        self.tracking_code = None
        self.kind = kind
        self.details = details
        self.severity = severity
        self.source_hash = source_hash
        self.area_id = area_id
        self.road_id = road_id
        self.place_note = place_note
        self.people = people
        self.phone = phone
        self.lat = lat
        self.lng = lng
        self.status = "PENDING"
        self.request_id = None
        self.reviewed_by = None
        self.created_at = None

    # Two reports support each other when they name the same road or area.
    def place_key(self):
        if self.road_id is not None:
            return "road", self.road_id
        if self.area_id is not None:
            return "area", self.area_id
        return None
