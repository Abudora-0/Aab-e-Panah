# This file holds the admin sign in routes.

import time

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

# Without "keep me signed in" the cookie dies with the browser, or after this.
SHORT_SESSION = 8 * 60 * 60


# Vercel sets this header itself, so a visitor cannot fake it there.
def client_source():
    address = request.remote_addr
    if ON_VERCEL:
        address = request.headers.get("X-Real-IP", address)
    return hash_source(address)


# The signed in name, or None once the cookie is old or the password changed.
def signed_in_admin(auth_service):
    username = session.get("username")
    if username is None:
        return None
    until = session.get("until")
    expired = until is not None and until < time.time()
    if expired or not auth_service.session_is_current(
            username, session.get("key")):
        session.clear()
        return None
    return username


def start_session(auth_service, username, password_hash, remember):
    session.clear()
    session["username"] = username
    session["key"] = auth_service.session_key(password_hash)
    session.permanent = remember
    if not remember:
        session["until"] = int(time.time()) + SHORT_SESSION


# Returns the named text fields, or None when any is missing or too long.
def read_fields(*names):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    values = []
    for name in names:
        value = data.get(name)
        if (not isinstance(value, str) or not value.strip()
                or len(value) > PASSWORD_MAX):
            return None
        values.append(value)
    return values


def create_auth_routes(auth_service, audit_logger):
    routes = Blueprint("auth", __name__)

    def too_many():
        return jsonify(
            {"error": "Too many failed attempts. Try again in 15 minutes."}
        ), 429

    def database_down(error):
        logger.error("Account request failed: %s", error)
        return jsonify({"error": "Could not reach the database"}), 500

    @routes.get("/api/session")
    def get_session():
        try:
            username = signed_in_admin(auth_service)
        except mysql.connector.Error as error:
            return database_down(error)
        return jsonify(
            {"signed_in": username is not None, "username": username}
        )

    @routes.post("/api/session")
    def sign_in():
        # Without a shared key every server instance would sign its own cookies.
        if ON_VERCEL and not SECRET_KEY_IS_SET:
            return jsonify({"error": "Sign in needs SECRET_KEY to be set"}), 503
        fields = read_fields("username", "password")
        if fields is None or len(fields[0]) > USERNAME_MAX:
            return jsonify({"error": "Enter your username and password"}), 400
        username, password = fields
        remember = request.get_json(silent=True).get("remember") is True
        try:
            admin = auth_service.sign_in(
                username.strip(),
                password,
                client_source(),
            )
        except TooManyAttemptsError:
            return too_many()
        except mysql.connector.Error as error:
            return database_down(error)
        if admin is None:
            audit_logger.log_error(
                "public",
                ActionNames.SIGN_IN,
                "session",
                "Wrong username or password",
            )
            return jsonify({"error": "Wrong username or password"}), 401
        name, password_hash = admin
        start_session(auth_service, name, password_hash, remember)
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

    @routes.post("/api/password/reset")
    def reset_password():
        fields = read_fields("username", "code", "password")
        if fields is None:
            return jsonify(
                {"error": "Enter your username, recovery code and new password"}
            ), 400
        username, code, password = fields
        try:
            new_code = auth_service.reset_password(
                username.strip(),
                code,
                password,
                client_source(),
            )
        except TooManyAttemptsError:
            return too_many()
        except ValueError as error:
            return jsonify({"error": str(error)}), 400
        except mysql.connector.Error as error:
            return database_down(error)
        if new_code is None:
            audit_logger.log_error(
                "public",
                ActionNames.RESET_PASSWORD,
                "session",
                "Wrong username or recovery code",
            )
            return jsonify({"error": "Wrong username or recovery code"}), 401
        audit_logger.log_action(
            username.strip(),
            ActionNames.RESET_PASSWORD,
            "session",
            "Password reset with a recovery code",
        )
        session.clear()
        return jsonify({"recovery_code": new_code})

    # Both account changes ask for the password again, in case a signed in
    # computer was left open.
    def check_current_password(password):
        return auth_service.sign_in(
            session["username"], password, client_source()
        )

    @routes.post("/api/account/password")
    def change_password():
        fields = read_fields("current", "password")
        if fields is None:
            return jsonify({"error": "Enter both passwords"}), 400
        current, password = fields
        name = session["username"]
        remember = session.permanent
        try:
            if check_current_password(current) is None:
                return jsonify({"error": "Your current password is wrong"}), 403
            auth_service.save_admin(name, password)
            admin = auth_service.sign_in(name, password, client_source())
        except TooManyAttemptsError:
            return too_many()
        except ValueError as error:
            return jsonify({"error": str(error)}), 400
        except mysql.connector.Error as error:
            return database_down(error)
        start_session(auth_service, name, admin[1], remember)
        audit_logger.log_action(
            name, ActionNames.CHANGE_PASSWORD, "session", "Password changed"
        )
        return jsonify({"message": "Password changed. Other devices are signed out."})

    @routes.post("/api/account/recovery-code")
    def recovery_code():
        fields = read_fields("current")
        if fields is None:
            return jsonify({"error": "Enter your password"}), 400
        try:
            if check_current_password(fields[0]) is None:
                return jsonify({"error": "Your current password is wrong"}), 403
            code = auth_service.new_recovery_code(session["username"])
        except TooManyAttemptsError:
            return too_many()
        except mysql.connector.Error as error:
            return database_down(error)
        audit_logger.log_action(
            session["username"],
            ActionNames.NEW_RECOVERY_CODE,
            "session",
            "New recovery code",
        )
        return jsonify({"recovery_code": code})

    return routes
