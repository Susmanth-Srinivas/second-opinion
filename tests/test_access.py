"""Checks on the API key and the request limit."""

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from second_opinion.api import access
from second_opinion.api.main import app as real_app


@pytest.fixture
def client(monkeypatch):
    """A tiny API with one locked endpoint, and an empty request history."""
    monkeypatch.setenv("API_KEY", "the-right-key")
    access.recent_requests.clear()
    app = FastAPI()

    @app.get("/locked", dependencies=[Depends(access.check_access)])
    def locked() -> dict:
        return {"ok": True}

    return TestClient(app)


def test_request_without_a_key_is_refused(client):
    assert client.get("/locked").status_code == 401


def test_request_with_a_wrong_key_is_refused(client):
    assert client.get("/locked", headers={"X-API-Key": "a-guess"}).status_code == 401


def test_request_with_the_right_key_is_let_in(client):
    assert client.get("/locked", headers={"X-API-Key": "the-right-key"}).json() == {"ok": True}


def test_check_is_off_when_no_key_is_set(client, monkeypatch):
    monkeypatch.setenv("API_KEY", "")
    assert client.get("/locked").status_code == 200


def test_requests_over_the_limit_are_refused(client):
    headers = {"X-API-Key": "the-right-key"}
    for _ in range(access.MAX_REQUESTS_PER_MINUTE):
        assert client.get("/locked", headers=headers).status_code == 200
    response = client.get("/locked", headers=headers)
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"


def test_wrong_keys_do_not_use_up_the_limit(client):
    for _ in range(access.MAX_REQUESTS_PER_MINUTE + 5):
        client.get("/locked", headers={"X-API-Key": "a-guess"})
    assert client.get("/locked", headers={"X-API-Key": "the-right-key"}).status_code == 200


def test_limit_frees_up_after_a_minute():
    access.recent_requests.clear()
    for _ in range(access.MAX_REQUESTS_PER_MINUTE):
        assert access.too_many_requests(now=100.0) is False
    assert access.too_many_requests(now=130.0) is True
    assert access.too_many_requests(now=160.0) is False


def test_the_real_api_locks_everything_but_health(monkeypatch):
    monkeypatch.setenv("API_KEY", "the-right-key")
    client = TestClient(real_app)
    assert client.get("/health").status_code == 200
    assert client.post("/score", json={}).status_code == 401
    assert client.post("/reviews", json={}).status_code == 401
    assert client.get("/reviews/waiting").status_code == 401
    assert client.get("/reviews/some-id").status_code == 401
    assert client.post("/reviews/some-id/decision", json={}).status_code == 401
