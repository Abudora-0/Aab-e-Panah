import sys
from pathlib import Path

import mysql.connector

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))

from backend.database import camp_repository
from backend.database.db_connection import open_cursor
from backend.database import supply_repository
from backend.logging_tools.action_names import ActionNames
from backend.logging_tools.audit_logger import AuditLogger
from backend.services.supply_service import SupplyService
from backend.services.undo_manager import UndoManager
from backend.services.undo_service import UndoService


failures = 0


def check(label, condition):
    global failures
    if condition:
        print("PASS:", label)
    else:
        print("FAIL:", label)
        failures += 1


def main():
    global failures
    test_camp_id = None
    audit_logger = AuditLogger(
        log_file=PROJECT_FOLDER / "logs" / "test_supplies_audit.log"
    )
    undo_manager = UndoManager(audit_logger)
    undo_service = UndoService(undo_manager, audit_logger)
    supply_service = SupplyService(undo_manager, audit_logger)

    try:
        test_camp_id, created_at = camp_repository.insert_camp(
            "Supply Test Camp",
            "Test District",
            100,
        )
        first = supply_service.add_supply(test_camp_id, "Water", 10, 30)
        second = supply_service.add_supply(test_camp_id, "Water", 5, 5)
        third = supply_service.add_supply(test_camp_id, "Rice", 8, 12)
        camp = supply_service.load_camp_with_supplies(test_camp_id)
        batches = camp.supply_list()
        check(
            "supplies order by expiry",
            [batch.batch_id for batch in batches]
            == [second.batch_id, third.batch_id, first.batch_id],
        )
        check(
            "supply expiry order is 5, 12, 30",
            [batch.expiry_days for batch in batches] == [5, 12, 30],
        )

        undo_manager.record_action(ActionNames.ADD_CAMP, "999999", "Other camp")
        result = supply_service.issue_supplies(test_camp_id, "water", 7)
        check("issue uses soonest expiry", result["ok"])
        kept_targets = [record["target"] for record in undo_manager.history()]
        check(
            "issue drops undo only for used batches",
            kept_targets == ["999999", str(third.batch_id)],
        )
        camp = supply_service.load_camp_with_supplies(test_camp_id)
        water = []
        for batch in camp.supply_list():
            if batch.item_name.lower() == "water":
                water.append(batch)
        check("short water batch is gone", len(water) == 1)
        check("older water batch has eight", water[0].quantity == 8)
        database_batches = supply_repository.load_supplies_for_camp(test_camp_id)
        check(
            "database matches issue",
            len(database_batches) == 2
            and database_batches[0].quantity == 8,
        )

        before = [(batch.batch_id, batch.quantity) for batch in database_batches]
        result = supply_service.issue_supplies(test_camp_id, "Water", 100)
        check("too much water refused", not result["ok"])
        after = supply_repository.load_supplies_for_camp(test_camp_id)
        check("refused issue changes nothing", before == [
            (batch.batch_id, batch.quantity) for batch in after
        ])
        # The first change matches, the second one read an old quantity.
        stale = supply_repository.apply_supply_changes(
            [
                (after[0].batch_id, after[0].quantity, 1),
                (after[1].batch_id, after[1].quantity + 1, 1),
            ],
            [],
        )
        after_stale = supply_repository.load_supplies_for_camp(test_camp_id)
        check("stock changed by somebody else is not issued twice", not stale)
        check("a stale issue saves nothing at all", before == [
            (batch.batch_id, batch.quantity) for batch in after_stale
        ])
        result = supply_service.issue_supplies(test_camp_id, "Unknown", 1)
        check("unknown item refused", not result["ok"])
        check("refused issues keep undo history", undo_manager.count() == 2)
        undo_manager.clear()

        old = supply_service.add_supply(test_camp_id, "Bread", 40, 3)
        with open_cursor() as cursor:
            cursor.execute(
                "UPDATE supply_batches SET created_at = "
                "created_at - INTERVAL 5 DAY WHERE batch_id = %s",
                (old.batch_id,),
            )
        days = {
            batch.batch_id: batch.expiry_days
            for batch in supply_repository.load_supplies_for_camp(test_camp_id)
        }
        check("expiry counts down from the day it arrived",
              days[old.batch_id] == -2)
        check("expired stock is not issued",
              not supply_service.issue_supplies(test_camp_id, "Bread", 1)["ok"])
        check("expired stock can be removed",
              supply_service.discard_expired(test_camp_id) == 1)
        check("removed stock leaves no undo record", undo_manager.count() == 0)

        camp_repository.change_occupancy(test_camp_id, 20)
        supply_service.add_supply(test_camp_id, "Drinking water", 30, 30)
        supply_service.add_supply(test_camp_id, "Flour bags", 10, 90)
        short = next(
            camp for camp in supply_service.shortages()
            if camp["camp_id"] == test_camp_id
        )
        check("a camp with half a day of water and no medicine is short",
              short["short"] == ["Water for 0.5 days", "No medicine"])
        supply_service.add_supply(test_camp_id, "Drinking water", 300, 30)
        supply_service.add_supply(test_camp_id, "Medicine kits", 2, 90)
        check("a stocked camp leaves the list", test_camp_id not in [
            camp["camp_id"] for camp in supply_service.shortages()
        ])
        camp_repository.change_occupancy(test_camp_id, -20)
        undo_manager.clear()

        extra = supply_service.add_supply(test_camp_id, "Tents", 2, 20)
        result = undo_service.perform_undo()
        check("undo removes added supply", extra.batch_id not in [
            batch.batch_id
            for batch in supply_repository.load_supplies_for_camp(test_camp_id)
        ])
        undo_manager.record_action(
            ActionNames.ADD_CAMP,
            str(test_camp_id),
            "Supply Test Camp",
        )
        camp_repository.change_occupancy(test_camp_id, 1)
        result = undo_service.perform_undo()
        check(
            "undo keeps a camp with people in it",
            "error" in result
            and camp_repository.load_camp(test_camp_id) is not None,
        )
        camp_repository.change_occupancy(test_camp_id, -1)
        result = undo_service.perform_undo()
        check("undo removes camp", camp_repository.load_camp(test_camp_id) is None)

        undo_manager.record_action(
            ActionNames.ADD_CAMP,
            str(test_camp_id),
            "Supply Test Camp",
        )
        real_delete_camp = camp_repository.delete_camp

        def failing_delete_camp(camp_id):
            raise mysql.connector.Error("test undo failure")

        camp_repository.delete_camp = failing_delete_camp
        try:
            try:
                undo_service.perform_undo()
            except mysql.connector.Error:
                pass
            check("failed undo keeps history", undo_manager.count() == 1)
            failed_entries = audit_logger.read_entries(
                10,
                action=ActionNames.UNDO_ACTION,
                result="FAILED",
            )
            check("failed undo writes audit entry", len(failed_entries) >= 1)
        finally:
            camp_repository.delete_camp = real_delete_camp
    except mysql.connector.Error as error:
        print("Database test failed:", error)
        failures += 1
    finally:
        if test_camp_id is not None:
            camp_repository.delete_camp(test_camp_id)

    if failures == 0:
        print("ALL PASS")
    else:
        print(f"{failures} checks failed")


if __name__ == "__main__":
    main()
