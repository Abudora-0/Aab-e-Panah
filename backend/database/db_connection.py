# This file handles database connections.

from contextlib import contextmanager

import mysql.connector

from backend.config import (
    DB_HOST,
    DB_NAME,
    DB_PASSWORD,
    DB_PORT,
    DB_SSL_CA,
    DB_USER,
)
from backend.logging_tools.app_logger import get_logger


logger = get_logger("database")


def get_connection():
    settings = {
        "host": DB_HOST,
        "port": DB_PORT,
        "user": DB_USER,
        "password": DB_PASSWORD,
        "database": DB_NAME,
    }
    # Hosted databases need a verified TLS connection.
    if DB_SSL_CA:
        settings["ssl_ca"] = DB_SSL_CA
        settings["ssl_verify_cert"] = True
    return mysql.connector.connect(**settings)


# Commits when the block ends well and rolls back when it raises.
@contextmanager
def open_cursor():
    connection = get_connection()
    cursor = None
    try:
        cursor = connection.cursor()
        yield cursor
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def test_connection():
    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        return True
    except mysql.connector.Error as error:
        logger.error("Database connection test failed: %s", error)
        return False
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
