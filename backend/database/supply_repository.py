import mysql.connector

from backend.database.db_connection import get_connection, open_cursor
from backend.logging_tools.app_logger import get_logger
from backend.models.supply_batch import SupplyBatch


logger = get_logger("supply_repository")

# The stored number is counted from the day the batch arrived.
DAYS_LEFT = "expiry_days - DATEDIFF(CURRENT_DATE, DATE(created_at))"


def load_items():
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT name, unit, need, covers FROM supply_items ORDER BY name"
        )
        return [
            {"name": row[0], "unit": row[1], "need": row[2], "covers": row[3]}
            for row in cursor.fetchall()
        ]


def load_usable_stock():
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT camp_id, item_name, quantity FROM supply_batches "
            "WHERE " + DAYS_LEFT + " >= 0"
        )
        return cursor.fetchall()


def insert_supply(camp_id, item_name, quantity, expiry_days):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO supply_batches "
            "(camp_id, item_name, quantity, expiry_days) "
            "VALUES (%s, %s, %s, %s)",
            (camp_id, item_name, quantity, expiry_days),
        )
        connection.commit()
        return cursor.lastrowid
    except mysql.connector.Error as error:
        logger.error("Could not insert supply: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def load_supplies_for_camp(camp_id):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT batch_id, item_name, quantity, " + DAYS_LEFT +
            " FROM supply_batches WHERE camp_id = %s ORDER BY batch_id ASC",
            (camp_id,),
        )
        batches = []
        for row in cursor.fetchall():
            batches.append(SupplyBatch(row[0], row[1], row[2], row[3]))
        return batches
    except mysql.connector.Error as error:
        logger.error("Could not load supplies: %s", error)
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def delete_supply(batch_id):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "DELETE FROM supply_batches WHERE batch_id = %s",
            (batch_id,),
        )
        connection.commit()
        return cursor.rowcount == 1
    except mysql.connector.Error as error:
        logger.error("Could not delete supply: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


# Every change names the quantity that was read. If somebody else issued from
# the same batch meanwhile, nothing is saved and this returns False.
def apply_supply_changes(updates, deletions):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        for batch_id, old_quantity, quantity in updates:
            cursor.execute(
                "UPDATE supply_batches SET quantity = %s "
                "WHERE batch_id = %s AND quantity = %s",
                (quantity, batch_id, old_quantity),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return False
        for batch_id, old_quantity in deletions:
            cursor.execute(
                "DELETE FROM supply_batches "
                "WHERE batch_id = %s AND quantity = %s",
                (batch_id, old_quantity),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return False
        connection.commit()
        return True
    except mysql.connector.Error as error:
        logger.error("Could not apply supply changes: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
