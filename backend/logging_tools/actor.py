# This file tells the audit log who is acting.

from flask import has_request_context, session


def current_actor():
    if not has_request_context():
        return "system"
    return session.get("username", "public")
