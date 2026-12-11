import os

os.environ["DATABASE_PATH"] = "test_arena.db"   # tests use their own database
import pytest

import app as arena
import pricing


@pytest.fixture
def client():
    arena.init_db()                             # fresh tables + seed data for every test
    return arena.app.test_client()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_quote_weekday_morning():
    assert pricing.quote(400, "2026-12-14", 7, 1)["total"] == 472


def test_peak_hours_start_at_18(client):
    assert pricing.is_peak(18) is True
    resp = client.get("/api/quote?court_id=1&date=2026-12-14&start_hour=18&hours=1")
    assert resp.status_code == 200
    assert resp.get_json()["subtotal"] == 1500


def test_nine_pm_slot_allowed_closing_at_22(client):
    assert pricing.check_slot(21, 1) is None
    assert pricing.check_slot(20, 3) == "Arena closes at 22:00"
    resp = client.get("/api/quote?court_id=4&date=2026-12-15&start_hour=21&hours=1")
    assert resp.status_code == 200
    assert resp.get_json()["total"] == 590


def test_gst_rounds_half_up(client):
    q = pricing.quote(300, "2026-12-14", 19, 1)
    assert q["subtotal"] == 375
    assert q["gst"] == 68
    assert q["total"] == 443
    assert pricing.quote(25, "2026-12-14", 7, 1)["gst"] == 5
    resp = client.get("/api/quote?court_id=5&date=2026-12-14&start_hour=19&hours=1")
    assert resp.status_code == 200
    assert resp.get_json()["gst"] == 68
    assert resp.get_json()["total"] == 443