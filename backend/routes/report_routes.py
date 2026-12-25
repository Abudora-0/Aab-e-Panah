# This file holds the public report routes and the admin review routes.

import mysql.connector
from flask import Blueprint, jsonify, request

from backend.logging_tools.app_logger import get_logger
from backend.routes.auth_routes import client_source
from backend.services.report_service import ReportError


logger = get_logger("report_routes")


def create_report_routes(report_service):
    routes = Blueprint("reports", __name__)

    @routes.errorhandler(ReportError)
    def handle_report_error(error):
        return jsonify({"error": str(error)}), error.status

    @routes.errorhandler(mysql.connector.Error)
    def handle_database_error(error):
        logger.error("Report route failed: %s", error)
        return jsonify({"error": "Could not reach the database"}), 500

    @routes.post("/api/reports")
    def submit_report():
        code = report_service.submit(
            request.get_json(silent=True),
            client_source(),
        )
        return jsonify({"tracking_code": code}), 201

    @routes.get("/api/reports/track/<tracking_code>")
    def track_report(tracking_code):
        return jsonify(report_service.track(tracking_code))

    @routes.get("/api/reports")
    def review_reports():
        return jsonify(report_service.review_list())

    @routes.post("/api/reports/<int:report_id>/approve")
    def approve_report(report_id):
        return jsonify({"message": report_service.approve(report_id)})

    @routes.post("/api/reports/<int:report_id>/reject")
    def reject_report(report_id):
        return jsonify({"message": report_service.reject(report_id)})

    @routes.post("/api/reports/<int:report_id>/resolve")
    def resolve_report(report_id):
        return jsonify({"message": report_service.resolve(report_id)})

    return routes
