# This file sets up the database tables and loads the data files.

import sys
from pathlib import Path

import mysql.connector

PROJECT_FOLDER = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_FOLDER))

from backend.database.db_connection import get_connection
from backend.database.load_data import load_all
from backend.logging_tools.app_logger import get_logger


logger = get_logger("database_setup")


def run_sql_file(file_name):
    file_path = Path(__file__).resolve().parent / file_name
    sql_text = file_path.read_text(encoding="utf-8")
    statements = sql_text.split(";")

    connection = None
    cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor()

        for statement in statements:
            clean_statement = statement.strip()
            if clean_statement:
                cursor.execute(clean_statement)

        connection.commit()
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def main():
    try:
        print(
            "Warning: setup clears every table except the admin accounts, "
            "then loads the data files. Existing data will be lost."
        )
        answer = input("Type YES to continue: ")
        if answer != "YES":
            print("Setup stopped. The database was not changed.")
            return

        print("Creating tables...")
        run_sql_file("schema.sql")
        print("Tables are ready.")

        print("Loading areas, roads and demo data...")
        load_all()
        print("Data loaded.")
        print("Database setup complete. Add an admin with scripts/create_admin.py")
    except (OSError, mysql.connector.Error) as error:
        logger.error("Database setup failed: %s", error)
        print("Database setup failed:", error)


if __name__ == "__main__":
    main()
