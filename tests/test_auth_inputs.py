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
