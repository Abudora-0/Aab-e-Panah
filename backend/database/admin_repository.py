# This file stores admin accounts.

from backend.database.db_connection import open_cursor


def find_admin(username):
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT admin_id, username, password_hash FROM admins "
            "WHERE username = %s",
            (username,),
        )
        return cursor.fetchone()


def save_admin(username, password_hash):
    with open_cursor() as cursor:
        cursor.execute(
            "INSERT INTO admins (username, password_hash) VALUES (%s, %s) "
            "ON DUPLICATE KEY UPDATE password_hash = VALUES(password_hash)",
            (username, password_hash),
        )


def delete_admin(username):
    with open_cursor() as cursor:
        cursor.execute("DELETE FROM admins WHERE username = %s", (username,))
        return cursor.rowcount == 1
