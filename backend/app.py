# This file holds the Flask application.

from datetime import timedelta
from pathlib import Path

import mysql.connector
from flask import (
    Flask,
    jsonify,
    redirect,
    request,
    send_from_directory,
    session,
)

from backend.config import ON_VERCEL, SECRET_KEY
from backend.database.db_connection import get_connection, test_connection
from backend.database import camp_repository
from backend.database import report_repository
from backend.database import request_repository
from backend.database import supply_repository
from backend.services.road_service import (
    RoadConflictError,
    RoadNotFoundError,
    RoadService,
    RoadValidationError,
)
from backend.logging_tools.action_names import ActionNames
from backend.logging_tools.actor import current_actor
from backend.logging_tools.app_logger import get_logger
from backend.logging_tools.audit_logger import AuditLogger
from backend.logging_tools.text_rules import has_control_characters, has_letter
from backend.models.aid_request import AidRequest
from backend.routes.auth_routes import create_auth_routes, signed_in_admin
from backend.routes.report_routes import create_report_routes
from backend.services.auth_service import AuthService
from backend.services.report_service import ReportService
from backend.services.request_service import RequestService
from backend.services.area_service import (
    FLOODED_SEVERITY,
    AreaService,
    DuplicateAreaError,
)
from backend.services.camp_service import CampService
from backend.services.supply_service import SupplyService
from backend.services.undo_manager import UndoManager
from backend.services.undo_service import UndoService


PROJECT_FOLDER = Path(__file__).resolve().parents[1]
FRONTEND_FOLDER = PROJECT_FOLDER / "frontend"
AREA_NAME_MAX = 100
NEEDS_MAX = 255
CAMP_NAME_MAX = 100
DISTRICT_MAX = 100
ITEM_NAME_MAX = 100
QUANTITY_MAX = 100000
EXPIRY_MAX = 3650


# Every other page and route needs an admin, so a new route starts out locked.
PUBLIC_ENDPOINTS = {
    "home",
    "login_page",
    "static_files",
    "asset_files",
    "web_manifest",
    "health",
    "get_area_tree",
    "get_areas",
    "get_camps",
    "get_roads",
    "get_cut_off_areas",
    "get_safe_routes",
    "get_nearest_camp_route",
    "auth.get_session",
    "auth.sign_in",
    "auth.sign_out",
    "auth.reset_password",
    "reports.submit_report",
    "reports.track_report",
}
CONTENT_POLICY = (
    "default-src 'self'; "
    "img-src 'self' data: https://tile.openstreetmap.org; "
    "style-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
)

app = Flask(__name__, static_folder=None)
app.config.update(
    SECRET_KEY=SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Strict",
    SESSION_COOKIE_SECURE=ON_VERCEL,
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
    MAX_CONTENT_LENGTH=64 * 1024,
)
logger = get_logger("app")
audit_logger = AuditLogger()
request_service = RequestService(audit_logger)
undo_manager = UndoManager(audit_logger)
area_service = AreaService()
supply_service = SupplyService(undo_manager, audit_logger)
road_service = RoadService(
    area_service,
    audit_logger=audit_logger,
    undo_manager=undo_manager,
)
undo_service = UndoService(
    undo_manager,
    audit_logger,
    area_service,
    road_service,
)
report_service = ReportService(
    area_service,
    road_service,
    request_service,
    audit_logger,
)
auth_service = AuthService()
app.register_blueprint(create_auth_routes(auth_service, audit_logger))
app.register_blueprint(create_report_routes(report_service))


@app.before_request
def require_admin():
    if request.endpoint is None or request.endpoint in PUBLIC_ENDPOINTS:
        return None
    try:
        if signed_in_admin(auth_service) is not None:
            return None
    except mysql.connector.Error as error:
        logger.error("Could not check the sign in: %s", error)
        return jsonify({"error": "Could not reach the database"}), 500
    if request.path.startswith("/api/"):
        return jsonify({"error": "Sign in as an admin first"}), 401
    return redirect("/login")


# Another server instance may have changed the database since the last request.
@app.before_request
def reload_shared_data():
    if request.path.startswith("/api/"):
        area_service.loaded = False
        road_service.loaded = False
        request_service.loaded = False


@app.after_request
def add_security_headers(response):
    response.headers["Content-Security-Policy"] = CONTENT_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.path.startswith("/api/") or request.path == "/admin":
        response.headers["Cache-Control"] = "no-store"
    return response


def api_error_response(error):
    if not request.path.startswith("/api/"):
        return error
    return jsonify({"error": error.name}), error.code


@app.errorhandler(404)
def handle_not_found(error):
    return api_error_response(error)


@app.errorhandler(405)
def handle_method_not_allowed(error):
    return api_error_response(error)


@app.errorhandler(500)
def handle_internal_server_error(error):
    return api_error_response(error)


def camp_to_dict(camp):
    return {
        "camp_id": camp.camp_id,
        "name": camp.name,
        "district": camp.district,
        "capacity": camp.capacity,
        "current_occupancy": camp.current_occupancy,
        "created_at": str(camp.created_at) if camp.created_at else None,
        "free_space": camp.free_space(),
        "area_id": camp.area_id,
        "area_name": camp.area_name,
    }


def flooded_area_ids():
    return {
        area_id
        for area_id, severity in report_repository.load_flooded_areas()
        if severity >= FLOODED_SEVERITY
    }


def request_to_dict(aid_request, position=None):
    data = {
        "request_id": aid_request.request_id,
        "area_name": aid_request.area_name,
        "needs": aid_request.needs,
        "severity": aid_request.severity,
        "status": aid_request.status,
        "created_at": aid_request.created_at,
        "area_id": aid_request.area_id,
        "linked_area_name": aid_request.linked_area_name,
    }

    if position is not None:
        data["position"] = position

    if aid_request.served_at is not None:
        data["served_at"] = aid_request.served_at

    return data


def text_value(data, key):
    value = data.get(key)
    if not isinstance(value, str):
        return ""
    return value.strip()


def supply_to_dict(batch):
    return {
        "batch_id": batch.batch_id,
        "item_name": batch.item_name,
        "quantity": batch.quantity,
        "expiry_days": batch.expiry_days,
    }


@app.route("/")
def home():
    return send_from_directory(FRONTEND_FOLDER, "index.html")


@app.route("/login")
def login_page():
    if "username" in session:
        return redirect("/admin")
    return send_from_directory(FRONTEND_FOLDER, "login.html")


@app.route("/admin")
def admin_page():
    return send_from_directory(FRONTEND_FOLDER, "admin.html")


@app.route("/static/<path:file_name>")
def static_files(file_name):
    return send_from_directory(FRONTEND_FOLDER, file_name)


@app.route("/assets/<path:file_name>")
def asset_files(file_name):
    return send_from_directory(FRONTEND_FOLDER / "assets", file_name)


@app.route("/site.webmanifest")
def web_manifest():
    return send_from_directory(FRONTEND_FOLDER, "site.webmanifest")


@app.route("/api/health")
def health():
    connected = test_connection()
    return jsonify({"database_connected": connected})


@app.route("/api/areas/tree")
def get_area_tree():
    try:
        return jsonify(
            area_service.tree_as_dict(report_repository.load_flooded_areas())
        )
    except mysql.connector.Error as error:
        logger.error("Could not load area tree: %s", error)
        audit_logger.log_error(
            current_actor(),
            ActionNames.SYSTEM_ERROR,
            "areas",
            str(error),
        )
        return jsonify({"error": "Could not load areas"}), 500


@app.route("/api/areas")
def get_areas():
    level = request.args.get("level")
    if level is not None and level not in (
        "COUNTRY",
        "PROVINCE",
        "DISTRICT",
        "TEHSIL",
        "UNION_COUNCIL",
    ):
        return jsonify({"error": "Unknown area level"}), 400
    try:
        return jsonify(area_service.flat_list(level))
    except mysql.connector.Error as error:
        logger.error("Could not load areas: %s", error)
        audit_logger.log_error(
            current_actor(),
            ActionNames.SYSTEM_ERROR,
            "areas",
            str(error),
        )
        return jsonify({"error": "Could not load areas"}), 500


@app.route("/api/areas/<int:area_id>/report")
def get_area_report(area_id):
    try:
        report = area_service.report(area_id)
        if report is None:
            return jsonify({"error": "Area not found"}), 404
        return jsonify(report)
    except mysql.connector.Error as error:
        logger.error("Could not load area report: %s", error)
        audit_logger.log_error(
            current_actor(),
            ActionNames.SYSTEM_ERROR,
            str(area_id),
            str(error),
        )
        return jsonify({"error": "Could not load area report"}), 500


@app.route("/api/areas", methods=["POST"])
def add_area():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        reason = "Request must contain JSON data"
        audit_logger.log_error(current_actor(), ActionNames.ADD_AREA, "area", reason)
        return jsonify({"error": reason}), 400

    name_value = data.get("name")
    level = data.get("level")
    if not isinstance(name_value, str) or not isinstance(level, str):
        reason = "Name and level must be text"
        audit_logger.log_error(current_actor(), ActionNames.ADD_AREA, "area", reason)
        return jsonify({"error": reason}), 400

    if has_control_characters(name_value):
        reason = "Name must contain 1 to 100 characters without control characters"
        audit_logger.log_error(current_actor(), ActionNames.ADD_AREA, "area", reason)
        return jsonify({"error": reason}), 400
    name = name_value.strip()
    if not has_letter(name):
        reason = "Name must contain 1 to 100 characters, with letters"
        audit_logger.log_error(current_actor(), ActionNames.ADD_AREA, "area", reason)
        return jsonify({"error": reason}), 400
    if len(name) > 100:
        reason = "Name must contain 1 to 100 characters"
        audit_logger.log_error(current_actor(), ActionNames.ADD_AREA, "area", reason)
        return jsonify({"error": reason}), 400

    parent_value = data.get("parent_id")
    if isinstance(parent_value, bool):
        parent_is_valid = False
    else:
        try:
            parent_id = int(parent_value)
            parent_is_valid = parent_id == parent_value
        except (TypeError, ValueError, OverflowError):
            parent_is_valid = False
    if not parent_is_valid:
        reason = "Parent id must be a whole number"
        audit_logger.log_error(current_actor(), ActionNames.ADD_AREA, "area", reason)
        return jsonify({"error": reason}), 400

    point = []
    for key, limit in (("lat", 90), ("lng", 180)):
        value = data.get(key)
        if value is not None and (
                isinstance(value, bool) or not isinstance(value, (int, float))
                or not -limit <= value <= limit):
            return jsonify({"error": "Map point is not valid"}), 400
        point.append(value)
    if (point[0] is None) != (point[1] is None):
        return jsonify({"error": "Map point is not valid"}), 400

    valid_levels = (
        "COUNTRY",
        "PROVINCE",
        "DISTRICT",
        "TEHSIL",
        "UNION_COUNCIL",
    )
    if level not in valid_levels:
        reason = "Unknown area level"
        audit_logger.log_error(current_actor(), ActionNames.ADD_AREA, "area", reason)
        return jsonify({"error": reason}), 400

    try:
        area_service.ensure_loaded()
        parent = area_service.tree.find(parent_id)
        if parent is None:
            return jsonify({"error": "Parent area not found"}), 404
        try:
            area_service.tree._validate_child_level(parent.level, level)
        except ValueError as error:
            reason = str(error)
            audit_logger.log_error(
                current_actor(),
                ActionNames.ADD_AREA,
                str(parent_id),
                reason,
            )
            return jsonify({"error": reason}), 400
        node = area_service.add_area(name, level, parent_id, *point)
        if level == "TEHSIL":
            road_service.add_tehsil_node(node.area_id)
        details = name
        undo_manager.record_action(
            ActionNames.ADD_AREA,
            str(node.area_id),
            details,
        )
        audit_logger.log_action(
            current_actor(),
            ActionNames.ADD_AREA,
            str(node.area_id),
            "Area added",
        )
        return jsonify(
            {
                "area_id": node.area_id,
                "name": node.name,
                "level": node.level,
                "parent_id": parent_id,
            }
        ), 201
    except DuplicateAreaError:
        reason = "An area with this name already exists under this parent"
        audit_logger.log_error(current_actor(), ActionNames.ADD_AREA, name, reason)
        return jsonify({"error": reason}), 409
    except mysql.connector.Error as error:
        if getattr(error, "errno", None) == 1062:
            return jsonify(
                {"error": "An area with this name already exists under this parent"}
            ), 409
        logger.error("Could not add area: %s", error)
        audit_logger.log_error(
            current_actor(),
            ActionNames.SYSTEM_ERROR,
            "area",
            str(error),
        )
        audit_logger.log_error(
            current_actor(),
            ActionNames.ADD_AREA,
            "area",
            "Database insert failed",
        )
        return jsonify({"error": "Could not add area"}), 500


@app.route("/api/camps")
def get_camps():
    try:
        camps = camp_repository.load_all_camps()
        flooded = flooded_area_ids()
        logger.info("Loaded %s camps", len(camps))
        result = []
        for camp in camps:
            data = camp_to_dict(camp)
            data["flooded"] = area_service.is_under_water(camp.area_id, flooded)
            result.append(data)
        return jsonify(result)
    except mysql.connector.Error as error:
        logger.error("Could not load camps: %s", error)
        audit_logger.log_error(
            current_actor(),
            ActionNames.SYSTEM_ERROR,
            "camps",
            str(error),
        )
        return jsonify({"error": "Could not load camps"}), 500


def _area_path(area_id):
    node = area_service.tree.find(area_id)
    path = area_service.tree.path_from_root(area_id)
    return {
        "area_id": node.area_id,
        "name": node.name,
        "level": node.level,
        "path": " / ".join(
            item.name for item in path if item.level != "COUNTRY"
        ),
    }


def _route_path(path):
    result = []
    for area_id in path:
        node = area_service.tree.find(area_id)
        result.append({"area_id": area_id, "name": node.name})
    return result


def _route_integer(value, label, minimum=1, maximum=None):
    if isinstance(value, bool):
        return None, label + " must be a whole number"
    if isinstance(value, str) and not value.isdigit():
        return None, label + " must be a whole number"
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None, label + " must be a whole number"
    if not isinstance(value, str) and number != value:
        return None, label + " must be a whole number"
    if number < minimum or (maximum is not None and number > maximum):
        if maximum is None:
            return None, label + " must be at least " + str(minimum)
        return None, label + " must be from " + str(minimum) + " to " + str(maximum)
    return number, None


@app.route("/api/roads")
def get_roads():
    try:
        roads = road_service.list_roads()
        for road in roads:
            road["area_a"] = _area_path(road["area_a_id"])
            road["area_b"] = _area_path(road["area_b_id"])
        return jsonify(roads)
    except mysql.connector.Error as error:
        logger.error("Could not load roads: %s", error)
        return jsonify({"error": "Could not load roads"}), 500


@app.route("/api/roads", methods=["POST"])
def add_road():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request must contain JSON data"}), 400
    from_id, reason = _route_integer(data.get("from_area_id"), "From area id")
    if reason is not None:
        return jsonify({"error": reason}), 400
    to_id, reason = _route_integer(data.get("to_area_id"), "To area id")
    if reason is not None:
        return jsonify({"error": reason}), 400
    distance, reason = _route_integer(
        data.get("distance_km"),
        "Distance",
        1,
        2000,
    )
    if reason is not None:
        return jsonify({"error": reason}), 400
    try:
        area_service.ensure_loaded()
        if area_service.tree.find(from_id) is None or area_service.tree.find(to_id) is None:
            return jsonify({"error": "Area not found"}), 404
        road = road_service.add_road(from_id, to_id, distance)
        road["area_a"] = _area_path(road["area_a_id"])
        road["area_b"] = _area_path(road["area_b_id"])
        return jsonify(road), 201
    except RoadNotFoundError as error:
        return jsonify({"error": str(error)}), 404
    except RoadValidationError as error:
        return jsonify({"error": str(error)}), 400
    except RoadConflictError as error:
        return jsonify({"error": str(error)}), 409
    except mysql.connector.Error as error:
        if getattr(error, "errno", None) == 1062:
            return jsonify({"error": "A road already connects these tehsils"}), 409
        logger.error("Could not add road: %s", error)
        return jsonify({"error": "Could not add road"}), 500


def update_road_status(road_id, status):
    try:
        if status == "FLOODED":
            road = road_service.block_road(road_id)
        else:
            road = road_service.open_road(road_id)
        road["area_a"] = _area_path(road["area_a_id"])
        road["area_b"] = _area_path(road["area_b_id"])
        return jsonify(road)
    except RoadNotFoundError as error:
        return jsonify({"error": str(error)}), 404
    except RoadConflictError as error:
        return jsonify({"error": str(error)}), 409
    except mysql.connector.Error as error:
        logger.error("Could not update road: %s", error)
        return jsonify({"error": "Could not update road"}), 500


@app.route("/api/roads/<int:road_id>/block", methods=["POST"])
def block_road(road_id):
    return update_road_status(road_id, "FLOODED")


@app.route("/api/roads/<int:road_id>/open", methods=["POST"])
def open_road(road_id):
    return update_road_status(road_id, "OPEN")


def _route_area_query():
    from_text = request.args.get("from")
    if from_text is None:
        return None, None, ({"error": "from must be a whole number"}, 400)
    to_text = request.args.get("to")
    if to_text is None:
        return None, None, ({"error": "to must be a whole number"}, 400)
    from_id, reason = _route_integer(from_text, "from")
    if reason is not None:
        return None, None, ({"error": reason}, 400)
    to_id, reason = _route_integer(to_text, "to")
    if reason is not None:
        return None, None, ({"error": reason}, 400)
    return from_id, to_id, None


# Public searches stay out of the audit log, or they would bury admin actions.
def log_route_search(target, details):
    if "username" in session:
        audit_logger.log_action(
            current_actor(),
            ActionNames.RUN_ROUTE,
            target,
            details,
        )


@app.route("/api/routes/safe")
def get_safe_routes():
    from_id, to_id, error_response = _route_area_query()
    if error_response is not None:
        return jsonify(error_response[0]), error_response[1]
    try:
        area_service.ensure_loaded()
        from_node = area_service.tree.find(from_id)
        to_node = area_service.tree.find(to_id)
        if from_node is None or to_node is None:
            return jsonify({"error": "Area not found"}), 404
        if from_node.level not in ("TEHSIL", "UNION_COUNCIL") or to_node.level not in (
            "TEHSIL",
            "UNION_COUNCIL",
        ):
            return jsonify({"error": "Area must be a tehsil or union council"}), 400
        routes = road_service.safe_routes(from_id, to_id)
        same_route = (
            routes["fewest_roads"] is not None
            and routes["fewest_roads"][0] == routes["shortest_distance"][0]
        )
        response = {
            "from": _area_path(from_id),
            "to": _area_path(to_id),
            "fewest_roads": {
                "found": False,
                "roads": 0,
                "km": 0,
                "path": [],
            },
            "shortest_distance": {
                "found": False,
                "roads": 0,
                "km": 0,
                "path": [],
            },
            "same_route": same_route,
        }
        if routes["fewest_roads"] is None:
            reason = "Flooded roads cut the journey"
            response["fewest_roads"]["message"] = reason
            response["shortest_distance"]["message"] = reason
        else:
            for key in ("fewest_roads", "shortest_distance"):
                path, roads, km = routes[key]
                response[key] = {
                    "found": True,
                    "roads": roads,
                    "km": km,
                    "path": _route_path(path),
                }
        log_route_search(
            str(from_id) + " to " + str(to_id),
            "Safe route search",
        )
        return jsonify(response)
    except RoadNotFoundError as error:
        return jsonify({"error": str(error)}), 404
    except RoadValidationError as error:
        return jsonify({"error": str(error)}), 400
    except mysql.connector.Error as error:
        logger.error("Could not find safe route: %s", error)
        return jsonify({"error": "Could not find safe route"}), 500


@app.route("/api/routes/nearest-camp")
def get_nearest_camp_route():
    from_text = request.args.get("from")
    people_text = request.args.get("people")
    if from_text is None or people_text is None:
        return jsonify({"error": "from and people are required"}), 400
    from_id, reason = _route_integer(from_text, "from")
    if reason is not None:
        return jsonify({"error": reason}), 400
    people, reason = _route_integer(people_text, "people", 1, 100000)
    if reason is not None:
        return jsonify({"error": reason}), 400
    try:
        area_service.ensure_loaded()
        from_node = area_service.tree.find(from_id)
        if from_node is None:
            return jsonify({"error": "Area not found"}), 404
        if from_node.level not in ("TEHSIL", "UNION_COUNCIL"):
            return jsonify({"error": "Area must be a tehsil or union council"}), 400
        result, camps_without_area, has_room = road_service.nearest_camp(
            from_id,
            people,
            flooded_area_ids(),
        )
        log_route_search(str(from_id), "Nearest camp route search")
        if result is None:
            if has_room:
                reason = "No camp with enough room is reachable over open roads"
            else:
                reason = "No camp has enough room"
            if camps_without_area:
                reason += "; camps without an area are ignored"
            return jsonify({"found": False, "message": reason})
        camp, path, km = result
        return jsonify(
            {
                "found": True,
                "camp": {
                    "id": camp["camp_id"],
                    "name": camp["name"],
                    "free_space": camp["free_space"],
                },
                "roads": len(path) - 1,
                "km": km,
                "path": _route_path(path),
                "message": (
                    "Camps without an area are ignored"
                    if camps_without_area else ""
                ),
            }
        )
    except RoadNotFoundError as error:
        return jsonify({"error": str(error)}), 404
    except RoadValidationError as error:
        return jsonify({"error": str(error)}), 400
    except mysql.connector.Error as error:
        logger.error("Could not find nearest camp route: %s", error)
        return jsonify({"error": "Could not find nearest camp"}), 500


@app.route("/api/roads/cut-off")
def get_cut_off_areas():
    try:
        areas = road_service.cut_off_areas(flooded_area_ids())
        return jsonify({"count": len(areas), "areas": areas})
    except mysql.connector.Error as error:
        logger.error("Could not load cut-off areas: %s", error)
        return jsonify({"error": "Could not load cut-off areas"}), 500


@app.route("/api/camps", methods=["POST"])
def add_camp():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        reason = "Request must contain JSON data"
        audit_logger.log_error(current_actor(), ActionNames.ADD_CAMP, "camp", reason)
        return jsonify({"error": reason}), 400

    name = text_value(data, "name")
    district = text_value(data, "district")
    capacity_value = data.get("capacity")
    area_value = data.get("area_id")

    if not name or not district:
        reason = "Name and district are required"
        audit_logger.log_error(current_actor(), ActionNames.ADD_CAMP, "camp", reason)
        return jsonify({"error": reason}), 400

    for value, label in ((name, "Camp name"), (district, "District")):
        if has_control_characters(value):
            reason = label + " cannot contain line breaks"
            audit_logger.log_error(current_actor(), ActionNames.ADD_CAMP, "camp", reason)
            return jsonify({"error": reason}), 400

    if not has_letter(name) or not has_letter(district):
        reason = "Camp name and district must contain letters"
        audit_logger.log_error(current_actor(), ActionNames.ADD_CAMP, "camp", reason)
        return jsonify({"error": reason}), 400

    length_checks = [
        (name, CAMP_NAME_MAX, "Camp name", ActionNames.ADD_CAMP),
        (district, DISTRICT_MAX, "District", ActionNames.ADD_CAMP),
    ]
    for value, maximum, label, action in length_checks:
        if len(value) > maximum:
            reason = label + " must be " + str(maximum) + " characters or less"
            audit_logger.log_error(current_actor(), action, "camp", reason)
            return jsonify({"error": reason}), 400

    if isinstance(capacity_value, bool):
        capacity_is_valid = False
    else:
        try:
            capacity = int(capacity_value)
            capacity_is_valid = (
                capacity == capacity_value and 1 <= capacity <= 100000
            )
        except (TypeError, ValueError, OverflowError):
            capacity_is_valid = False

    if not capacity_is_valid:
        reason = "Capacity must be a whole number from 1 to 100000"
        audit_logger.log_error(current_actor(), ActionNames.ADD_CAMP, "camp", reason)
        return jsonify({"error": reason}), 400

    # A camp without an area is on no map and no route.
    if area_value is None:
        reason = "Choose the area the camp is in"
        audit_logger.log_error(current_actor(), ActionNames.ADD_CAMP, "camp", reason)
        return jsonify({"error": reason}), 400

    area_id = None
    if isinstance(area_value, bool):
        area_is_valid = False
    else:
        try:
            area_id = int(area_value)
            area_is_valid = area_id == area_value
        except (TypeError, ValueError, OverflowError):
            area_is_valid = False
    if not area_is_valid:
        reason = "Area id must be a whole number"
        audit_logger.log_error(current_actor(), ActionNames.ADD_CAMP, "camp", reason)
        return jsonify({"error": reason}), 400

    try:
        area_service.ensure_loaded()
        area = area_service.tree.find(area_id)
        if area is None:
            audit_logger.log_error(
                current_actor(),
                ActionNames.ADD_CAMP,
                str(area_id),
                "Area not found",
            )
            return jsonify({"error": "Area not found"}), 404
        if area.level not in ("TEHSIL", "UNION_COUNCIL"):
            audit_logger.log_error(
                current_actor(),
                ActionNames.ADD_CAMP,
                str(area_id),
                "Area must be a TEHSIL or UNION_COUNCIL",
            )
            return jsonify(
                {"error": "Area must be a TEHSIL or UNION_COUNCIL"}
            ), 400
        if camp_repository.camp_exists_by_name_and_district(name, district):
            reason = "A camp with this name and district already exists"
            audit_logger.log_error(current_actor(), ActionNames.ADD_CAMP, "camp", reason)
            return jsonify({"error": reason}), 409
        camp_id, created_at = camp_repository.insert_camp(
            name,
            district,
            capacity,
            area_id,
        )
        logger.info("Added camp %s", camp_id)
        undo_manager.record_action(
            ActionNames.ADD_CAMP,
            str(camp_id),
            name,
        )
        audit_logger.log_action(
            current_actor(),
            ActionNames.ADD_CAMP,
            str(camp_id),
            "Camp added",
        )
    except mysql.connector.Error as error:
        logger.error("Could not add camp: %s", error)
        audit_logger.log_error(
            current_actor(),
            ActionNames.SYSTEM_ERROR,
            "camp",
            str(error),
        )
        audit_logger.log_error(
            current_actor(),
            ActionNames.ADD_CAMP,
            "camp",
            "Database insert failed",
        )
        return jsonify({"error": "Could not add camp"}), 500
    return jsonify(
        {
            "camp_id": camp_id,
            "name": name,
            "district": district,
            "capacity": capacity,
            "current_occupancy": 0,
            "created_at": created_at,
            "free_space": capacity,
            "area_id": area_id,
            "area_name": area.name if area is not None else None,
        }
    ), 201


# Tells the screen which requests a member of the public sent.
def add_request_sources(rows):
    try:
        from_reports = report_repository.load_request_ids()
    except mysql.connector.Error as error:
        logger.error("Could not load request sources: %s", error)
        return rows
    for row in rows:
        row["from_public"] = row["request_id"] in from_reports
    return rows


@app.route("/api/requests")
def get_requests():
    waiting = request_service.waiting_requests()
    request_data = []
    position = 1

    for aid_request in waiting:
        request_data.append(request_to_dict(aid_request, position))
        position += 1

    return jsonify(
        {
            "requests": add_request_sources(request_data),
            "waiting_count": request_service.waiting_count(),
        }
    )


@app.route("/api/requests", methods=["POST"])
def add_request():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        reason = "Request must contain JSON data"
        audit_logger.log_error(current_actor(), ActionNames.ADD_REQUEST, "request", reason)
        return jsonify({"error": reason}), 400

    area_name = text_value(data, "area_name")
    needs = text_value(data, "needs")
    severity_value = data.get("severity")
    area_value = data.get("area_id")

    if not area_name or not needs:
        reason = "Area name and needs are required"
        audit_logger.log_error(current_actor(), ActionNames.ADD_REQUEST, "request", reason)
        return jsonify({"error": reason}), 400

    for value, label in ((area_name, "Area name"), (needs, "Needs")):
        if has_control_characters(value):
            reason = label + " cannot contain line breaks"
            audit_logger.log_error(current_actor(), ActionNames.ADD_REQUEST, "request", reason)
            return jsonify({"error": reason}), 400

    if not has_letter(area_name) or not has_letter(needs):
        reason = "Area name and needs must contain letters"
        audit_logger.log_error(current_actor(), ActionNames.ADD_REQUEST, "request", reason)
        return jsonify({"error": reason}), 400

    if len(area_name) > AREA_NAME_MAX:
        reason = "Area name must be 100 characters or less"
        audit_logger.log_error(current_actor(), ActionNames.ADD_REQUEST, "request", reason)
        return jsonify({"error": reason}), 400

    if len(needs) > NEEDS_MAX:
        reason = "Needs must be 255 characters or less"
        audit_logger.log_error(current_actor(), ActionNames.ADD_REQUEST, "request", reason)
        return jsonify({"error": reason}), 400

    if isinstance(severity_value, bool):
        severity_is_valid = False
    else:
        try:
            severity = int(severity_value)
            severity_is_valid = severity == severity_value and 1 <= severity <= 5
        except (TypeError, ValueError, OverflowError):
            severity_is_valid = False

    if not severity_is_valid:
        reason = "Severity must be a whole number from 1 to 5"
        audit_logger.log_error(current_actor(), ActionNames.ADD_REQUEST, "request", reason)
        return jsonify({"error": reason}), 400

    area_id = None
    if area_value is not None:
        if isinstance(area_value, bool):
            area_is_valid = False
        else:
            try:
                area_id = int(area_value)
                area_is_valid = area_id == area_value
            except (TypeError, ValueError, OverflowError):
                area_is_valid = False
        if not area_is_valid:
            reason = "Area id must be a whole number"
            audit_logger.log_error(
                current_actor(),
                ActionNames.ADD_REQUEST,
                "request",
                reason,
            )
            return jsonify({"error": reason}), 400

    try:
        linked_area_name = None
        if area_id is not None:
            area_service.ensure_loaded()
            area = area_service.tree.find(area_id)
            if area is None:
                audit_logger.log_error(
                    current_actor(),
                    ActionNames.ADD_REQUEST,
                    str(area_id),
                    "Area not found",
                )
                return jsonify({"error": "Area not found"}), 404
            if area.level not in ("TEHSIL", "UNION_COUNCIL"):
                audit_logger.log_error(
                    current_actor(),
                    ActionNames.ADD_REQUEST,
                    str(area_id),
                    "Area must be a TEHSIL or UNION_COUNCIL",
                )
                return jsonify(
                    {"error": "Area must be a TEHSIL or UNION_COUNCIL"}
                ), 400
            linked_area_name = area.name
        request_item = AidRequest(
            None,
            area_name,
            needs,
            severity,
            "",
            area_id=area_id,
            linked_area_name=linked_area_name,
        )
        request_service.add_request(request_item)
        logger.info("Added aid request %s", request_item.request_id)
        return jsonify(request_to_dict(request_item)), 201
    except mysql.connector.Error as error:
        logger.error("Could not add aid request: %s", error)
        audit_logger.log_error(
            current_actor(),
            ActionNames.SYSTEM_ERROR,
            "request",
            str(error),
        )
        return jsonify({"error": "Could not add request"}), 500


@app.route("/api/requests/serve-next", methods=["POST"])
def serve_next_request():
    request_item = request_service.serve_next()

    if request_item is None:
        if request_service.last_error is not None:
            return jsonify({"error": "Could not serve request"}), 500
        return jsonify({"error": "No requests are waiting"}), 404

    return jsonify(request_to_dict(request_item))


@app.route("/api/requests/served")
def get_served_requests():
    try:
        served = request_repository.load_recent_served(10)
        return jsonify(add_request_sources(
            [request_to_dict(aid_request) for aid_request in served]
        ))
    except mysql.connector.Error as error:
        logger.error("Could not load served requests: %s", error)
        audit_logger.log_error(
            current_actor(),
            ActionNames.SYSTEM_ERROR,
            "served_requests",
            str(error),
        )
        return jsonify({"error": "Could not load served requests"}), 500


def _camp_service():
    return CampService(camp_repository.load_all_camps(), audit_logger)


@app.route("/api/camps/sorted")
def get_sorted_camps():
    field = request.args.get("sort", "name")
    order = request.args.get("order", "asc")
    algorithm = request.args.get("algorithm", "merge")
    if field not in ("name", "capacity", "free_space"):
        return jsonify({"error": "Invalid sort field"}), 400
    if order not in ("asc", "desc"):
        return jsonify({"error": "Invalid sort order"}), 400
    if algorithm not in ("merge", "quick"):
        return jsonify({"error": "Invalid sorting algorithm"}), 400
    try:
        camps, milliseconds = _camp_service().sort_camps(
            field,
            order,
            algorithm,
        )
        return jsonify(
            {
                "camps": [camp_to_dict(camp) for camp in camps],
                "algorithm": algorithm,
                "milliseconds": milliseconds,
            }
        )
    except mysql.connector.Error as error:
        logger.error("Could not sort camps: %s", error)
        return jsonify({"error": "Could not load camps"}), 500


@app.route("/api/camps/find")
def find_camp():
    free_space = request.args.get("free_space")
    name = request.args.get("name")
    service = None
    try:
        service = _camp_service()
        if free_space is not None:
            try:
                minimum = int(free_space)
            except (TypeError, ValueError):
                return jsonify({"error": "free_space must be a whole number"}), 400
            if minimum < 1:
                return jsonify({"error": "free_space must be at least 1"}), 400
            camp = service.find_camp_with_free_space(minimum)
        elif name is not None and name.strip():
            camp = service.find_camp_by_name(name.strip())
        else:
            return jsonify({"error": "Provide free_space or name"}), 400
        if camp is None:
            return jsonify({"error": "No camp found"}), 404
        return jsonify(camp_to_dict(camp))
    except mysql.connector.Error as error:
        logger.error("Could not find camp: %s", error)
        return jsonify({"error": "Could not load camps"}), 500


@app.route("/api/requests/ranked")
def get_ranked_requests():
    ranked = request_service.ranked_requests()
    request_data = []
    rank = 1
    for aid_request in ranked:
        data = request_to_dict(aid_request)
        data["rank"] = rank
        request_data.append(data)
        rank += 1
    return jsonify({"requests": request_data})


@app.route("/api/camps/<int:camp_id>/supplies")
def get_supplies(camp_id):
    try:
        camp = supply_service.load_camp_with_supplies(camp_id)
        if camp is None:
            return jsonify({"error": "Camp not found"}), 404
        return jsonify(
            {
                **camp_to_dict(camp),
                "supplies": [
                    supply_to_dict(batch) for batch in camp.supply_list()
                ],
            }
        )
    except mysql.connector.Error as error:
        logger.error("Could not load supplies: %s", error)
        return jsonify({"error": "Could not load supplies"}), 500


def validate_supply_number(value, label, maximum, allow_zero):
    if isinstance(value, bool):
        return None, label + " must be a whole number"
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None, label + " must be a whole number"
    if number != value:
        return None, label + " must be a whole number"
    minimum = 0 if allow_zero else 1
    if number < minimum or number > maximum:
        if allow_zero:
            return None, label + " must be from 0 to " + str(maximum)
        return None, label + " must be from 1 to " + str(maximum)
    return number, None


@app.route("/api/camps/<int:camp_id>/supplies", methods=["POST"])
def add_supply(camp_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        reason = "Request must contain JSON data"
        audit_logger.log_error(current_actor(), ActionNames.ADD_SUPPLY, "supply", reason)
        return jsonify({"error": reason}), 400
    item_name = text_value(data, "item_name")
    if not item_name:
        reason = "Item name is required"
        audit_logger.log_error(current_actor(), ActionNames.ADD_SUPPLY, "supply", reason)
        return jsonify({"error": reason}), 400
    if not has_letter(item_name):
        reason = "Item name must contain letters"
        audit_logger.log_error(current_actor(), ActionNames.ADD_SUPPLY, "supply", reason)
        return jsonify({"error": reason}), 400
    if has_control_characters(item_name):
        reason = "Item name cannot contain line breaks"
        audit_logger.log_error(current_actor(), ActionNames.ADD_SUPPLY, "supply", reason)
        return jsonify({"error": reason}), 400
    if len(item_name) > ITEM_NAME_MAX:
        reason = "Item name must be 100 characters or less"
        audit_logger.log_error(current_actor(), ActionNames.ADD_SUPPLY, "supply", reason)
        return jsonify({"error": reason}), 400
    quantity, reason = validate_supply_number(
        data.get("quantity"),
        "Quantity",
        QUANTITY_MAX,
        False,
    )
    if reason is not None:
        audit_logger.log_error(current_actor(), ActionNames.ADD_SUPPLY, "supply", reason)
        return jsonify({"error": reason}), 400
    expiry_days, reason = validate_supply_number(
        data.get("expiry_days"),
        "Expiry days",
        EXPIRY_MAX,
        True,
    )
    if reason is not None:
        audit_logger.log_error(current_actor(), ActionNames.ADD_SUPPLY, "supply", reason)
        return jsonify({"error": reason}), 400
    try:
        batch = supply_service.add_supply(
            camp_id,
            item_name,
            quantity,
            expiry_days,
        )
        if batch is None:
            return jsonify({"error": "Camp not found"}), 404
        return jsonify(supply_to_dict(batch)), 201
    except mysql.connector.Error as error:
        logger.error("Could not add supply: %s", error)
        return jsonify({"error": "Could not add supply"}), 500


@app.route("/api/camps/<int:camp_id>/supplies/issue", methods=["POST"])
def issue_supplies(camp_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        reason = "Request must contain JSON data"
        audit_logger.log_error(
            current_actor(),
            ActionNames.ISSUE_SUPPLIES,
            "supply",
            reason,
        )
        return jsonify({"error": reason}), 400
    item_name = text_value(data, "item_name")
    if not item_name:
        reason = "Item name is required"
        audit_logger.log_error(
            current_actor(),
            ActionNames.ISSUE_SUPPLIES,
            "supply",
            reason,
        )
        return jsonify({"error": reason}), 400
    if has_control_characters(item_name):
        reason = "Item name cannot contain line breaks"
        audit_logger.log_error(
            current_actor(),
            ActionNames.ISSUE_SUPPLIES,
            "supply",
            reason,
        )
        return jsonify({"error": reason}), 400
    if len(item_name) > ITEM_NAME_MAX:
        reason = "Item name must be 100 characters or less"
        audit_logger.log_error(
            current_actor(),
            ActionNames.ISSUE_SUPPLIES,
            "supply",
            reason,
        )
        return jsonify({"error": reason}), 400
    amount, reason = validate_supply_number(
        data.get("amount"),
        "Amount",
        QUANTITY_MAX,
        False,
    )
    if reason is not None:
        audit_logger.log_error(
            current_actor(),
            ActionNames.ISSUE_SUPPLIES,
            "supply",
            reason,
        )
        return jsonify({"error": reason}), 400
    try:
        result = supply_service.issue_supplies(camp_id, item_name, amount)
        if result is None:
            return jsonify({"error": "Camp not found"}), 404
        if not result["ok"]:
            return jsonify({"error": result["message"]}), 400
        return jsonify(result)
    except mysql.connector.Error as error:
        logger.error("Could not issue supplies: %s", error)
        return jsonify({"error": "Could not issue supplies"}), 500


@app.route("/api/supply-items")
def get_supply_items():
    try:
        return jsonify(supply_repository.load_items())
    except mysql.connector.Error as error:
        logger.error("Could not load supply items: %s", error)
        return jsonify({"error": "Could not load supply items"}), 500


@app.route("/api/supplies/shortages")
def get_supply_shortages():
    try:
        return jsonify(supply_service.shortages())
    except mysql.connector.Error as error:
        logger.error("Could not check supplies: %s", error)
        return jsonify({"error": "Could not check supplies"}), 500


@app.route("/api/camps/<int:camp_id>/supplies/discard-expired", methods=["POST"])
def discard_expired_supplies(camp_id):
    try:
        removed = supply_service.discard_expired(camp_id)
        if removed is None:
            return jsonify({"error": "Camp not found"}), 404
        return jsonify({"removed": removed})
    except mysql.connector.Error as error:
        logger.error("Could not remove expired supplies: %s", error)
        return jsonify({"error": "Could not remove expired supplies"}), 500


@app.route("/api/undo/history")
def get_undo_history():
    history = []
    for record in undo_manager.history():
        history.append(
            {
                "action": record["action_name"],
                "target": record["target"],
                "details": record["details"],
            }
        )
    return jsonify({"history": history, "count": undo_manager.count()})


@app.route("/api/undo", methods=["POST"])
def perform_undo():
    try:
        result = undo_service.perform_undo()
        if result is None:
            return jsonify({"error": "Nothing to undo"}), 404
        if "error" in result:
            return jsonify(result), 409
        return jsonify(result)
    except mysql.connector.Error as error:
        logger.error("Could not undo action: %s", error)
        return jsonify({"error": "Could not undo action"}), 500


def register_occupancy(camp_id, action_name):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        reason = "Request must contain JSON data"
        audit_logger.log_error(current_actor(), action_name, str(camp_id), reason)
        return jsonify({"error": reason}), 400
    people, reason = validate_supply_number(
        data.get("people"),
        "People",
        100000,
        False,
    )
    if reason is not None:
        audit_logger.log_error(current_actor(), action_name, str(camp_id), reason)
        return jsonify({"error": reason}), 400
    try:
        service = CampService([], audit_logger)
        if action_name == ActionNames.REGISTER_ARRIVAL:
            result = service.register_arrival(camp_id, people)
        else:
            result = service.register_departure(camp_id, people)
        if result is None:
            return jsonify({"error": "Camp not found"}), 404
        if not result["ok"]:
            return jsonify({"error": result["message"]}), 400
        return jsonify(result)
    except mysql.connector.Error as error:
        logger.error("Could not update occupancy: %s", error)
        return jsonify({"error": "Could not update camp occupancy"}), 500


@app.route("/api/camps/<int:camp_id>/arrivals", methods=["POST"])
def register_arrivals(camp_id):
    return register_occupancy(camp_id, ActionNames.REGISTER_ARRIVAL)


@app.route("/api/camps/<int:camp_id>/departures", methods=["POST"])
def register_departures(camp_id):
    return register_occupancy(camp_id, ActionNames.REGISTER_DEPARTURE)


@app.route("/api/audit")
def get_audit_entries():
    count_text = request.args.get("count", "50")
    try:
        count = int(count_text)
    except (TypeError, ValueError):
        return jsonify({"error": "Count must be a whole number from 1 to 200"}), 400
    if count < 1 or count > 200 or str(count) != count_text:
        return jsonify({"error": "Count must be a whole number from 1 to 200"}), 400

    action = request.args.get("action")
    if action == "all":
        action = None
    elif action is not None and action not in ActionNames.all_names():
        return jsonify({"error": "Unknown audit action"}), 400

    result = request.args.get("result")
    if result == "all":
        result = None
    elif result not in ("SUCCESS", "FAILED", None):
        return jsonify({"error": "Result must be SUCCESS or FAILED"}), 400

    entries = audit_logger.read_entries(count, action, result)
    return jsonify({"entries": entries, "count": len(entries)})


if __name__ == "__main__":
    app.run(debug=True)
