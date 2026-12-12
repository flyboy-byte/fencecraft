"""Malformed client credentials must fail authentication without raising a server error."""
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
