# Tests use this to act as a signed in admin. The account gets a random
# password and is removed when the test ends.

import atexit
import secrets

from backend.database import admin_repository
from backend.services.auth_service import AuthService


def admin_client(app, username="test-admin"):
    service = AuthService()
    if admin_repository.find_admin(username) is None:
        service.save_admin(username, secrets.token_urlsafe(16))
        atexit.register(admin_repository.delete_admin, username)
    password_hash = admin_repository.find_admin(username)[2]
    client = app.test_client()
    with client.session_transaction() as session:
        session["username"] = username
        session["key"] = service.session_key(password_hash)
    return client
