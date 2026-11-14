"""Tests for FastAPI Web API endpoints."""

import pytest
from fastapi.testclient import TestClient
from bypass_link_bot.web import app

client = TestClient(app)


def test_api_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "service": "bypass-link-bot"}


def test_api_supported():
    res = client.get("/api/supported")
    assert res.status_code == 200
    data = res.json()
    assert "handlers" in data
    assert len(data["handlers"]) > 0


def test_api_html_index():
    res = client.get("/")
    assert res.status_code == 200
    assert "Bypass Link Bot" in res.text
    assert "text/html" in res.headers["content-type"]


def test_api_bypass_param_url():
    target = "https://clean-example.com/file"
    res = client.post("/api/bypass", json={
        "url": f"https://my-ad-site.com/out?url={target}"
    })
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["destination_url"] == target
    assert data["total_hops"] >= 1
