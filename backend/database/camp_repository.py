import mysql.connector

from backend.database.db_connection import get_connection
from backend.logging_tools.app_logger import get_logger
from backend.models.camp import Camp


logger = get_logger("camp_repository")


def insert_camp(name, district, capacity, area_id=None):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO camps (name, district, capacity, area_id) "
            "VALUES (%s, %s, %s, %s)",
            (name, district, capacity, area_id),
        )
        connection.commit()
        camp_id = cursor.lastrowid
        cursor.execute(
            "SELECT created_at FROM camps WHERE camp_id = %s",
            (camp_id,),
        )
        row = cursor.fetchone()
        return camp_id, str(row[0])
    except mysql.connector.Error as error:
        logger.error("Could not insert camp: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def camp_exists_by_name_and_district(name, district):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT camp_id FROM camps "
            "WHERE LOWER(name) = LOWER(%s) "
            "AND LOWER(district) = LOWER(%s) LIMIT 1",
            (name, district),
        )
        return cursor.fetchone() is not None
    except mysql.connector.Error as error:
        logger.error("Could not check for duplicate camp: %s", error)
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def load_camp(camp_id):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT c.camp_id, c.name, c.district, c.capacity, "
            "c.current_occupancy, c.created_at, c.area_id, a.name "
            "FROM camps c LEFT JOIN areas a ON c.area_id = a.area_id "
            "WHERE c.camp_id = %s",
            (camp_id,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return Camp(
            row[0],
            row[1],
            row[2],
            row[3],
            row[4],
            row[5],
            row[6],
            row[7],
        )
    except mysql.connector.Error as error:
        logger.error("Could not load camp: %s", error)
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def delete_camp(camp_id):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("DELETE FROM camps WHERE camp_id = %s", (camp_id,))
        connection.commit()
        return cursor.rowcount == 1
    except mysql.connector.Error as error:
        logger.error("Could not delete camp: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def change_occupancy(camp_id, change):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE camps SET current_occupancy = current_occupancy + %s "
            "WHERE camp_id = %s "
            "AND current_occupancy + %s >= 0 "
            "AND current_occupancy + %s <= capacity",
            (change, camp_id, change, change),
        )
        connection.commit()
        return cursor.rowcount == 1
    except mysql.connector.Error as error:
        logger.error("Could not change camp occupancy: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def load_all_camps():
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT c.camp_id, c.name, c.district, c.capacity, "
            "c.current_occupancy, c.created_at, c.area_id, a.name "
            "FROM camps c LEFT JOIN areas a ON c.area_id = a.area_id "
            "ORDER BY c.created_at DESC, c.camp_id DESC"
        )
        camps = []
        for row in cursor.fetchall():
            camps.append(
                Camp(
                    row[0],
                    row[1],
                    row[2],
                    row[3],
                    row[4],
                    row[5],
                    row[6],
                    row[7],
                )
            )
        return camps
    except mysql.connector.Error as error:
        logger.error("Could not load camps: %s", error)
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
