# This file signs admins in and out.

import hashlib
import hmac

from werkzeug.security import check_password_hash, generate_password_hash

from backend.config import SECRET_KEY
from backend.database import admin_repository
from backend.services.rate_limiter import RateLimiter


PASSWORD_MIN = 10
PASSWORD_MAX = 200
USERNAME_MAX = 50
FAILED_SIGN_INS = 5
SIGN_IN_WINDOW = 15 * 60


class TooManyAttemptsError(Exception):
    pass


# The raw address is never stored, only a keyed hash of it.
def hash_source(address):
    return hmac.new(
        SECRET_KEY.encode("utf-8"),
        str(address).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


class AuthService:
    def __init__(self, store=None, limiter=None):
        self.store = store or admin_repository
        self.limiter = limiter or RateLimiter(
            "SIGN_IN",
            FAILED_SIGN_INS,
            SIGN_IN_WINDOW,
        )
        # Unknown names are checked against this, so they take just as long.
        self.spare_hash = generate_password_hash("no such admin")

    def sign_in(self, username, password, source):
        if self.limiter.is_blocked(source):
            raise TooManyAttemptsError()
        admin = self.store.find_admin(username)
        password_hash = self.spare_hash if admin is None else admin[2]
        matches = check_password_hash(password_hash, password)
        if admin is None or not matches:
            self.limiter.record(source)
            return None
        return admin[1]

    def save_admin(self, username, password):
        username = username.strip()
        if not username or len(username) > USERNAME_MAX:
            raise ValueError("Username must be 1 to 50 characters")
        if len(password) < PASSWORD_MIN or len(password) > PASSWORD_MAX:
            raise ValueError("Password must be 10 to 200 characters")
        self.store.save_admin(username, generate_password_hash(password))
