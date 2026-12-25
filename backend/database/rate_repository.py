# This file stores recent attempts, so limits hold on every server instance.

from backend.database.db_connection import open_cursor


def load_event_times(kind, source_hash):
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT event_time FROM rate_events "
            "WHERE kind = %s AND source_hash = %s ORDER BY event_time ASC",
            (kind, source_hash),
        )
        return [row[0] for row in cursor.fetchall()]


def add_event(kind, source_hash, event_time, oldest_time):
    with open_cursor() as cursor:
        cursor.execute(
            "DELETE FROM rate_events WHERE kind = %s AND event_time < %s",
            (kind, oldest_time),
        )
        cursor.execute(
            "INSERT INTO rate_events (kind, source_hash, event_time) "
            "VALUES (%s, %s, %s)",
            (kind, source_hash, event_time),
        )
