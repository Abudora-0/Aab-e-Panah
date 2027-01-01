# This file stores public flood reports.

from backend.database.db_connection import open_cursor
from backend.models.flood_report import FloodReport


REPORT_COLUMNS = (
    "report_id, tracking_code, kind, details, severity, source_hash, area_id, "
    "road_id, place_note, people, phone, lat, lng, status, request_id, "
    "reviewed_by, created_at"
)


def row_to_report(row):
    report = FloodReport(
        row[2],
        row[3],
        row[4],
        row[5],
        area_id=row[6],
        road_id=row[7],
        place_note=row[8],
        people=row[9],
        phone=row[10],
        lat=row[11],
        lng=row[12],
    )
    report.report_id = row[0]
    report.tracking_code = row[1]
    report.status = row[13]
    report.request_id = row[14]
    report.reviewed_by = row[15]
    report.created_at = str(row[16])
    return report


def insert_report(report):
    with open_cursor() as cursor:
        cursor.execute(
            "INSERT INTO flood_reports (tracking_code, kind, details, severity, "
            "source_hash, area_id, road_id, place_note, people, phone, lat, lng) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                report.tracking_code,
                report.kind,
                report.details,
                report.severity,
                report.source_hash,
                report.area_id,
                report.road_id,
                report.place_note,
                report.people,
                report.phone,
                report.lat,
                report.lng,
            ),
        )
        return cursor.lastrowid


# Pending reports need a review. Verified ones mark places that are flooded now.
def load_open_reports():
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT " + REPORT_COLUMNS + " FROM flood_reports "
            "WHERE status IN ('PENDING', 'VERIFIED') ORDER BY report_id ASC"
        )
        return [row_to_report(row) for row in cursor.fetchall()]


def find_report(report_id):
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT " + REPORT_COLUMNS + " FROM flood_reports "
            "WHERE report_id = %s",
            (report_id,),
        )
        row = cursor.fetchone()
        return None if row is None else row_to_report(row)


def find_repeat(report, minutes):
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT tracking_code FROM flood_reports "
            "WHERE source_hash = %s AND kind = %s AND details = %s "
            "AND area_id <=> %s AND road_id <=> %s AND place_note = %s "
            "AND status = 'PENDING' "
            "AND created_at >= NOW() - INTERVAL %s MINUTE LIMIT 1",
            (
                report.source_hash,
                report.kind,
                report.details,
                report.area_id,
                report.road_id,
                report.place_note,
                minutes,
            ),
        )
        row = cursor.fetchone()
        return None if row is None else row[0]


def find_by_code(tracking_code):
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT r.kind, r.status, r.created_at, q.status "
            "FROM flood_reports r "
            "LEFT JOIN aid_requests q ON r.request_id = q.request_id "
            "WHERE r.tracking_code = %s",
            (tracking_code,),
        )
        return cursor.fetchone()


def count_rejected_by_source(days):
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT source_hash, COUNT(*) FROM flood_reports "
            "WHERE status = 'REJECTED' "
            "AND created_at >= NOW() - INTERVAL %s DAY GROUP BY source_hash",
            (days,),
        )
        return dict(cursor.fetchall())


def load_flooded_areas():
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT area_id, severity FROM flood_reports "
            "WHERE status = 'VERIFIED' AND kind = 'AREA_FLOOD' "
            "AND area_id IS NOT NULL"
        )
        return cursor.fetchall()


# Requests that came from a public report, not typed in by an operator.
def load_request_ids():
    with open_cursor() as cursor:
        cursor.execute(
            "SELECT request_id FROM flood_reports WHERE request_id IS NOT NULL"
        )
        return {row[0] for row in cursor.fetchall()}


# The old status in the WHERE clause stops two admins handling one report.
def change_status(report_id, old_status, new_status, reviewer):
    with open_cursor() as cursor:
        cursor.execute(
            "UPDATE flood_reports SET status = %s, reviewed_by = %s, "
            "reviewed_at = CURRENT_TIMESTAMP "
            "WHERE report_id = %s AND status = %s",
            (new_status, reviewer, report_id, old_status),
        )
        return cursor.rowcount == 1


def link_request(report_id, request_id):
    with open_cursor() as cursor:
        cursor.execute(
            "UPDATE flood_reports SET request_id = %s WHERE report_id = %s",
            (request_id, report_id),
        )


def delete_report(report_id):
    with open_cursor() as cursor:
        cursor.execute(
            "DELETE FROM flood_reports WHERE report_id = %s",
            (report_id,),
        )
