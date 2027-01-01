# This file signs admins in and out, and changes their passwords.

import hashlib
import hmac
import secrets

from werkzeug.security import check_password_hash, generate_password_hash

from backend.config import SECRET_KEY
from backend.database import admin_repository
from backend.services.rate_limiter import RateLimiter


PASSWORD_MIN = 10
PASSWORD_MAX = 200
USERNAME_MAX = 50
FAILED_SIGN_INS = 5
SIGN_IN_WINDOW = 15 * 60

# No 0, O, 1 or I, so a recovery code can be copied by hand.
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 16


class TooManyAttemptsError(Exception):
    pass


# The raw address is never stored, only a keyed hash of it.
def hash_source(address):
    return hmac.new(
        SECRET_KEY.encode("utf-8"),
        str(address).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def read_code(code):
    return code.replace("-", "").replace(" ", "").upper()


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

    # Returns the name and password hash, or None.
    def sign_in(self, username, password, source):
        if self.limiter.is_blocked(source):
            raise TooManyAttemptsError()
        admin = self.store.find_admin(username)
        password_hash = self.spare_hash if admin is None else admin[2]
        matches = check_password_hash(password_hash, password)
        if admin is None or not matches:
            self.limiter.record(source)
            return None
        return admin[1], admin[2]

    # The cookie carries this, so it stops working once the password changes.
    def session_key(self, password_hash):
        return hash_source(password_hash)

    def session_is_current(self, username, key):
        admin = self.store.find_admin(username)
        if admin is None:
            return False
        return hmac.compare_digest(self.session_key(admin[2]), str(key))

    def save_admin(self, username, password):
        username = username.strip()
        if not username or len(username) > USERNAME_MAX:
            raise ValueError("Username must be 1 to 50 characters")
        self._check_password(password)
        self.store.save_admin(username, generate_password_hash(password))

    # Only the hash is stored, so the code is shown once and never again.
    def new_recovery_code(self, username):
        code = "".join(
            secrets.choice(CODE_LETTERS) for _ in range(CODE_LENGTH)
        )
        self.store.save_recovery(username, generate_password_hash(code))
        return "-".join(
            code[start:start + 4] for start in range(0, CODE_LENGTH, 4)
        )

    # A used code is replaced, so each one works a single time.
    def reset_password(self, username, code, password, source):
        if self.limiter.is_blocked(source):
            raise TooManyAttemptsError()
        self._check_password(password)
        admin = self.store.find_admin(username)
        code_hash = None
        if admin is not None:
            code_hash = self.store.find_recovery(admin[1])
        matches = check_password_hash(
            code_hash or self.spare_hash,
            read_code(code),
        )
        if code_hash is None or not matches:
            self.limiter.record(source)
            return None
        self.save_admin(admin[1], password)
        return self.new_recovery_code(admin[1])

    def _check_password(self, password):
        if len(password) < PASSWORD_MIN or len(password) > PASSWORD_MAX:
            raise ValueError("Password must be 10 to 200 characters")
