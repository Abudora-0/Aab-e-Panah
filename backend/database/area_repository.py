import mysql.connector

from backend.database.db_connection import get_connection
from backend.logging_tools.app_logger import get_logger


logger = get_logger("area_repository")


def load_all_areas():
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT area_id, name, level, parent_id, lat, lng, "
            "exposed_people, exposed_percent, exposed_from, pcode FROM areas "
            "ORDER BY area_id ASC"
        )
        return cursor.fetchall()
    except mysql.connector.Error as error:
        logger.error("Could not load areas: %s", error)
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def area_exists(area_id):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT area_id FROM areas WHERE area_id = %s",
            (area_id,),
        )
        return cursor.fetchone() is not None
    except mysql.connector.Error as error:
        logger.error("Could not check for area: %s", error)
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def area_exists_by_name_and_parent(name, parent_id):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        if parent_id is None:
            cursor.execute(
                "SELECT area_id FROM areas "
                "WHERE LOWER(name) = LOWER(%s) AND parent_id IS NULL LIMIT 1",
                (name,),
            )
        else:
            cursor.execute(
                "SELECT area_id FROM areas "
                "WHERE LOWER(name) = LOWER(%s) AND parent_id = %s LIMIT 1",
                (name, parent_id),
            )
        return cursor.fetchone() is not None
    except mysql.connector.Error as error:
        logger.error("Could not check for duplicate area: %s", error)
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def insert_area(name, level, parent_id, lat=None, lng=None):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO areas (name, level, parent_id, lat, lng) "
            "VALUES (%s, %s, %s, %s, %s)",
            (name, level, parent_id, lat, lng),
        )
        connection.commit()
        return cursor.lastrowid
    except mysql.connector.Error as error:
        logger.error("Could not insert area: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def delete_area(area_id):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("DELETE FROM areas WHERE area_id = %s", (area_id,))
        connection.commit()
        return cursor.rowcount == 1
    except mysql.connector.Error as error:
        logger.error("Could not delete area: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
