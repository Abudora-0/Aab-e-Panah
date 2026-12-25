import threading

import mysql.connector

from backend.database import camp_repository
from backend.database import area_repository
from backend.database import supply_repository
from backend.logging_tools.action_names import ActionNames
from backend.logging_tools.actor import current_actor
from backend.services.road_service import RoadNotFoundError


class UndoService:
    def __init__(
        self,
        undo_manager,
        audit_logger,
        area_service=None,
        road_service=None,
    ):
        self.undo_manager = undo_manager
        self.audit_logger = audit_logger
        self.area_service = area_service
        self.road_service = road_service
        self.lock = threading.Lock()

    def perform_undo(self):
        with self.lock:
            return self._perform_undo()

    def _perform_undo(self):
        record = self.undo_manager.peek_last()
        if record is None:
            return None

        action_name = record["action_name"]
        if action_name == ActionNames.ADD_CAMP:
            camp = camp_repository.load_camp(int(record["target"]))
            if camp is not None and camp.current_occupancy > 0:
                return {
                    "error": camp.name + " has people in it. "
                    "Register their departure before undoing it."
                }
            return self._undo_record(
                record,
                camp_repository.delete_camp,
                "Undid: added camp ",
                "Camp was already gone",
            )
        if action_name == ActionNames.ADD_SUPPLY:
            return self._undo_record(
                record,
                supply_repository.delete_supply,
                "Undid: added supply ",
                "Supply was already gone",
            )
        if action_name == ActionNames.ADD_AREA:
            return self._undo_area(record)
        if action_name == ActionNames.ADD_ROAD:
            return self._undo_road_add(record)
        if action_name == ActionNames.BLOCK_ROAD:
            return self._undo_road_status(record, "OPEN", "blocked")
        if action_name == ActionNames.UNBLOCK_ROAD:
            return self._undo_road_status(record, "FLOODED", "opened")
        self.undo_manager.undo_last()
        return {"message": "This action cannot be undone"}

    def _undo_area(self, record):
        target = int(record["target"])
        area_node = None
        if self.area_service is not None:
            self.area_service.ensure_loaded()
            area_node = self.area_service.tree.find(target)
        try:
            deleted = area_repository.delete_area(target)
        except mysql.connector.Error as error:
            self.audit_logger.log_error(
                current_actor(),
                ActionNames.UNDO_ACTION,
                record["target"],
                str(error),
            )
            raise

        if self.area_service is not None:
            self.area_service.remove_leaf(target)
        if (self.road_service is not None and area_node is not None
                and area_node.level == "TEHSIL"):
            self.road_service.remove_tehsil_node(target)
        self.undo_manager.undo_last()
        if deleted:
            return {"message": "Undid: added area " + record["details"]}
        return {"message": "Area was already gone"}

    def _undo_record(self, record, delete_function, success_prefix, gone_message):
        target = int(record["target"])
        try:
            deleted = delete_function(target)
        except mysql.connector.Error as error:
            self.audit_logger.log_error(
                current_actor(),
                ActionNames.UNDO_ACTION,
                record["target"],
                str(error),
            )
            raise
        self.undo_manager.undo_last()
        if deleted:
            return {"message": success_prefix + record["details"]}
        return {"message": gone_message}

    def _undo_road_add(self, record):
        target = int(record["target"])
        try:
            if self.road_service is None:
                raise RuntimeError("Road service is unavailable")
            self.road_service.delete_road(target)
        except RoadNotFoundError:
            self.undo_manager.undo_last()
            return {"message": "Road was already gone"}
        except mysql.connector.Error as error:
            self.audit_logger.log_error(
                current_actor(),
                ActionNames.UNDO_ACTION,
                record["target"],
                str(error),
            )
            raise
        self.undo_manager.undo_last()
        return {"message": "Undid: added road " + record["details"]}

    def _undo_road_status(self, record, status, action_text):
        target = int(record["target"])
        try:
            if self.road_service is None:
                raise RuntimeError("Road service is unavailable")
            self.road_service.set_road_status(target, status)
        except RoadNotFoundError:
            self.undo_manager.undo_last()
            return {"message": "Road was already gone"}
        except mysql.connector.Error as error:
            self.audit_logger.log_error(
                current_actor(),
                ActionNames.UNDO_ACTION,
                record["target"],
                str(error),
            )
            raise
        self.undo_manager.undo_last()
        return {
            "message": "Undid: " + action_text + " road " + record["details"]
        }
