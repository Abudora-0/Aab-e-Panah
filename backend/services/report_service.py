# This file takes public flood reports and helps admins check them.

import re
import secrets

from backend.algorithms.geometry import distance_km
from backend.database import report_repository
from backend.logging_tools.action_names import ActionNames
from backend.logging_tools.actor import current_actor
from backend.logging_tools.text_rules import has_control_characters
from backend.models.aid_request import AidRequest
from backend.models.flood_report import FloodReport
from backend.services.rate_limiter import RateLimiter
from backend.services.road_service import RoadConflictError, RoadNotFoundError
from backend.structures.min_heap import MinHeap


KINDS = ("AREA_FLOOD", "ROAD_BLOCKED", "NEED_HELP")
DETAILS_MAX = 200
PLACE_MAX = 100
PEOPLE_MAX = 100000
PHONE_PATTERN = re.compile(r"\+?[0-9][0-9 -]{8,17}[0-9]")

# Many phones can share one mobile network address, so this limit is generous.
REPORT_LIMIT = 10
REPORT_WINDOW = 10 * 60
REPEAT_MINUTES = 15

# No 0, O, 1 or I, so a code can be read out over the phone.
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 8

BASE_SCORE = 20
OTHER_SOURCE_POINTS = 20
OTHER_SOURCES_COUNTED = 2
NEAR_POINTS = 25
FAR_POINTS = -25
PHONE_POINTS = 10
HISTORY_POINTS = 10
REJECTED_POINTS = -15
REJECTED_COUNTED = 3
REJECTED_DAYS = 30
NEAR_KM = 40
FAR_KM = 120
HISTORY_PERCENT = 5


class ReportError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


class ReportService:
    def __init__(
        self,
        area_service,
        road_service,
        request_service,
        audit_logger,
        store=None,
        limiter=None,
    ):
        self.area_service = area_service
        self.road_service = road_service
        self.request_service = request_service
        self.audit_logger = audit_logger
        self.store = store or report_repository
        self.limiter = limiter or RateLimiter(
            "REPORT",
            REPORT_LIMIT,
            REPORT_WINDOW,
        )

    def submit(self, data, source_hash):
        report = self._read_report(data, source_hash)
        # A double tap or a retry on a weak signal gets its first code back.
        repeat_code = self.store.find_repeat(report, REPEAT_MINUTES)
        if repeat_code is not None:
            return repeat_code
        if self.limiter.is_blocked(source_hash):
            raise ReportError(
                "Too many reports from this connection. "
                "If you are in danger, call 1122 now.",
                429,
            )
        self.limiter.record(source_hash)
        report.tracking_code = "".join(
            secrets.choice(CODE_LETTERS) for _ in range(CODE_LENGTH)
        )
        report.report_id = self.store.insert_report(report)
        self.audit_logger.log_action(
            current_actor(),
            ActionNames.ADD_REPORT,
            str(report.report_id),
            "Public report received",
        )
        return report.tracking_code

    def track(self, tracking_code):
        row = self.store.find_by_code(tracking_code.strip().upper())
        if row is None:
            raise ReportError("No report has this code", 404)
        kind, status, created_at, request_status = row
        if request_status == "SERVED":
            status = "HELP_SENT"
        return {"kind": kind, "status": status, "created_at": str(created_at)}

    # Heap order: most severe first, then best evidence, then earliest.
    # time: O(n log n)
    def review_list(self):
        reports = self.store.load_open_reports()
        rejected = self.store.count_rejected_by_source(REJECTED_DAYS)
        sources = self._sources_by_place(reports)
        self.road_service.ensure_loaded()

        heap = MinHeap()
        details = {}
        confirmed = []
        for report in reports:
            data = self._report_to_dict(report)
            if report.status == "VERIFIED":
                confirmed.append(data)
                continue
            score, reasons = self.score(report, sources, rejected)
            data["score"] = score
            data["reasons"] = reasons
            details[report.report_id] = data
            heap.push((-report.severity, -score), report.report_id)

        pending = []
        while not heap.is_empty():
            pending.append(details[heap.pop_min()[1]])
        return {"pending": pending, "confirmed": confirmed}

    # time: O(1) after the sources are grouped
    def score(self, report, sources, rejected):
        points = BASE_SCORE
        reasons = []

        others = len(
            sources.get(report.place_key(), set()) - {report.source_hash}
        )
        if others > 0:
            points += min(others, OTHER_SOURCES_COUNTED) * OTHER_SOURCE_POINTS
            reasons.append(
                {
                    "good": True,
                    "text": str(others) + (
                        " other person reported this place"
                        if others == 1 else " other people reported this place"
                    ),
                }
            )

        gap = self._gap_from_place(report)
        if gap is not None and gap <= NEAR_KM:
            points += NEAR_POINTS
            reasons.append(
                {"good": True, "text": "Phone location matches the place"}
            )
        elif gap is not None and gap >= FAR_KM:
            points += FAR_POINTS
            reasons.append(
                {
                    "good": False,
                    "text": "Phone is " + str(round(gap)) + " km from the place",
                }
            )

        if report.phone:
            points += PHONE_POINTS
            reasons.append({"good": True, "text": "Gave a phone number"})

        district = self._district_of(report)
        if (district is not None and district.exposed_percent is not None
                and district.exposed_percent >= HISTORY_PERCENT):
            points += HISTORY_POINTS
            reasons.append(
                {
                    "good": True,
                    "text": district.name + " has flooded badly before",
                }
            )

        fakes = rejected.get(report.source_hash, 0)
        if fakes > 0:
            points += min(fakes, REJECTED_COUNTED) * REJECTED_POINTS
            reasons.append(
                {
                    "good": False,
                    "text": str(fakes) + " earlier false "
                    + ("report" if fakes == 1 else "reports")
                    + " from this source",
                }
            )
        return max(0, min(100, points)), reasons

    def approve(self, report_id):
        report = self._find_report(report_id)
        if report.kind == "ROAD_BLOCKED" and report.road_id is None:
            raise ReportError("This road no longer exists, reject the report", 409)
        self._change_status(report, "PENDING", "VERIFIED")
        try:
            message = self._act_on(report)
        except Exception:
            self.store.change_status(report_id, "VERIFIED", "PENDING", None)
            raise
        self._log(ActionNames.APPROVE_REPORT, report_id, message)
        return message

    def reject(self, report_id):
        report = self._find_report(report_id)
        self._change_status(report, "PENDING", "REJECTED")
        self._log(ActionNames.REJECT_REPORT, report_id, "Report rejected")
        return "Report rejected"

    def resolve(self, report_id):
        report = self._find_report(report_id)
        self._change_status(report, "VERIFIED", "RESOLVED")
        try:
            message = self._reopen_road(report)
        except Exception:
            self.store.change_status(report_id, "RESOLVED", "VERIFIED", None)
            raise
        self._log(ActionNames.RESOLVE_REPORT, report_id, message)
        return message

    # The road stays blocked while another confirmed report names it.
    # time: O(n)
    def _reopen_road(self, report):
        if report.kind != "ROAD_BLOCKED" or report.road_id is None:
            return "Report closed"
        for other in self.store.load_open_reports():
            if other.status == "VERIFIED" and other.road_id == report.road_id:
                return "Report closed. Another report still blocks this road."
        try:
            self.road_service.open_road(report.road_id)
        except (RoadConflictError, RoadNotFoundError):
            return "Report closed"
        return "Report closed and the road is open again"

    # An approved report changes the live picture.
    def _act_on(self, report):
        if report.kind == "ROAD_BLOCKED":
            try:
                self.road_service.block_road(report.road_id)
            except RoadConflictError:
                return "Report confirmed. The road was already blocked."
            except RoadNotFoundError:
                raise ReportError("This road no longer exists", 409)
            return "Report confirmed and the road is now blocked."
        if report.kind == "NEED_HELP":
            area = self._area_of(report)
            place = report.place_note or (area.name if area else "Unknown place")
            needs = report.details
            if report.people:
                needs += " (" + str(report.people) + " people)"
            request = AidRequest(
                None,
                place,
                needs,
                report.severity,
                "",
                area_id=report.area_id,
                linked_area_name=area.name if area else None,
            )
            self.request_service.add_request(request)
            self.store.link_request(report.report_id, request.request_id)
            return "Report confirmed and added to the aid request queue."
        return "Report confirmed. The area is now marked on the map."

    def _find_report(self, report_id):
        report = self.store.find_report(report_id)
        if report is None:
            raise ReportError("Report not found", 404)
        return report

    def _change_status(self, report, old_status, new_status):
        changed = self.store.change_status(
            report.report_id,
            old_status,
            new_status,
            current_actor(),
        )
        if not changed:
            raise ReportError("This report was already handled", 409)

    def _log(self, action, report_id, message):
        self.audit_logger.log_action(
            current_actor(),
            action,
            str(report_id),
            message,
        )

    # time: O(n)
    def _sources_by_place(self, reports):
        sources = {}
        for report in reports:
            key = report.place_key()
            if key is not None:
                sources.setdefault(key, set()).add(report.source_hash)
        return sources

    def _area_of(self, report):
        if report.area_id is None:
            return None
        self.area_service.ensure_loaded()
        return self.area_service.tree.find(report.area_id)

    # time: O(h)
    def _district_of(self, report):
        node = self._area_of(report)
        while node is not None and node.level != "DISTRICT":
            node = node.parent
        return node

    def _gap_from_place(self, report):
        if report.lat is None or report.lng is None:
            return None
        area = self._area_of(report)
        # A union council added by hand has no point, so use its tehsil.
        while area is not None and area.lat is None:
            area = area.parent
        if area is None or area.level not in ("TEHSIL", "UNION_COUNCIL"):
            return None
        return distance_km(report.lat, report.lng, area.lat, area.lng)

    def _report_to_dict(self, report):
        area = self._area_of(report)
        place = report.place_note
        if area is not None:
            path = self.area_service.tree.path_from_root(area.area_id)
            place = ", ".join(
                [node.name for node in reversed(path[1:])]
            )
            if report.place_note:
                place = report.place_note + ", " + place
        road_name = None
        if report.road_id is not None:
            road = self.road_service._road_by_id(report.road_id)
            if road is not None:
                road_name = road["area_a_name"] + " to " + road["area_b_name"]
        return {
            "report_id": report.report_id,
            "kind": report.kind,
            "place": place,
            "road": road_name,
            "area_id": report.area_id,
            "details": report.details,
            "severity": report.severity,
            "people": report.people,
            "phone": report.phone,
            "created_at": report.created_at,
        }

    def _read_report(self, data, source_hash):
        if not isinstance(data, dict):
            raise ReportError("Request must contain JSON data")
        kind = data.get("kind")
        if kind not in KINDS:
            raise ReportError("Choose what you are reporting")
        details = self._read_text(data, "details", "Details", DETAILS_MAX)
        if not details:
            raise ReportError("Tell us what is happening")
        place_note = self._read_text(data, "place_note", "Place", PLACE_MAX)
        severity = self._read_number(data, "severity", "Severity", 1, 5)
        if severity is None:
            raise ReportError("Choose how serious it is")
        people = self._read_number(data, "people", "People", 1, PEOPLE_MAX)
        area_id = self._read_number(data, "area_id", "Area", 1, None)
        road_id = self._read_number(data, "road_id", "Road", 1, None)

        self.road_service.ensure_loaded()
        if kind == "ROAD_BLOCKED":
            road = None
            if road_id is not None:
                road = self.road_service._road_by_id(road_id)
            if road is None:
                raise ReportError("Choose the blocked road")
            area_id = road["area_a_id"]
        else:
            road_id = None
            if area_id is None and not place_note:
                raise ReportError("Choose your area or type the place name")
            if area_id is not None:
                area = self.area_service.tree.find(area_id)
                if area is None or area.level not in ("TEHSIL", "UNION_COUNCIL"):
                    raise ReportError("Choose a tehsil or union council")

        phone = self._read_text(data, "phone", "Phone", 20) or None
        if phone is not None and not PHONE_PATTERN.fullmatch(phone):
            raise ReportError("Phone must be 10 to 19 digits, or left empty")
        lat, lng = self._read_location(data)
        return FloodReport(
            kind,
            details,
            severity,
            source_hash,
            area_id=area_id,
            road_id=road_id,
            place_note=place_note,
            people=people,
            phone=phone,
            lat=lat,
            lng=lng,
        )

    def _read_text(self, data, key, label, maximum):
        value = data.get(key)
        if value is None:
            return ""
        if not isinstance(value, str):
            raise ReportError(label + " must be text")
        value = value.strip()
        if has_control_characters(value):
            raise ReportError(label + " cannot contain line breaks")
        if len(value) > maximum:
            raise ReportError(
                label + " must be " + str(maximum) + " characters or less"
            )
        return value

    def _read_number(self, data, key, label, minimum, maximum):
        value = data.get(key)
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, int):
            raise ReportError(label + " must be a whole number")
        if value < minimum or (maximum is not None and value > maximum):
            raise ReportError(label + " is out of range")
        return value

    # Two decimals is about one kilometre, enough to check a district
    # without storing where somebody lives.
    def _read_location(self, data):
        lat = data.get("lat")
        lng = data.get("lng")
        if lat is None and lng is None:
            return None, None
        for value, limit in ((lat, 90), (lng, 180)):
            if (isinstance(value, bool) or not isinstance(value, (int, float))
                    or not -limit <= value <= limit):
                raise ReportError("Location is not valid")
        return round(lat, 2), round(lng, 2)
