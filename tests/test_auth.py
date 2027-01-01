import os
import secrets
import sys
from pathlib import Path

import mysql.connector

PROJECT_FOLDER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_FOLDER))
os.environ["AUDIT_LOG_FILE"] = str(PROJECT_FOLDER / "logs" / "test_auth_audit.log")

from backend.app import PUBLIC_ENDPOINTS, app
from backend.database import admin_repository
from backend.services.auth_service import AuthService
from backend.services.rate_limiter import RateLimiter
from tests.admin_client import admin_client


failures = 0


def check(label, condition):
    global failures
    if condition:
        print("PASS:", label)
    else:
        print("FAIL:", label)
        failures += 1


class FakeStore:
    def __init__(self):
        self.events = []

    def load_event_times(self, kind, source):
        return [item[2] for item in self.events if item[:2] == (kind, source)]

    def add_event(self, kind, source, event_time, oldest_time):
        self.events.append((kind, source, event_time))


def check_rate_limiter():
    now = [1000]
    limiter = RateLimiter("TEST", 3, 60, FakeStore(), lambda: now[0])
    for _ in range(3):
        check("attempt within the limit is allowed", not limiter.is_blocked("a"))
        limiter.record("a")
    check("attempt over the limit is blocked", limiter.is_blocked("a"))
    check("another source is not blocked", not limiter.is_blocked("b"))
    now[0] += 61
    check("old attempts leave the window", not limiter.is_blocked("a"))


def check_route_protection():
    client = app.test_client()
    unprotected = []
    for rule in app.url_map.iter_rules():
        if rule.endpoint in PUBLIC_ENDPOINTS:
            continue
        url = rule.rule
        for argument in rule.arguments:
            for kind in ("int:", "path:", ""):
                url = url.replace("<" + kind + argument + ">", "1")
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            response = client.open(url, method=method)
            expected = 401 if url.startswith("/api/") else 302
            if response.status_code != expected:
                unprotected.append(method + " " + url)
    check("every other route needs an admin " + str(unprotected), not unprotected)

    for url in (
        "/api/requests",
        "/api/reports",
        "/api/audit",
        "/api/undo/history",
        "/api/camps/1/supplies",
    ):
        check("public cannot read " + url, client.get(url).status_code == 401)
    for url in ("/", "/login", "/api/camps", "/api/roads", "/api/areas/tree"):
        check("public can open " + url, client.get(url).status_code == 200)
    check("admin page opens for an admin",
          admin_client(app).get("/admin").status_code == 200)

    client.set_cookie("session", "eyJ1c2VybmFtZSI6ImFkbWluIn0.fake.signature")
    check("forged cookie is refused", client.get("/api/requests").status_code == 401)
    check("pages cannot be framed",
          "frame-ancestors 'none'"
          in client.get("/").headers["Content-Security-Policy"])


def check_sign_in():
    username = "test-" + secrets.token_hex(4)
    password = secrets.token_urlsafe(16)
    service = AuthService()
    # A new address every run, so old test attempts cannot block this one.
    address = "test-" + secrets.token_hex(8)
    client = app.test_client()
    client.environ_base["REMOTE_ADDR"] = address
    try:
        try:
            service.save_admin(username, "short")
            check("short password is refused", False)
        except ValueError:
            check("short password is refused", True)
        service.save_admin(username, password)
        check("password is stored as a hash",
              password not in admin_repository.find_admin(username)[2])
        body = {"username": username, "password": password}
        good = client.post("/api/session", json=body)
        check("sign in works", good.status_code == 200)
        cookie = good.headers["Set-Cookie"]
        check("cookie is HttpOnly and SameSite",
              "HttpOnly" in cookie and "SameSite=Strict" in cookie)
        check("signed in admin can read requests",
              client.get("/api/requests").status_code == 200)
        client.delete("/api/session")
        check("sign out ends access",
              client.get("/api/requests").status_code == 401)

        client.post("/api/session", json=body)
        check("a short sign in cookie ends with the browser",
              "Expires=" not in client.post("/api/session", json=body)
              .headers["Set-Cookie"])
        kept = client.post("/api/session", json=dict(body, remember=True))
        check("keep me signed in sets a lasting cookie",
              "Expires=" in kept.headers["Set-Cookie"])

        other = app.test_client()
        other.post("/api/session", json=body)
        fresh = secrets.token_urlsafe(16)
        check("changing needs the current password",
              client.post("/api/account/password", json={
                  "current": "wrong password", "password": fresh,
              }).status_code == 403)
        check("password can be changed",
              client.post("/api/account/password", json={
                  "current": password, "password": fresh,
              }).status_code == 200)
        check("this device stays signed in",
              client.get("/api/requests").status_code == 200)
        check("other devices are signed out",
              other.get("/api/requests").status_code == 401)

        made = client.post("/api/account/recovery-code",
                           json={"current": fresh}).json
        code = made["recovery_code"]
        password = secrets.token_urlsafe(16)
        reset = {"username": username, "code": "AAAA-AAAA-AAAA-AAAA",
                 "password": password}
        visitor = app.test_client()
        visitor.environ_base["REMOTE_ADDR"] = address + "-reset"
        check("wrong recovery code is refused",
              visitor.post("/api/password/reset", json=reset).status_code == 401)
        check("short new password is refused",
              visitor.post("/api/password/reset", json=dict(
                  reset, code=code, password="short")).status_code == 400)
        done = visitor.post("/api/password/reset",
                            json=dict(reset, code=code.lower()))
        check("the recovery code resets the password",
              done.status_code == 200 and done.json["recovery_code"] != code)
        check("a used code stops working",
              visitor.post("/api/password/reset", json=dict(
                  reset, code=code)).status_code == 401)
        check("the old cookie ends after a reset",
              client.get("/api/requests").status_code == 401)
        body = {"username": username, "password": password}
        check("the new password signs in",
              client.post("/api/session", json=body).status_code == 200)
        client.delete("/api/session")

        check("empty sign in returns 400",
              client.post("/api/session", json={}).status_code == 400)
        wrong = dict(body, password="wrong password")
        unknown = dict(body, username="nobody-" + secrets.token_hex(4))
        first = client.post("/api/session", json=wrong)
        second = client.post("/api/session", json=unknown)
        check("wrong name and wrong password look the same",
              first.status_code == second.status_code == 401
              and first.json == second.json)
        for _ in range(3):
            client.post("/api/session", json=wrong)
        check("five failures lock the source",
              client.post("/api/session", json=body).status_code == 429)
    finally:
        admin_repository.delete_admin(username)


def main():
    global failures
    try:
        check_rate_limiter()
        check_route_protection()
        check_sign_in()
    except mysql.connector.Error as error:
        print("Database test failed:", error)
        failures += 1

    if failures == 0:
        print("ALL PASS")
    else:
        print(str(failures) + " checks failed")


if __name__ == "__main__":
    main()
