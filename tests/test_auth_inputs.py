"""Malformed client credentials must fail authentication without raising a server error."""
import re
import time

import pytest
from fastapi.testclient import TestClient

from engine.api import create_app
from engine.config import Settings


@pytest.fixture
def client():
    # /api/me and authentication checks do not need the database or background worker.
    app = create_app(Settings(password="test-password", agent_token="test-agent-token"))
    return TestClient(app, raise_server_exceptions=False)


@pytest.mark.parametrize("token", [
    b"9" * 5000 + b"." + b"0" * 64,
    b"9999999999." + b"9" * 5000 + b"." + b"0" * 64,
    b"9999999999." + b"\xff" * 64,
    b"9999999999.0." + b"\xff" * 64,
    b"9999999999.not-a-signature",
])
def test_malformed_owner_tokens_are_rejected_without_a_server_error(client, token):
    headers = [(b"authorization", b"Bearer " + token)]
    identity = client.get("/api/me", headers=headers)
    assert identity.status_code == 200
    assert identity.json()["owner"] is False
    assert client.get("/api/feedback", headers=headers).status_code == 401


def test_login_still_issues_a_working_owner_session(client):
    response = client.post("/api/login", json={"password": "test-password"})
    assert response.status_code == 200
    token = response.json()["token"]
    assert int(token.split(".")[0]) > time.time()
    assert client.get("/api/me").json()["owner"] is True
    client.cookies.clear()
    assert client.get("/api/me", headers={"Authorization": "Bearer " + token}).json()["owner"] is True


def test_concurrent_logout_requests_each_advance_the_persisted_epoch(fresh_db, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from engine import api
    from engine.db import get_meta

    app = create_app(Settings(db=fresh_db, password="test-password", agent_token="test-agent-token", tick_s=3600))
    with TestClient(app) as client:
        token = client.post("/api/login", json={"password": "test-password"}).json()["token"]
        client.cookies.clear()
        authorized = Barrier(2)
        read_epoch = Barrier(2)
        route = next(route for route in app.routes if route.path == "/api/logout/everywhere")
        dependency = route.dependant.dependencies[0]
        owner = dependency.call

        def both_authorized(request):
            owner(request)
            authorized.wait(timeout=5)

        dependency.call = both_authorized
        original_get = api.get_meta

        def read_together(conn, key, default=None):
            result = original_get(conn, key, default)
            if key == api.SESSION_EPOCH_KEY:
                read_epoch.wait(timeout=5)
            return result

        monkeypatch.setattr(api, "get_meta", read_together)
        headers = {"Authorization": "Bearer " + token}
        with ThreadPoolExecutor(max_workers=2) as executor:
            requests = [executor.submit(client.post, "/api/logout/everywhere", headers=headers) for _ in range(2)]
            assert [request.result().status_code for request in requests] == [200, 200]
        with app.state.db.connection() as conn:
            assert get_meta(conn, api.SESSION_EPOCH_KEY) == 2


def test_failed_logout_commit_keeps_the_committed_session_epoch(fresh_db, monkeypatch):
    from contextlib import contextmanager

    import psycopg

    app = create_app(Settings(db=fresh_db, password="test-password", agent_token="test-agent-token", tick_s=3600))
    with TestClient(app) as client:
        token = client.post("/api/login", json={"password": "test-password"}).json()["token"]
        client.cookies.clear()
        headers = {"Authorization": "Bearer " + token}
        connection = app.state.db.connection

        @contextmanager
        def failed_commit():
            with connection() as conn:
                yield conn
                raise psycopg.OperationalError("injected commit failure")

        monkeypatch.setattr(app.state.db, "connection", failed_commit)
        assert client.post("/api/logout/everywhere", headers=headers).status_code == 503
        assert client.get("/api/me", headers=headers).json()["owner"] is True


@pytest.fixture
def private(fresh_db):
    app = create_app(Settings(db=fresh_db, password="test-owner-password", agent_token="test-agent-token", tick_s=3600))
    with TestClient(app) as client:
        yield client


def sign_in(client, username="", password="test-owner-password"):
    credentials = {"password": password}
    if username:
        credentials["username"] = username
    reply = client.post("/api/login", json=credentials)
    assert reply.status_code == 200, reply.text
    return {"Authorization": "Bearer " + reply.json()["token"]}


@pytest.mark.parametrize("role", ["hand", "viewer"])
def test_private_ranch_permissions_and_removal(private, role):
    from engine.alerts import raise_alert

    c = private
    owner = sign_in(c)
    member = dict(username="River", password="river-password-123", role=role)
    row = c.post("/api/members", headers=owner, json=member).json()
    assert row == {"id": row["id"], "username": "river", "role": role}
    assert c.get("/api/members", headers=owner).json() == [row]
    assert c.post("/api/members", headers=owner, json=member).status_code == 409
    assert c.post("/api/members", headers=owner, json=member | {"role": "owner"}).status_code == 422
    with c.app.state.db.connection() as conn:
        conn.execute("INSERT INTO collar(id, name) VALUES (10, 'Daisy')")
        raise_alert(conn, "collar_off", "Check Daisy", 10, int(time.time()))
    aid = c.get("/api/alerts", headers=owner).json()[0]["id"]
    def paddock(name, x):
        ring = [[x, 34], [x + 0.003, 34], [x + 0.003, 34.003], [x, 34.003]]
        return c.post("/api/paddocks", headers=owner, json=dict(name=name, inclusion=ring)).json()["id"]
    first, second = paddock("West", -106.9), paddock("East", -106.897)
    assert c.post(f"/api/paddocks/{first}/send", headers=owner, json={"accept_warnings": True}).status_code == 200
    assert c.post("/api/login", json={"username": "river", "password": "test-owner-password"}).status_code == 401
    token = sign_in(c, "river", member["password"])
    sign_in(c, "River", member["password"])  # second device, cookie only
    assert c.get("/api/me").json()["role"] == role
    assert c.get("/api/state", headers=token).status_code == 200
    assert c.get("/api/members").status_code == 403
    assert c.delete(f"/api/members/{row['id']}").status_code == 403
    for path, body in [("members", member), ("config", {}), ("logout/everywhere", {}), ("training/start", {}),
                       ("collars/10", {"off_fence": True}), ("collars/10", {"retired": True}),
                       ("collars/10", {"spare": True}), ("move", {"inclusion": [[1, 2]]}),
                       ("fences", {}), ("alerts/settings", {})]:
        assert c.post("/api/" + path, json=body, headers=token).status_code == 403, path
    for path, body in [("collars/10", {"notes": "hoof check"}), (f"alerts/{aid}/ack", {}),
                       ("move", {"paddock_id": second, "accept_warnings": True})]:
        reply = c.post("/api/" + path, json=body)
        assert reply.status_code in ((200, 201) if role == "hand" else (403,)), (path, reply.text)
    assert c.delete(f"/api/members/{row['id']}", headers=owner).status_code == 204
    assert c.get("/api/state").status_code == 401
    assert c.post("/api/members", headers=owner, json=member).status_code == 201
    assert c.get("/api/state", headers=token).status_code == 401


def test_member_logout_and_owner_global_revocation(private):
    owner = sign_in(private)
    credentials = dict(username="alex", password="private-passphrase", role="viewer")
    assert private.post("/api/members", json=credentials).status_code == 201
    token = sign_in(private, "alex", credentials["password"])
    assert private.post("/api/logout").status_code == 200
    assert private.get("/api/state", headers=token).status_code == 401
    token = sign_in(private, "alex", credentials["password"])
    assert private.post("/api/logout/everywhere", headers=owner).status_code == 200
    for headers in (token, owner):
        assert private.get("/api/state", headers=headers).status_code == 401


# Every route that changes something, and who besides the owner may call it. A new route is refused to hands and viewers
# until someone adds it here on purpose (independent check of #213, 2026-12-24).
READS = {"/api/paddocks/validate", "/api/lanes/validate", "/api/fences/validate", "/api/move/preview"}  # change nothing
HAND = {"/api/fit-checks", "/api/paddocks/{paddock_id}/heights", "/api/paddocks/{paddock_id}/notes", "/api/move",
        "/api/move/close", "/api/move/cancel", "/api/collars/{cid}", "/api/alerts/{aid}/ack"}
BODY = {"/api/move": {"paddock_id": 999},  # a hand may only name a saved paddock
        "/api/push/subscriptions": {"endpoint": "https://push.example.com/x", "keys": {"p256dh": "A" * 87, "auth": "A" * 22}}}
OWNER_READS = {"/api/members", "/api/push", "/api/feedback", "/api/visitors", "/api/research/observations", "/api/research/usage"}


def test_every_route_refuses_hands_and_viewers_unless_listed(private):
    c = private
    owner, tokens = sign_in(c), {}
    for role in ("viewer", "hand", "removed"):
        row = c.post("/api/members", headers=owner, json=dict(username=role, password=f"{role}-password-123",
                                                               role="viewer" if role == "viewer" else "hand")).json()
        tokens[role] = sign_in(c, role, f"{role}-password-123")
        if role == "removed":
            c.delete(f"/api/members/{row['id']}", headers=owner)
    c.cookies.clear()

    def routes(rs):
        for r in rs:
            if getattr(r, "path", "").startswith("/api/") and getattr(r, "methods", None):
                yield r.path, r.methods - {"HEAD", "OPTIONS"}
            yield from routes(getattr(getattr(r, "original_router", None), "routes", []))

    seen, wrong = 0, []
    for path, methods in routes(c.app.routes):
        if path in ("/api/login", "/api/logout") or path.startswith(("/api/agent/", "/api/sandbox")):
            continue  # signing in and out; the base's own token; practice ranches (off on a private ranch)
        url = path.replace("{a}", "1").replace("{b}", "2")
        url = re.sub(r"\{\w+\}", "999", url)
        for method in methods:
            seen += 1
            for role, token in [*tokens.items(), ("nobody", {})]:
                got = c.request(method, url, headers=token, json=None if method in ("GET", "DELETE") else BODY.get(path, {})).status_code
                if method == "GET":
                    allowed = role in ("viewer", "hand") and path not in OWNER_READS and not path.startswith("/api/operations")
                else:
                    allowed = (role in ("viewer", "hand") and path in READS) or (role == "hand" and path in HAND and method == "POST")
                if path == "/api/me":
                    continue  # says who you are, to anyone
                if allowed == (got in (401, 403)) or (not allowed and got not in (401, 403, 404)):
                    wrong.append((role, method, path, got))
    assert seen > 60, seen
    assert not wrong, wrong
