# This file holds the admin sign in routes.

import mysql.connector
from flask import Blueprint, jsonify, request, session

from backend.config import ON_VERCEL, SECRET_KEY_IS_SET
from backend.logging_tools.action_names import ActionNames
from backend.logging_tools.app_logger import get_logger
from backend.services.auth_service import (
    PASSWORD_MAX,
    USERNAME_MAX,
    TooManyAttemptsError,
    hash_source,
)


logger = get_logger("auth_routes")


# Vercel sets this header itself, so a visitor cannot fake it there.
def client_source():
    address = request.remote_addr
    if ON_VERCEL:
        address = request.headers.get("X-Real-IP", address)
    return hash_source(address)


def create_auth_routes(auth_service, audit_logger):
    routes = Blueprint("auth", __name__)

    @routes.get("/api/session")
    def get_session():
        return jsonify(
            {
                "signed_in": "username" in session,
                "username": session.get("username"),
            }
        )

    @routes.post("/api/session")
    def sign_in():
        # Without a shared key every server instance would sign its own cookies.
        if ON_VERCEL and not SECRET_KEY_IS_SET:
            return jsonify({"error": "Sign in needs SECRET_KEY to be set"}), 503
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Request must contain JSON data"}), 400
        username = data.get("username")
        password = data.get("password")
        if (not isinstance(username, str) or not isinstance(password, str)
                or not username.strip() or not password
                or len(username) > USERNAME_MAX
                or len(password) > PASSWORD_MAX):
            return jsonify({"error": "Enter your username and password"}), 400
        try:
            name = auth_service.sign_in(
                username.strip(),
                password,
                client_source(),
            )
        except TooManyAttemptsError:
            return jsonify(
                {"error": "Too many failed attempts. Try again in 15 minutes."}
            ), 429
        except mysql.connector.Error as error:
            logger.error("Could not sign in: %s", error)
            return jsonify({"error": "Could not reach the database"}), 500
        if name is None:
            audit_logger.log_error(
                "public",
                ActionNames.SIGN_IN,
                "session",
                "Wrong username or password",
            )
            return jsonify({"error": "Wrong username or password"}), 401
        session.clear()
        session["username"] = name
        session.permanent = True
        audit_logger.log_action(name, ActionNames.SIGN_IN, "session", "Signed in")
        return jsonify({"signed_in": True, "username": name})

    @routes.delete("/api/session")
    def sign_out():
        name = session.get("username")
        if name is not None:
            audit_logger.log_action(
                name,
                ActionNames.SIGN_OUT,
                "session",
                "Signed out",
            )
        session.clear()
        return jsonify({"signed_in": False, "username": None})

    return routes
