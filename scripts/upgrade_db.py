# This script adds the tables and data a newer version needs. It deletes nothing.

import sys
from pathlib import Path

import mysql.connector

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))

from backend.database.db_connection import open_cursor
from backend.database.load_data import load_supply_items


SCHEMA_FILE = PROJECT_FOLDER / "backend" / "database" / "schema.sql"


def additive_statements():
    lines = [
        line for line in SCHEMA_FILE.read_text(encoding="utf-8").split("\n")
        if not line.startswith("--")
    ]
    return [
        statement.strip() for statement in "\n".join(lines).split(";")
        if statement.strip().startswith("CREATE TABLE IF NOT EXISTS")
    ]


def main():
    try:
        with open_cursor() as cursor:
            for statement in additive_statements():
                cursor.execute(statement)
            load_supply_items(cursor)
    except (OSError, mysql.connector.Error) as error:
        print("Upgrade failed:", error)
        return 1
    print("The database is up to date. No data was removed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
