import mysql.connector

from backend.database.db_connection import get_connection
from backend.logging_tools.app_logger import get_logger


logger = get_logger("road_repository")


def load_all_roads():
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT road_id, area_a_id, area_b_id, distance_km, status, path "
            "FROM roads ORDER BY road_id ASC"
        )
        return cursor.fetchall()
    except mysql.connector.Error as error:
        logger.error("Could not load roads: %s", error)
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def insert_road(area_a_id, area_b_id, distance_km):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO roads (area_a_id, area_b_id, distance_km) "
            "VALUES (%s, %s, %s)",
            (area_a_id, area_b_id, distance_km),
        )
        connection.commit()
        return cursor.lastrowid
    except mysql.connector.Error as error:
        logger.error("Could not insert road: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def delete_road(road_id):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("DELETE FROM roads WHERE road_id = %s", (road_id,))
        connection.commit()
        return cursor.rowcount == 1
    except mysql.connector.Error as error:
        logger.error("Could not delete road: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def update_road_status(road_id, status):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE roads SET status = %s WHERE road_id = %s",
            (status, road_id),
        )
        connection.commit()
        return cursor.rowcount == 1
    except mysql.connector.Error as error:
        logger.error("Could not update road status: %s", error)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def find_road(road_id):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT road_id, area_a_id, area_b_id, distance_km, status "
            "FROM roads WHERE road_id = %s",
            (road_id,),
        )
        return cursor.fetchone()
    except mysql.connector.Error as error:
        logger.error("Could not find road: %s", error)
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def road_exists_between(area_a_id, area_b_id):
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT road_id FROM roads "
            "WHERE (area_a_id = %s AND area_b_id = %s) "
            "OR (area_a_id = %s AND area_b_id = %s) LIMIT 1",
            (area_a_id, area_b_id, area_b_id, area_a_id),
        )
        return cursor.fetchone() is not None
    except mysql.connector.Error as error:
        logger.error("Could not check for duplicate road: %s", error)
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
