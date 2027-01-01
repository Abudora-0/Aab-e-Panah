# This file holds project configuration.

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv


PROJECT_FOLDER = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_FOLDER / ".env")

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "aab_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "aab_e_panah")
DB_SSL_CA = os.getenv("DB_SSL_CA", "")

ON_VERCEL = bool(os.getenv("VERCEL"))

# This key signs the admin cookie. A computer without one keeps its own in a
# file, so "keep me signed in" survives a restart.
def local_secret_key():
    path = PROJECT_FOLDER / ".secret_key"
    try:
        if not path.exists():
            path.write_text(secrets.token_hex(32), encoding="utf-8")
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return secrets.token_hex(32)


SECRET_KEY_IS_SET = bool(os.getenv("SECRET_KEY"))
SECRET_KEY = os.getenv("SECRET_KEY") or (
    secrets.token_hex(32) if ON_VERCEL else local_secret_key()
)

# Vercel functions can only write inside /tmp.
if ON_VERCEL:
    DEFAULT_LOG_FOLDER = Path("/tmp/aab-e-panah-logs")
else:
    DEFAULT_LOG_FOLDER = PROJECT_FOLDER / "logs"
LOG_FOLDER = Path(os.getenv("LOG_FOLDER", str(DEFAULT_LOG_FOLDER)))
