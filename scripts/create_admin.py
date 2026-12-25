# This script creates an admin account, or resets its password.

import getpass
import sys
from pathlib import Path

import mysql.connector

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))

from backend.services.auth_service import AuthService


def main():
    username = input("Admin username: ")
    password = getpass.getpass("Password, at least 10 characters: ")
    if password != getpass.getpass("Repeat the password: "):
        print("The passwords do not match. Nothing was saved.")
        return 1
    try:
        AuthService().save_admin(username, password)
    except ValueError as error:
        print(error)
        return 1
    except mysql.connector.Error as error:
        print("Could not save the admin:", error)
        return 1
    print("Admin saved. Sign in at /login")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
